#!/usr/bin/env python3
"""从 Qualcomm UEFI 容器（uefi.img / uefi.elf）导出全部 FF 文件的清单。

用途：把两份不同系统版本的 vendor UEFI 包做"同名驱动逐字节对比"，确认到底哪些
二进制不同，而不是靠猜。输出 TSV：name <tab> size <tab> sha256。

用法
  python3 extract-vendor-ffs.py <容器> [--dump DIR] [--manifest OUT.tsv]
"""
import argparse
import hashlib
import importlib.util
import pathlib
import struct
import sys
import uuid
import zlib

HERE = pathlib.Path(__file__).resolve().parent


def _load_gen():
    spec = importlib.util.spec_from_file_location('gen', HERE / 'gen-houji-apriori.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_blob(path: pathlib.Path) -> bytes:
    raw = path.read_bytes()
    if raw[:4] == b'\x7fELF':
        phoff = struct.unpack_from('<Q', raw, 0x20)[0]
        phentsz = struct.unpack_from('<H', raw, 0x36)[0]
        phnum = struct.unpack_from('<H', raw, 0x38)[0]
        parts = []
        for i in range(phnum):
            o = phoff + phentsz * i
            _typ, _fl = struct.unpack_from('<II', raw, o)
            off, filesz = struct.unpack_from('<QQ', raw, o + 8)
            if filesz:
                parts.append(raw[off:off + filesz])
        return b''.join(parts)
    return raw


def gzip_volumes(blob: bytes):
    """扫描容器内所有 gzip 压缩的嵌套 FV。"""
    out, i = [], 0
    while True:
        i = blob.find(b'\x1f\x8b\x08', i)
        if i < 0:
            break
        try:
            inf = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(blob[i:])
        except zlib.error:
            inf = b''
        if len(inf) > 65536 and inf.find(b'_FVH', 0, 0x40) >= 0:
            out.append(inf)
        i += 1
    return out


def classify(pe: bytes):
    if pe[:2] == b'MZ':
        return 'PE32'
    if pe[:2] == b'VZ':
        return 'TE'
    return 'raw'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('container')
    ap.add_argument('--dump')
    ap.add_argument('--manifest')
    args = ap.parse_args()

    g = _load_gen()
    blob = load_blob(pathlib.Path(args.container))

    volumes = [blob] if blob[0x28:0x2C] == b'_FVH' else []
    volumes += gzip_volumes(blob)
    if not volumes:
        print('没找到任何 FV', file=sys.stderr)
        return 1

    rows = []
    dump = pathlib.Path(args.dump) if args.dump else None
    if dump:
        dump.mkdir(parents=True, exist_ok=True)

    for vi, vol in enumerate(volumes):
        body = vol if vol[0x28:0x2C] == b'_FVH' else vol[8:]
        for gu, ffs in g.iter_ffs(body):
            secs = list(g.iter_sections(ffs[24:]))
            name = next((b.decode('utf-16-le').rstrip('\x00') for k, b in secs if k == 0x15), '')
            payload = None
            kindname = '-'
            for k, b in secs:
                if k == 0x10:
                    payload, kindname = b, classify(b)
                    break
                if k == 0x12:
                    payload, kindname = b, classify(b)
                    break
            if payload is None:
                for k, b in secs:
                    if k == 0x02:                       # 压缩节，跳过 9 字节头再试
                        for k2, b2 in g.iter_sections(b[9:]):
                            if k2 in (0x10, 0x12):
                                payload, kindname = b2, classify(b2)
                                break
            if payload is None:
                # 无 UI 名的内部 FV / 配置
                raw = next((b for k, b in secs if k == 0x19), b'')
                if raw[:4] == b'\x00\x00\x00\x00' and raw[0x28:0x2C] == b'_FVH':
                    for _gu2, _ffs2 in g.iter_ffs(raw):
                        pass
                rows.append((f'FV{vi}:{name or "v" + str(gu)[:8]}', len(raw), '-', 'cfg'))
                continue
            rows.append((f'FV{vi}:{name or "v" + str(gu)[:8]}',
                         len(payload), hashlib.sha256(payload).hexdigest(), kindname))
            if dump and name:
                (dump / f'{name}.{kindname.lower()}').write_bytes(payload)

    rows.sort()
    if args.manifest:
        pathlib.Path(args.manifest).write_text(
            ''.join(f'{n}\t{s}\t{h}\t{k}\n' for n, s, h, k in rows))
    for n, s, h, k in rows:
        print(f'{n:40s} {s:9d} {h[:16]:16s} {k}')
    print(f'-- 共 {len(rows)} 项，FV 数 {len(volumes)}，容器 {len(blob)}B')
    return 0


if __name__ == '__main__':
    sys.exit(main())
