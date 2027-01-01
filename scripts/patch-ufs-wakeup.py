#!/usr/bin/env python3
"""补丁：stock UFSDxe 三处共 16 字节（上游 Kizashi3 评论 8283734425 / 8284453960 逐比特复算）。

站点 1（唤醒，命令顺序修正，根因方向）—— `ufs_open()` 0x0af80，w20==0xD0 W-LUN 路径
  fastboot boot 经 ABL ExitBootServices/UFSSuspend 后 UFS 留在 Sleep/PowerDown；stock 先发
  TEST UNIT READY（函数 0xca4c，opcode 0x00）必触发 Sense 04/02 NOT READY。
  0x0b008: stock `bl 0xca4c`(0x94000691)  -> 补丁 `mov w1,#1`(0x52800021)
  0x0b00c: stock `cbnz w0, …`(0x35fffd80) -> 补丁 `bl 0xcb78`(0x940006db)
  先发 START STOP UNIT(ACTIVE=1, opcode 0x1B) 唤醒，返回值忽略。

站点 2/3（孪生 4 字节，临时规避，非根因）—— ShmBridge 未就绪时跳过 TZ Listener
  LocateProtocol(ShmBridge, GUID 9C1EB71F-DD6C-4ED5-9F6A-5CC0CA789F16) 失败后，stock
  走断言 + 用陈旧接口指针调 TZ 监听分配回调；补丁无条件跳到 `mov x0,xzr; ret`，跳过断言与
  回调，直接返回 EFI_SUCCESS（不分配 TZ 监听缓冲）。
  0x13670: GPTListenerAllocMem()  GPTListener.c+163  stock `tbz x0,#0x3f,0x136a0`(0xB6F80180) -> `b 0x136c0`(0x14000014)
  0x141b0: RPMBListenerAllocMem() RpmbListener.c+160 stock `tbz x0,#0x3f,0x141e0`(0xB6F80180) -> `b 0x14200`(0x14000014)

  根治路线：让 ShmBridgeDxeLA 成功安装 9C1EB71F-… 协议；就绪后站点 2/3 不需要。

哈希（本机复算，PE 151,552 B）
  stock PE          80a0b88654b2c962c95031723d08c9e2c2d90b86807636e3e0118f43ed2fc4a1
  三处全补丁 PE     da42c0f63f32828d8f45c2aa2efec1d6856ad67646875e98438f26ba4d86ebe1（= 上游 b0b17257…）
  （仅站点 1 的中间态 312bd11301d96cef508ebce2974dd2349b8b020c5b184b2d09ad11f65de330a4，已废弃）

用法
  python3 patch-ufs-wakeup.py --apply     # 打三处补丁（幂等，写 .stock 备份）
  python3 patch-ufs-wakeup.py --revert    # 还原为原厂字节
  python3 patch-ufs-wakeup.py --status    # 只看状态
"""
import argparse
import hashlib
import pathlib
import struct
import sys

STOCK_SHA = '80a0b88654b2c962c95031723d08c9e2c2d90b86807636e3e0118f43ed2fc4a1'
PATCH_SHA = 'da42c0f63f32828d8f45c2aa2efec1d6856ad67646875e98438f26ba4d86ebe1'

# (RVA, 说明, stock 字, 补丁字)
SITES = [
    (0x0B008, 'wakeup: mov w1,#1',        0x94000691, 0x52800021),
    (0x0B00C, 'wakeup: bl START STOP',    0x35FFFD80, 0x940006DB),
    (0x13670, 'GPTListener: b success',   0xB6F80180, 0x14000014),
    (0x141B0, 'RpmbListener: b success', 0xB6F80180, 0x14000014),
]


def pe_text_offset(data: bytes, rva: int) -> int:
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    nsec = struct.unpack_from('<H', data, pe + 6)[0]
    optsz = struct.unpack_from('<H', data, pe + 20)[0]
    base = pe + 24 + optsz
    for i in range(nsec):
        o = base + 40 * i
        vsize, va, rsize, roff = struct.unpack_from('<IIII', data, o + 8)
        if va <= rva < va + max(vsize, rsize):
            return roff + (rva - va)
    raise SystemExit(f'RVA 0x{rva:x} 不在任何节内')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--revert', action='store_true')
    ap.add_argument('--status', action='store_true')
    ap.add_argument('--pe', default=str(pathlib.Path(__file__).resolve().parents[2] /
                                        'uefi-houji/Binaries/houji/QcomPkg/Drivers/UFSDxe/UFSDxe.efi'))
    args = ap.parse_args()

    pe = pathlib.Path(args.pe)
    if not pe.exists():
        raise SystemExit(f'找不到 {pe}')
    data = bytearray(pe.read_bytes())
    stock = pe.with_suffix('.efi.stock')

    offs = [(rva, pe_text_offset(data, rva), desc, sw, pw) for rva, desc, sw, pw in SITES]
    words = []
    for rva, o, desc, sw, pw in offs:
        words.append(struct.unpack_from('<I', data, o)[0])
    sha = hashlib.sha256(data).hexdigest()

    all_stock = all(w == sw for w, (_, _, _, sw, _) in zip(words, offs))
    all_patch = all(w == pw for w, (_, _, _, _, pw) in zip(words, offs))
    state = 'stock' if all_stock else 'patched' if all_patch else 'unknown'
    print(f'file   {pe}')
    print(f'sha256 {sha}')
    for (rva, o, desc, sw, pw), w in zip(offs, words):
        tag = 'stock' if w == sw else 'patched' if w == pw else 'unknown'
        print(f'0x{rva:x} ({desc}): 0x{w:08x} -> {tag}')
    print(f'state: {state}')

    if state == 'stock' and sha != STOCK_SHA:
        print('警告：指令对得上但整文件 SHA-256 与已知原厂值不同（可能已被其它脚本改过）')
    if state == 'patched' and sha != PATCH_SHA:
        print('警告：指令对得上但整文件 SHA-256 与已知补丁值不同（可能叠加了别的改动）')

    if args.status or not (args.apply or args.revert):
        return 0

    if args.apply:
        if state == 'patched':
            print('已经是打过补丁的状态，无需重复')
            return 0
        if state != 'stock':
            raise SystemExit('站点既不是预期原厂值也不是补丁值，拒绝改写')
        if not stock.exists():
            stock.write_bytes(bytes(data))
            print(f'已写原厂备份 {stock.name}')
        for (rva, o, desc, sw, pw), _ in zip(offs, words):
            struct.pack_into('<I', data, o, pw)
        pe.write_bytes(bytes(data))
        new = hashlib.sha256(data).hexdigest()
        print(f'已打三处补丁；新 SHA-256 {new}')
        print('与上游 patched PE 一致' if new == PATCH_SHA else '注意：新 SHA-256 与已知补丁值不同')
        return 0

    # --revert
    if not stock.exists():
        raise SystemExit('没有 .stock 备份，无法还原')
    pe.write_bytes(stock.read_bytes())
    print(f'已从 {stock.name} 还原为原厂 {STOCK_SHA[:16]}…')
    return 0


if __name__ == '__main__':
    sys.exit(main())
