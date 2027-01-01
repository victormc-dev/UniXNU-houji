#!/usr/bin/env python3
"""Regenerate houjiPkg/Include/APRIORI.inc from the stock HyperOS uefi.img.

Why: our Mu BdsDxe-only ordering lets vendor consumers run before producers
(ScmDxeCompat started before its prerequisites and died with ScmCall ret=0xE,
then TzDxeLA asserted on the missing SCM protocol). The OEM firmware fixes the
order with a DXE APRIORI file; this script copies that order verbatim and
translates GUIDs into the INF paths of our imported Binaries tree.
"""
import argparse, struct, uuid, zlib, sys
from pathlib import Path

# fc1bcdb0-... is gEfiCrc32GuidedSectionExtractionGuid; the DXE APRIORI
# file GUID is gEfiAprioriFileGuid (MdePkg/Include/Guid/Apriori.h).
APRIORI_GUID = uuid.UUID('fc510ee7-ffdc-11d4-bd41-0080c73c8881')
GZIP_SECTION_GUID = uuid.UUID('1d301fe9-be79-4353-91c2-d23bc959ae0c')
SECTION_GUID_DEFINED = 0x02
SECTION_PE32 = 0x10
SECTION_RAW = 0x19


def iter_sections(blob):
    off = 0
    while off + 4 <= len(blob):
        size = int.from_bytes(blob[off:off + 3], 'little')
        kind = blob[off + 3]
        if size < 4 or off + size > len(blob):
            return
        yield kind, blob[off + 4:off + size]
        off = (off + size + 3) // 4 * 4


def iter_ffs(volume):
    if volume[0x28:0x2C] != b'_FVH':
        return
    fv_len = int.from_bytes(volume[0x20:0x28], 'little')
    hdr_len = int.from_bytes(volume[0x30:0x32], 'little')
    off = hdr_len
    limit = min(fv_len, len(volume))
    while off + 24 <= limit:
        g = uuid.UUID(bytes_le=volume[off:off + 16])
        size = int.from_bytes(volume[off + 0x14:off + 0x17], 'little')
        if size < 24 or off + size > limit or g.int == 0:
            return
        yield g, volume[off:off + size]
        off = (off + size + 7) // 8 * 8


def unwrap_guided(body):
    if uuid.UUID(bytes_le=body[:16]) != GZIP_SECTION_GUID:
        return None
    data_off = int.from_bytes(body[16:18], 'little')
    payload = body[data_off:]
    for skip in (6, 0, 4, 8, 12, 16):
        try:
            inf = zlib.decompressobj(-15).decompress(payload[skip:])
        except zlib.error:
            continue
        if len(inf) > 4096 and inf.find(b'_FVH', 0, 0x40) >= 0:
            return inf
    return None


def all_volumes(blob, depth=0, out=None):
    """Yield every firmware volume found in an FV or FFS file, recursively."""
    out = [] if out is None else out
    if blob[0x28:0x2C] == b'_FVH':
        out.append(blob)
        for _g, ffs in iter_ffs(blob):
            for kind, body in iter_sections(ffs[24:]):
                if kind == SECTION_GUID_DEFINED:
                    inf = unwrap_guided(body)
                    if inf:
                        all_volumes(inf[8:], depth + 1, out)
                elif kind in (0x14, 0x17):  # FV_IMAGE / freeform
                    if body[0x28:0x2C] == b'_FVH':
                        all_volumes(body, depth + 1, out)
    return out


def apriori_guids(volumes):
    for vol in volumes:
        for g, ffs in iter_ffs(vol):
            if g != APRIORI_GUID:
                continue
            for kind, body in iter_sections(ffs[24:]):
                if kind == SECTION_RAW and len(body) % 16 == 0:
                    return [uuid.UUID(bytes_le=body[i:i + 16])
                            for i in range(0, len(body), 16)]
    return []


def tree_guid_map(binaries: Path):
    """GUID -> INF path relative to the platform package."""
    mapping = {}
    for inf in binaries.rglob('*.inf'):
        text = inf.read_text(errors='replace')
        for line in text.splitlines():
            key, _, val = line.partition('=')
            if key.strip().upper() == 'FILE_GUID':
                mapping[val.strip().lower()] = inf
                break
        # UEFIReader-style INF keeps FILE_GUID in [Defines] as "FILE_GUID = x"
    return mapping


