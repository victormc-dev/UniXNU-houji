#!/usr/bin/env python3
"""Restore the stock DXE_DEPEX of every imported Qualcomm module.

The OEM firmware sorts the whole DXEFV by file order and ships DEPEX = TRUE for
almost every module; our earlier DEPEX rewrites (`houji_depex.py`) were a
workaround for a wrong FV order and they now fight the stock order (CmdDb /
PwrUtils / UFSDxe get deferred while RpmhDxe runs and asserts).

This script pulls the DEPEX section straight back out of the stock `uefi.img`,
so the tree matches the OEM byte for byte.
"""
import argparse, sys, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util
spec = importlib.util.spec_from_file_location('gha', str(Path(__file__).resolve().parent / 'gen-houji-apriori.py'))
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

SECTION_DXE_DEPEX = 0x13


def stock_depex(image: Path):
    """FILE_GUID -> raw DXE_DEPEX bytes (b'' when the module has none)."""
    data = image.read_bytes()
    seg = data[data.find(b'_FVH') - 0x28:]
    out = {}
    for vol in G.all_volumes(seg):
        for guid, ffs in G.iter_ffs(vol):
            depex = b''
            for kind, body in G.iter_sections(ffs[24:]):
                if kind == SECTION_DXE_DEPEX:
                    depex = body
            out[guid] = depex
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--uefi-image', required=True)
    ap.add_argument('--binaries', required=True)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    depex = stock_depex(Path(args.uefi_image))
    root = Path(args.binaries)
    changed = same = missing = 0
    for inf in sorted(root.rglob('*.inf')):
        guid = None
        for line in inf.read_text(errors='replace').splitlines():
            k, _, v = line.partition('=')
            if k.strip().upper() == 'FILE_GUID':
                guid = uuid.UUID(v.strip())
                break
        if guid is None or guid not in depex:
            missing += 1
            continue
        want = depex[guid]
        path = inf.with_suffix('.depex')
        have = path.read_bytes() if path.exists() else b''
        if have == want:
            same += 1
            continue
        changed += 1
        print(f'{"fix" if args.apply else "would fix"}: {path.relative_to(root)} '
              f'{have.hex() or "<none>"} -> {want.hex() or "<none>"}')
        if args.apply:
            if want:
                path.write_bytes(want)
            elif path.exists():
                path.unlink()
    print(f'changed={changed} already_stock={same} not_in_image={missing}')


if __name__ == '__main__':
    main()
