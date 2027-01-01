#!/usr/bin/env python3
"""Import the Xiaomi 14 (houji) Qualcomm DXE binaries from the stock HyperOS `uefi.img`.

Why this exists
---------------
`Kizashi3/uefi-houji` ships source only: `Binaries/houji/**` is excluded, and its README says it is
"generated locally ... from an official Xiaomi 14 HyperOS fastboot image". This script is that
generator. It reads the device's own `uefi.img` (no foreign device binaries, no download) and writes
an UEFIReader-style binary module tree that `Platforms/Xiaomi/houjiPkg/Include/*.inc` can `INF`.

Image layout observed on houji OS4.0.100.1 (`bin/firmware/uefi.img`, 2 949 120 B)
------------------------------------------------------------------------------
  ELF64, 3 program headers, segment 1 @0x1000 / vaddr 0xA7000000 -> one FFS file system volume
  FV (8C8CE578-8A3D-4F1C-9935-896185C32DD3) contains 5 FFS files:
    - 8AF09F13-... (DXE core + TE payload)
    - DDE58710-... (BDS)
    - 9E21FD93-... / D14C51ED-... (FV_IMAGE) -> GUIDed section 1D301FE9-BE79-4353-91C2-D23BC959AE0C
      = "gzip" guided section per UEFITool. Qualcomm's writer prefixes the raw deflate stream with
      6 bytes (4 zero bytes + 2 length-ish bytes); raw inflate of `payload[6:]` yields the nested FV,
      which starts 8 bytes into the inflated buffer (`04 00 00 19 04 40 3b 17` then the FV header at
      +8, `_FVH` at +0x30). Both nested FVs verify: 3 883 008 B / 57 modules and 3 686 400 B /
      121 modules.
Module names come from each FFS file's EFI_SECTION_USER_INTERFACE (type 0x15) string, so the mapping
GUID -> name needs no external table.

Output
------
  <out>/QcomPkg/Drivers/<Dir>/<Name>.inf        UEFIReader-style INF (FILE_GUID + [Binaries.AARCH64])
  <out>/QcomPkg/Drivers/<Dir>/<Name>.efi        the module's PE32 image
  <out>/QcomPkg/Drivers/<Dir>/<Name>.depex      the module's DXE_DEPEX section (when present)
Only modules referenced by `INF Binaries/houji/...` in the platform includes are written.

Usage
-----
  python3 scripts/import-houji-uefi.py \
      --uefi-image "/Volumes/ZhiTai Ti600/unixnu/houji-OS4.0.100.1-12.19-v1fix_3be31b003e/bin/firmware/uefi.img" \
      --platform   /Volumes/unixnu/r1-kernel-mac/uefi-houji/Platforms/Xiaomi/houjiPkg \
      --output     /Volumes/unixnu/r1-kernel-mac/uefi-houji/Binaries/houji
"""
import argparse
import json
import struct
import sys
import uuid
import zlib
from pathlib import Path

GZIP_SECTION_GUID = uuid.UUID('1d301fe9-be79-4353-91c2-d23bc959ae0c')
ZERO_GUID = uuid.UUID('00000000-0000-0000-0000-000000000000')

SECTION_PE32 = 0x10
SECTION_TE = 0x12
SECTION_DXE_DEPEX = 0x13
SECTION_UI = 0x15
SECTION_RAW = 0x19
SECTION_GUID_DEFINED = 0x02
SECTION_FV_IMAGE = 0x17

# The OEM DXE sorts the Qualcomm drivers with APRIORI; our Mu BdsDxe dispatches by
# DEPEX only, so consumers that ship TRUE/END run before their producer and fault.
# `houji_depex` owns the producer/prerequisite table and the DEPEX encoder; the write
# loop below routes every imported module through it.
from houji_depex import rewrite as rewrite_depex  # noqa: E402  (same directory)


def log(message):
    print(f'[import-houji-uefi] {message}', flush=True)


def iter_sections(blob):
    """Yield (type, body) for the section stream inside an FFS file or a section."""
    offset = 0
    while offset + 4 <= len(blob):
        size = int.from_bytes(blob[offset:offset + 3], 'little')
        kind = blob[offset + 3]
        if size < 4 or offset + size > len(blob):
            return
        yield kind, blob[offset + 4:offset + size]
        offset = (offset + size + 3) // 4 * 4


