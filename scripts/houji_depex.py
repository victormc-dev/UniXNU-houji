#!/usr/bin/env python3
"""DXE ordering fix for the imported houji vendor drivers.

The OEM firmware sorts these drivers with APRIORI; our Mu BdsDxe dispatches by
DEPEX only. Every consumer below ships `TRUE END` (06 08), so it runs before its
producer and either asserts or dereferences a null protocol pointer.

On-device evidence (2027-01-01):
  * 16:11 run  ULogDxe/NpaDxe with `TRUE END` -> ASSERT DALModEnv.c +115
               (LocateProtocol ae37b942-... == DALSys, Not Found)
  * 16:19 run  ULogDxe/NpaDxe with PUSH DALSys -> assert gone; next fault is a
               data abort, FAR 0x18, in Smp2pDxe (runs before IPCCDxe)

So the rewrite is "PUSH <producer protocol>, [AND ...], END" for each entry of
PREREQUISITES. Producer GUIDs are protocol GUIDs, not FFS file GUIDs.
"""
import argparse
import pathlib
import struct

PRODUCERS = {
    'SmemDxe': 'f4e5c7d0-d239-47cb-aacd-7f66ef763238',
    'DALSys': 'ae37b942-457f-4c91-a196-d9669fd347a3',
    'HWIODxeDriver': '9e61de7c-9927-4f28-9f3d-320705d81801',
    'ChipInfo': 'b0760469-970c-487a-a4b5-28db7b45cef1',
    'CmdDbDxe': '1c34f691-d33d-4e14-b8f8-32c6c029e95b',
    'ShmBridgeDxeLA': '9c1eb71f-dd6c-4ed5-9f6a-5cc0ca789f16',
    'ScmDxeCompat': '77ed108d-8524-4b8b-9d2e-34987aecb9c1',
    'ULogDxe': '93a824b1-f77c-4880-ad95-e7bc634f9051',
    'NpaDxe': '79d6c870-725e-489e-a0a1-27e7a5d0cb35',
    'ClockDxe': '241afae6-885f-4f6c-a7ea-c28eab79c3e5',
    'IPCCDxe': '52858ad7-8b16-4137-9c64-dfe04d942e80',
    'Smp2pDxe': 'fe8e7e5f-5bc9-45a2-8686-f22c12aff2a3',
}

# 2027-01-01 (Codex AArch64 audit, all call sites checked in the actual PEs):
#   ScmDxeCompat  ScmArmV8.c:912  -> LocateProtocol(gEfiChipInfoProtocolGuid)
#   TzDxeLA       TzELoaderDxe.c:1136 -> LocateProtocol(gQcomScmProtocolGuid)
#   NpaDxe        DALModEnv.c:115 -> LocateProtocol(DALSys)
#   UFSDxe        UFSDxe:0x454c   -> LocateProtocol(HWIO)
# The stock image carries a 91-entry DXE APRIORI per inner FV that orders these
# explicitly; Mu dispatches by DEPEX only, so the same order must be expressed
# as protocol dependencies here.
PREREQUISITES = {
    'ScmDxeCompat': ('ChipInfo', 'ShmBridgeDxeLA'),
    'TzDxeLA': ('ShmBridgeDxeLA', 'ScmDxeCompat'),
    'ULogDxe': ('DALSys',),
    'NpaDxe': ('DALSys', 'ULogDxe'),
    'RpmhDxe': ('DALSys', 'CmdDbDxe', 'ULogDxe'),
    'UFSDxe': ('HWIODxeDriver', 'ClockDxe', 'ShmBridgeDxeLA', 'ScmDxeCompat'),
    'Smp2pDxe': ('IPCCDxe',),
    'SSRDxe': ('Smp2pDxe',),
    'DDRInfoDxe': ('HWIODxeDriver', 'ClockDxe', 'NpaDxe'),
    'PILProxyDxe': ('ChipInfo', 'NpaDxe'),
}

# Modules the OEM ships without a DEPEX section at all. SCM belongs to this group
# upstream but must carry a real dependency here, and ShmBridge must publish early
# so the SHM protocol exists before SCM/TZ/UFS run.
FORCE_TRUE = ('ShmBridgeDxeLA',)

STOCK_TRUE_END = bytes.fromhex('0608')


def guid_bytes(text):
    d1, d2, d3, d4, d5 = text.split('-')
    return (struct.pack('<IHH', int(d1, 16), int(d2, 16), int(d3, 16)) +
            bytes.fromhex(d4 + d5))


def build(name):
    """DEPEX bytes for `name`, or None when the module needs no rewrite."""
    if name in FORCE_TRUE:
        return STOCK_TRUE_END
    needs = PREREQUISITES.get(name)
    if not needs:
        return None
    code = bytearray()
    for index, producer in enumerate(needs):
        code += b'\x02' + guid_bytes(PRODUCERS[producer])  # PUSH
        if index:
            code += b'\x03'  # AND
    return bytes(code) + b'\x08'  # END


def rewrite(name, depex):
    """Called by the importer: return the DEPEX bytes this tree must ship.

    The OEM image has no DEPEX for most Qualcomm drivers (91-entry APRIORI per
    inner FV instead), so `depex` may legitimately be empty. Our policy always
    wins; the report in the importer logs what was replaced.
    """
    new = build(name)
    if new is None:
        return depex
    if depex not in (None, b'', STOCK_TRUE_END):
        print(f'  {name}: replacing stock DEPEX {depex.hex()} with {new.hex()}')
    return new


def apply_to_tree(drivers_dir):
    """Rewrite the .depex files already imported under Binaries/houji/QcomPkg/Drivers."""
    drivers_dir = pathlib.Path(drivers_dir)
    report = []
    for name in sorted(PREREQUISITES):
        directory = drivers_dir / name
        depex_path = directory / f'{name}.depex'
        efi_path = directory / f'{name}.efi'
        if not depex_path.is_file():
            report.append((name, 'skip: no .depex in tree'))
            continue
        stock = depex_path.read_bytes()
        wanted = build(name)
        if stock == wanted:
            report.append((name, 'already rewritten'))
            continue
        if stock != STOCK_TRUE_END:
            report.append((name, f'skip: unexpected stock depex {stock.hex()}'))
            continue
        needed = [guid_bytes(PRODUCERS[p]) for p in PREREQUISITES[name]]
        consumer = efi_path.read_bytes() if efi_path.is_file() else b''
        missing = [p for p, g in zip(PREREQUISITES[name], needed) if g not in consumer]
        if missing:
            report.append((name, f'skip: consumer does not reference {missing}'))
            continue
        absent = []
        for producer in PREREQUISITES[name]:
            producer_efi = drivers_dir / producer / f'{producer}.efi'
            if not producer_efi.is_file():
                absent.append(producer)
            elif guid_bytes(PRODUCERS[producer]) not in producer_efi.read_bytes():
                absent.append(producer + '(no protocol)')
        if absent:
            report.append((name, f'skip: producer missing {absent}'))
            continue
        depex_path.write_bytes(wanted)
        report.append((name, f'{stock.hex()} -> {wanted.hex()} ({",".join(PREREQUISITES[name])})'))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--drivers', required=True, type=pathlib.Path,
                        help='Binaries/houji/QcomPkg/Drivers of the Mu-Silicium checkout')
    args = parser.parse_args()
    for name, status in apply_to_tree(args.drivers):
        print(f'{name:14s} {status}')


if __name__ == '__main__':
    main()