# Our fork changed the FILE_GUID of these modules on purpose, so a pure GUID
# match cannot find them. Fall back to the stock UI name for exactly these.
RENAMED = {'RscRtDxe': 'rebuilt to avoid the FILE_GUID clash with stock Mup'}


def tree_name_map(binaries: Path):
    """BASE_NAME / INF stem -> INF path, used only for RENAMED entries."""
    return {inf.stem: inf for inf in binaries.rglob('*.inf')}


def ui_names(volumes):
    """GUID -> module UI name, straight from the stock FV."""
    names = {}
    for vol in volumes:
        for g, ffs in iter_ffs(vol):
            for kind, body in iter_sections(ffs[24:]):
                if kind == 0x15:
                    try:
                        names[g] = body.decode('utf-16-le').rstrip('\x00')
                    except UnicodeDecodeError:
                        pass
    return names


def dxe_inc_order(dxe_inc: Path):
    """Every INF path of DXE.inc, in file order (the order we want to dispatch)."""
    out = []
    for line in dxe_inc.read_text().splitlines():
        line = line.strip()
        if line.startswith('INF ') and not line.startswith('#'):
            out.append('  ' + line)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--uefi-image', required=True)
    ap.add_argument('--binaries', required=True, help='.../uefi-houji/Binaries/houji')
    ap.add_argument('--include', required=True, help='.../houjiPkg/Include')
    ap.add_argument('--dxe-inc', help='build the Apriori table from DXE.inc order instead')
    ap.add_argument('--apply', action='store_true', help='rewrite APRIORI.inc')
    args = ap.parse_args()

    image = Path(args.uefi_image).read_bytes()
    seg = image[image.find(b'_FVH') - 0x28:]
    volumes = all_volumes(seg)
    order = apriori_guids(volumes)
    mapping = tree_guid_map(Path(args.binaries))
    by_name = tree_name_map(Path(args.binaries))
    names = ui_names(volumes)
    print(f'volumes={len(volumes)} apriori_guids={len(order)} tree_infs={len(mapping)}')

    lines, missing = [], []
    base = Path(args.binaries).parent.parent  # uefi-houji
    for g in order:
        inf = mapping.get(str(g))
        if inf is None and names.get(g) in RENAMED:
            inf = by_name.get(names.get(g))
            if inf is not None:
                print(f'  [renamed] {names[g]} matched by UI name')
        if inf is None:
            missing.append((str(g), names.get(g, '?')))
            continue
        lines.append('  INF ' + str(inf.relative_to(base)))

    if args.dxe_inc:
        # --dxe-inc: the table is the dispatch order we actually want, i.e. the
        # DXE.inc file order. Depex is bypassed for every listed module, exactly
        # like the OEM firmware does for its 91 entries.
        full = dxe_inc_order(Path(args.dxe_inc))
        vendor_pos = {line.split('/')[-1].split('.')[0]: i for i, line in enumerate(lines)}
        print(f'dxe_inc_entries={len(full)}')
        for line in full:
            stem = line.strip().split('/')[-1].split('.')[0]
            if stem in vendor_pos:
                print(f'  {vendor_pos[stem]:2d} {stem}')
        if args.apply:
            inc = Path(args.include) / 'APRIORI.inc'
            assert inc.read_text().rstrip().endswith('}')
            body = 'APRIORI DXE {\n' + '\n'.join(full) + '\n}\n'
            inc.write_text(body)
            print(f'wrote {inc} ({len(body.splitlines())} lines)')
        return 0

    print(f'resolved={len(lines)} missing={len(missing)}')
    for g, n in missing:
        print(f'  [missing] {g} {n}')

    if args.apply:
        inc = Path(args.include) / 'APRIORI.inc'
        core = inc.read_text().rstrip()
        assert core.endswith('}'), 'unexpected APRIORI.inc shape'
        body = core[:-1].rstrip() + '\n\n' + '\n'.join(lines) + '\n}\n'
        inc.write_text(body)
        print(f'wrote {inc} ({len(body.splitlines())} lines)')


if __name__ == '__main__':
    sys.exit(main())