def iter_ffs(volume):
    """Yield (guid, type, attributes, file bytes) for one firmware volume."""
    if volume[0x28:0x2C] != b'_FVH':
        raise SystemExit('not a firmware volume: missing _FVH signature')
    fv_length = int.from_bytes(volume[0x20:0x28], 'little')
    header_length = int.from_bytes(volume[0x30:0x32], 'little')
    offset = header_length
    limit = min(fv_length, len(volume))
    while offset + 24 <= limit:
        guid = uuid.UUID(bytes_le=volume[offset:offset + 16])
        kind = volume[offset + 0x12]
        attributes = volume[offset + 0x13]
        size = int.from_bytes(volume[offset + 0x14:offset + 0x17], 'little')
        if size < 24 or offset + size > limit or guid == ZERO_GUID:
            return
        yield guid, kind, attributes, volume[offset:offset + size]
        offset = (offset + size + 7) // 8 * 8


def unwrap_guided(body):
    """Return the inflated payload of a GUID-defined (gzip) section, or None."""
    guid = uuid.UUID(bytes_le=body[:16])
    if guid != GZIP_SECTION_GUID:
        return None
    data_offset = int.from_bytes(body[16:18], 'little')
    payload = body[data_offset:]
    # Qualcomm prefixes the deflate stream; 6 bytes proven on both FV_IMAGE sections of houji.
    for skip in (6, 0, 4, 8, 12, 16):
        try:
            inflated = zlib.decompressobj(-15).decompress(payload[skip:])
        except zlib.error:
            continue
        if len(inflated) > 4096 and inflated.find(b'_FVH', 0, 0x40) >= 0:
            return inflated
    return None


def nested_volumes(image_bytes):
    """Yield (volume bytes) for the top-level FV and every nested FV inside it."""
    view = memoryview(image_bytes)
    top = None
    for index in range(0, min(len(image_bytes), 1 << 20) - 0x30):
        if image_bytes[index:index + 4] != b'_FVH':
            continue
        start = index - 0x28
        if start < 0:
            continue
        length = int.from_bytes(image_bytes[start + 0x20:start + 0x28], 'little')
        if length and start + length <= len(image_bytes):
            top = bytes(view[start:start + length])
            break
    if top is None:
        raise SystemExit('no firmware volume found in the image')
    pending = [top]
    while pending:
        volume = pending.pop(0)
        yield volume
        for _guid, _kind, _attributes, ffs in iter_ffs(volume):
            for kind, body in iter_sections(ffs[24:]):
                if kind != SECTION_GUID_DEFINED:
                    continue
                inflated = unwrap_guided(body)
                if not inflated:
                    continue
                # The inflated buffer carries an 8-byte preamble before the FV header on houji.
                fv_start = inflated.find(b'_FVH', 0, 0x40)
                if fv_start < 0x28:
                    continue
                start = fv_start - 0x28
                length = int.from_bytes(inflated[start + 0x20:start + 0x28], 'little')
                pending.append(inflated[start:start + length])


def collect_modules(image_bytes):
    """GUID -> {'name', 'pe', 'depex', 'raw'} for every module that has a UI name."""
    modules = {}
    for volume in nested_volumes(image_bytes):
        for guid, _kind, _attributes, ffs in iter_ffs(volume):
            name = None
            pe = None
            depex = None
            raw = None
            for kind, body in iter_sections(ffs[24:]):
                if kind == SECTION_UI and name is None:
                    name = body.decode('utf-16-le').rstrip('\x00')
                elif kind == SECTION_PE32 and pe is None:
                    pe = body
                elif kind == SECTION_TE and pe is None:
                    pe = body
                elif kind == SECTION_DXE_DEPEX and depex is None:
                    depex = body
                elif kind == SECTION_RAW and raw is None:
                    raw = body
            if not name or not pe:
                continue
            modules.setdefault(name, {'guid': str(guid).upper(), 'pe': pe, 'depex': depex, 'raw': raw})
    return modules


def collect_files(image_bytes):
    """UI name -> RAW payload for FREEFORM files the firmware volume carries (SecParti.cfg and friends)."""
    files = {}
    for volume in nested_volumes(image_bytes):
        for _guid, _kind, _attributes, ffs in iter_ffs(volume):
            name = None
            raw = None
            for kind, body in iter_sections(ffs[24:]):
                if kind == SECTION_UI and name is None:
                    name = body.decode('utf-16-le').rstrip('\x00')
                elif kind == SECTION_RAW and raw is None:
                    raw = body
            if not name or raw is None:
                continue
            low = name.lower()
            if low.endswith(('.cfg', '.xml', '.json', '.txt')):
                files.setdefault(name, raw)
    return files


def required_files(platform):
    """Raw file names referenced as `SECTION RAW = Binaries/houji/RawFiles/<name>`."""
    wanted = {}
    for include in sorted(platform.glob('Include/*.inc')):
        for line in include.read_text(errors='replace').splitlines():
            text = line.strip()
            if text.startswith('#'):
                continue
            marker = 'Binaries/houji/RawFiles/'
            if marker not in text:
                continue
            name = text.split(marker, 1)[1].split()[0]
            if name.endswith('}'):
                name = name[:-1]
            wanted[name] = name
    return wanted


