#!/usr/bin/env python3
"""补丁：在 stock UFSDxe 的 w20==0xD0 路径上，先发 START STOP UNIT(ACTIVE) 唤醒休眠 UFS。

背景（2027-01-01，fw22 上机 + 上游 Kizashi3 评论 8283734425 逐比特复算）
  * fw22 链路走到 UFSDxe 后断言 `UFS.c +2544`：Sense `70 00 02 00 … 04 02`
    = LOGICAL UNIT NOT READY, INITIALIZING COMMAND REQUIRED。器件能回 0x70
    响应，链路/UIC/DME/PHY 正常，失败在协议层。
  * 机理：fastboot boot 经 ABL `ExitBootServices`/`UFSSuspend` 后 UFS 留在
    Sleep/PowerDown 低功耗态；stock UFSDxe 假设器件刚上电，在 w20==0xD0
    （W-LUN）路径上先发 TEST UNIT READY（函数 0xca4c，CDB opcode 0x00，
    CDB 全零），对未唤醒的器件必触发 04/02。
  * 上游补丁：同一路径改为先 `mov w1,#1`（ACTIVE）再 `bl 0xcb78`（START STOP
    UNIT，opcode 0x1B，返回值忽略），唤醒器件后再走 Device Descriptor /
    REQUEST SENSE / 带检查的 START STOP。Sense 解析器未改，仍只对 key=6
    (UNIT ATTENTION) 放行重试。

定位（RVA/文件偏移一致，.text raw=VA=0x1000）
  0x0b000: cmp w20, #0xd0          （stock / 补丁相同）
  0x0b004: b.ne 0xb078            （stock / 补丁相同）
  0x0b008: stock `bl 0xca4c`(0x94000691)  -> 补丁 `mov w1,#1`(0x52800021)
  0x0b00c: stock `cbnz w0, …`(0x35fffd80) -> 补丁 `bl 0xcb78`(0x940006db)
  0x0b010: mov x0, x19            （汇合）

这是命令顺序修正（根因方向），不是删/注释/禁用驱动；Sense 解析路径保持原样。

哈希（本机复算）
  stock PE         80a0b88654b2c962c95031723d08c9e2c2d90b86807636e3e0118f43ed2fc4a1
  我方补丁 PE     312bd11301d96cef508ebce2974dd2349b8b020c5b184b2d09ad11f65de330a4
  上游 patched PE  da42c0f63f32828d8f45c2aa2efec1d6856ad67646875e98438f26ba4d86ebe1
  注意：上游整 PE 与我方补丁 PE 对不上——stock 基线里 0x13000/0x14000 两个
  4KiB 块另有差异（OS3/OS4 官方解包均为 80a0b886，待上游确认是否另有第二处
  改动）；补丁块 0x0b000 的 1KiB 哈希与上游 patched 完全一致。

用法
  python3 patch-ufs-wakeup.py --apply     # 打补丁（幂等，写 .stock 备份）
  python3 patch-ufs-wakeup.py --revert    # 还原为原厂字节
  python3 patch-ufs-wakeup.py --status     # 只看状态
"""
import argparse
import hashlib
import pathlib
import struct
import sys

RVA_0 = 0x0B008
RVA_1 = 0x0B00C
STOCK_SHA = '80a0b88654b2c962c95031723d08c9e2c2d90b86807636e3e0118f43ed2fc4a1'
OUR_PATCH_SHA = '312bd11301d96cef508ebce2974dd2349b8b020c5b184b2d09ad11f65de330a4'
UPSTREAM_PATCH_SHA = 'da42c0f63f32828d8f45c2aa2efec1d6856ad67646875e98438f26ba4d86ebe1'
STOCK_WORDS = (0x94000691, 0x35FFFD80)   # bl 0xca4c ; cbnz w0, …
PATCH_WORDS = (0x52800021, 0x940006DB)   # mov w1,#1 ; bl 0xcb78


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

    off0 = pe_text_offset(data, RVA_0)
    off1 = pe_text_offset(data, RVA_1)
    w0 = struct.unpack_from('<I', data, off0)[0]
    w1 = struct.unpack_from('<I', data, off1)[0]
    sha = hashlib.sha256(data).hexdigest()
    pair = (w0, w1)
    state = {STOCK_WORDS: 'stock', PATCH_WORDS: 'patched'}.get(
        pair, f'unknown(0x{w0:08x},0x{w1:08x})')
    print(f'file   {pe}')
    print(f'sha256 {sha}')
    print(f'0x{RVA_0:x}/0x{RVA_1:x}: 0x{w0:08x} 0x{w1:08x} -> {state}')

    if state == 'stock' and sha != STOCK_SHA:
        print('警告：指令对得上但整文件 SHA-256 与已知原厂值不同（可能已被其它脚本改过）')
    if state == 'patched' and sha not in (OUR_PATCH_SHA, UPSTREAM_PATCH_SHA):
        print('警告：指令对得上但整文件 SHA-256 与已知补丁值不同（可能叠加了别的改动）')

    if args.status or not (args.apply or args.revert):
        return 0

    if args.apply:
        if state == 'patched':
            print('已经是打过补丁的状态，无需重复')
            return 0
        if state != 'stock':
            raise SystemExit('0x0b008/0x0b00c 既不是预期 BL/cbnz 也不是补丁值，拒绝改写')
        if not stock.exists():
            stock.write_bytes(bytes(data))
            print(f'已写原厂备份 {stock.name}')
        struct.pack_into('<I', data, off0, PATCH_WORDS[0])
        struct.pack_into('<I', data, off1, PATCH_WORDS[1])
        pe.write_bytes(bytes(data))
        new = hashlib.sha256(data).hexdigest()
        print(f'已打补丁：START STOP UNIT(ACTIVE) 唤醒；新 SHA-256 {new}')
        if new == OUR_PATCH_SHA:
            print('与本机复算的我方补丁 PE 一致')
        elif new == UPSTREAM_PATCH_SHA:
            print('与上游 patched PE 一致')
        else:
            print('注意：新 SHA-256 与已知补丁值不同，说明本文件还叠加了其它改动')
        return 0

    # --revert
    if not stock.exists():
        raise SystemExit('没有 .stock 备份，无法还原')
    pe.write_bytes(stock.read_bytes())
    print(f'已从 {stock.name} 还原为原厂 {STOCK_SHA[:16]}…')
    return 0


if __name__ == '__main__':
    sys.exit(main())
