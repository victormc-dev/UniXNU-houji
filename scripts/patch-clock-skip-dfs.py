#!/usr/bin/env python3
"""实验开关：跳过 stock ClockDxe 的 Clock_InitDFSDomains（不改 DAL、不删驱动）。

背景（2027-01-01，fw14 插桩 + fw18 顺序修正后）
  * DriverInit 在 RVA 0x7D20 处 `bl 0x49EC` 调 Clock_InitDFSDomains；返回非 0 才走
    "Clock_InitDFSDomains failed." 错误路径（0x7D24 cbnz w0, 0x7AF4）。
  * fw14 屏上点阵停在 0x7D20，且 DAIF.I=0（中断已开），即它是真实等待而非错误返回。
  * 该函数内部（0x4A1C）走 DAL 尾跳 thunk，目标实现依赖 NPA / AOP 服务；PE 里可见
    "aop_apps"、"Unable to send QDSS request to AOP"、"Unable to create NPA handles"
    等字符串 —— 这是 HyperOS 4（OS4.0.100.1）这版 Clock 才有的 DFS 域初始化。
  * 说明：能进桌面的同设备移植用的是更早的 vendor Clock 二进制，其 DriverInit 根本不
    进这段 DFS/AOP 握手，所以"别人不卡 Clock"。

补丁
  RVA 0x7D20: `bl 0x49EC` (0x94000000|imm)  ->  `mov w0, #0` (0x52800000)
  即：不调用 DFS 域初始化，按成功返回，继续后面的 InitCESTA/InitTarget/InitNPA。

用法
  python3 patch-clock-skip-dfs.py --apply     # 打补丁（幂等，写 .stock 备份）
  python3 patch-clock-skip-dfs.py --revert    # 还原为原厂字节
  python3 patch-clock-skip-dfs.py --status    # 只看状态
"""
import argparse
import hashlib
import pathlib
import struct
import sys

RVA = 0x7D20
STOCK_SHA = 'f498e08bf978b36af750a3958c83b788d39f786069d31d6483d4df66d4ce69ba'
STOCK_INSN = 0x94000000 | ((0x49EC - RVA) >> 2 & 0x3FFFFFF)  # bl 0x49EC
PATCH_INSN = 0x52800000                                        # mov w0, #0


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
                                        'uefi-houji/Binaries/houji/QcomPkg/Drivers/ClockDxe/ClockDxe.efi'))
    args = ap.parse_args()

    pe = pathlib.Path(args.pe)
    if not pe.exists():
        raise SystemExit(f'找不到 {pe}')
    data = bytearray(pe.read_bytes())
    stock = pe.with_suffix('.efi.stock')

    insn = struct.unpack_from('<I', data, pe_text_offset(data, RVA))[0]
    state = {STOCK_INSN: 'stock', PATCH_INSN: 'patched'}.get(insn, f'unknown(0x{insn:08x})')
    print(f'file   {pe}')
    print(f'sha256 {hashlib.sha256(data).hexdigest()}')
    print(f'0x{RVA:x} insn 0x{insn:08x} -> {state}')

    if state == 'stock' and hashlib.sha256(data).hexdigest() != STOCK_SHA:
        print('警告：指令对得上但整文件 SHA-256 与已知原厂值不同（可能已被其它脚本改过）')

    if args.status or not (args.apply or args.revert):
        return 0

    if args.apply:
        if state == 'patched':
            print('已经是打过补丁的状态，无需重复')
            return 0
        if state != 'stock':
            raise SystemExit('0x7D20 既不是预期 BL 也不是补丁值，拒绝改写')
        if not stock.exists():
            stock.write_bytes(bytes(data))
            print(f'已写原厂备份 {stock.name}')
        struct.pack_into('<I', data, pe_text_offset(data, RVA), PATCH_INSN)
        pe.write_bytes(bytes(data))
        print(f'已打补丁：mov w0, #0；新 SHA-256 {hashlib.sha256(data).hexdigest()}')
        return 0

    # --revert
    if not stock.exists():
        raise SystemExit('没有 .stock 备份，无法还原')
    pe.write_bytes(stock.read_bytes())
    print(f'已从 {stock.name} 还原')
    return 0


if __name__ == '__main__':
    sys.exit(main())