def required_modules(platform):
    """Read the `INF Binaries/houji/<path>` list from the platform includes, keyed by module name."""
    wanted = {}
    for include in sorted(platform.glob('Include/*.inc')):
        for line in include.read_text(errors='replace').splitlines():
            text = line.strip()
            if text.startswith('#'):
                continue
            marker = 'Binaries/houji/'
            if marker not in text:
                continue
            path = text.split(marker, 1)[1].split()[0]
            if not path.endswith('.inf'):
                continue
            wanted[Path(path).stem] = path
    return wanted


def module_type(name):
    if name == 'DxeCore':
        return 'DXE_CORE'
    if name.endswith(('RtDxe', 'RuntimeDxe', 'Runtime', 'RuntimeDxeLib')):
        return 'DXE_RUNTIME_DRIVER'
    if name.endswith(('SmmDxe', 'MmDxe')):
        return 'DXE_SMM_DRIVER'
    return 'DXE_DRIVER'


def inf_text(name, meta):
    lines = [
        '# ****************************************************************************',
        '# AUTOGENERATED BY UniXNU scripts/import-houji-uefi.py',
        f'# AUTOGENED AS {name}.inf',
        '# DO NOT MODIFY: rebuild it from the package uefi.img instead',
        f'# SOURCE MODULE GUID: {meta["guid"]}',
        '',
        '[Defines]',
        '  INF_VERSION    = 0x0001001B',
        f'  BASE_NAME      = {name}',
        f'  FILE_GUID      = {meta["guid"]}',
        f'  MODULE_TYPE    = {module_type(name)}',
        '  VERSION_STRING = 1.0',
        '  ENTRY_POINT    = EfiEntry',
        '',
        '[Binaries.AARCH64]',
    ]
    # `depex` here is the FINAL section content (stock section, or the policy in
    # houji_depex.py). The INF must list it in [Binaries.AARCH64] or GenFds never
    # puts a DXE_DEPEX section in the FFS - and Mu's dispatcher then treats the
    # driver as a plain UEFI 2.0 driver that waits for all arch protocols.
    if meta['depex']:
        lines.append(f'   DXE_DEPEX|{name}.depex|*')
    lines.append(f'   PE32|{name}.efi|*')
    lines += ['', '[Depex]', '  TRUE', '# AUTOGEN ENDS',
              '# ****************************************************************************', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--uefi-image', required=True, type=Path)
    parser.add_argument('--platform', required=True, type=Path,
                        help='Platforms/Xiaomi/houjiPkg of the Mu-Silicium checkout')
    parser.add_argument('--output', required=True, type=Path,
                        help='Binaries/houji of the Mu-Silicium checkout')
    parser.add_argument('--report', type=Path, help='write a JSON report here')
    args = parser.parse_args()

    image = args.uefi_image.read_bytes()
    log(f'image {args.uefi_image} ({len(image)} B)')
    modules = collect_modules(image)
    log(f'{len(modules)} named modules in the image')
    wanted = required_modules(args.platform)
    log(f'{len(wanted)} modules referenced by the platform includes')

    missing = sorted(name for name in wanted if name not in modules)
    for name in missing:
        log(f'MISSING {name} ({wanted[name]})')

    written = []
    for name, relative in sorted(wanted.items()):
        meta = modules.get(name)
        if meta is None:
            continue
        directory = args.output / Path(relative).parent
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f'{name}.efi').write_bytes(meta['pe'])
        depex = rewrite_depex(name, meta['depex'])
        if depex:
            (directory / f'{name}.depex').write_bytes(depex)
        (directory / f'{name}.inf').write_text(inf_text(name, dict(meta, depex=depex)))
        written.append({'name': name, 'path': relative, 'guid': meta['guid'],
                        'pe_bytes': len(meta['pe']),
                        'depex_bytes': len(depex) if depex else 0})

    log(f'wrote {len(written)} modules to {args.output}')

    files = collect_files(image)
    wanted_files = required_files(args.platform)
    written_files = []
    for name, _relative in sorted(wanted_files.items()):
        payload = files.get(name)
        if payload is None:
            log(f'MISSING raw file {name}')
            continue
        directory = args.output / 'RawFiles'
        directory.mkdir(parents=True, exist_ok=True)
        (directory / name).write_bytes(payload)
        written_files.append({'name': name, 'bytes': len(payload)})
    log(f'wrote {len(written_files)} raw files to {args.output / "RawFiles"}')
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({
            'image': str(args.uefi_image), 'image_bytes': len(image),
            'modules_in_image': len(modules), 'referenced': len(wanted),
            'missing': missing, 'written': written, 'raw_files': written_files}, indent=2) + '\n')
    if missing:
        log('some referenced modules are absent from this image; the build will report them')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
