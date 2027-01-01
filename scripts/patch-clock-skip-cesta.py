#!/usr/bin/env python3
"""实验开关：跳过 stock ClockDxe 的 Clock_InitCESTA 子调用（不改 DAL、不删驱动）。

背景（2027-01-01，fw21/fw22 实测 + 上游 Kizashi3 逐比特二分）
  * fw21（9 条 APRIORI + 全部 vendor .depex 写 06 08 + 原厂 ClockDxe）仍然停在
    `Loading driver ... ClockDxe.efi` 之后零输出 —— 说明顺序/policy 不是充分条件。
  * 上游成功 FD `b0b17257…` 内的 ClockDxe 与原厂只差 4 字节；逐层分段哈希把差异钉到
    `.text [0xa800,0xac00)` 这个 1 KiB 子块。唯一改动在 RVA 0xA810。
  * 0xA810 位于 `Clock_InitCESTA`（0xA6F4）第二轮循环里：0xA80C `ldr x0,[x8,x21,lsl #3]`
    取 rail 配置项，0xA810 `bl 0xa668` 调子函数逐条配置 CESTA rail，0xA814 `cbnz w0`
    判错（向上报 "Clock_InitCESTA failed."，0xA6F4 由 0x7D3C 调用，紧跟 0x7D20 的
    Clock_InitDFSDomains 之后）。0xA668 内部 `bl 0x3c74` 取模块私有数据后遍历
    `[x19+0x70]` 指针表（计数 `[x19+0x78]`），逐项 `bl 0x47e0` + `bl 0x4034`。
  * 我方树里 CESTA 依赖的 PMIC/RSC 栈缺席（`DXE.inc` 中 SPMI/PmicDxe 因
    `0x0C775008` external abort 被注释，只剩 RscDxe/RscRtDxe 二进制），所以这段本该
    配 rail 的调用会挂死或失败。

补丁
  RVA 0xA810: `bl 0xa668` (0x97ffff96)  ->  `mov w0, wzr` (0x2a1f03e0)
  即：不执行该轮 rail 配置，直接返回 CLOCK_SUCCESS，继续后面的 InitTarget / InitNPA。

定位
  **这不是根因修复**，是"未启用 SPMI/PmicDxe 时的临时规避/定位手段"；只在需要越过
  ClockDxe 继续验证下游（UFSDxe / GPU / 菜单）时使用，并在文档中如此标注。

用法
  python3 patch-clock-skip-cesta.py --apply     # 打补丁（幂等，写 .stock 备份）
  python3 patch-clock-skip-cesta.py --revert    # 还原为原厂字节
  python3 patch-clock-skip-cesta.py --status    # 只看状态
"""
import argparse
import hashlib
import pathlib
import struct
import sys

RVA = 0xA810
STOCK_SHA = 'f498e08bf978b36af750a3958c83b788d39f786069d31d6483d4df66d4ce69ba'
PATCH_SHA = 'e92f2fecf8a6fdd28eea4f73c13b309c5e1a1a50fa6f70510fbcf2ff9f45367c'
STOCK_INSN = 0x94000000 | (((0xA668 - RVA) >> 2) & 0x3FFFFFF)   # bl 0xa668 = 0x97ffff96
PATCH_INSN = 0x2A1F03E0                                          # mov w0, wzr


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

    off = pe_text_offset(data, RVA)
    insn = struct.unpack_from('<I', data, off)[0]
    sha = hashlib.sha256(data).hexdigest()
    state = {STOCK_INSN: 'stock', PATCH_INSN: 'patched'}.get(insn, f'unknown(0x{insn:08x})')
    print(f'file   {pe}')
    print(f'sha256 {sha}')
    print(f'0x{RVA:x} insn 0x{insn:08x} -> {state}')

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
            raise SystemExit('0xA810 既不是预期 BL 也不是补丁值，拒绝改写')
        if not stock.exists():
            stock.write_bytes(bytes(data))
            print(f'已写原厂备份 {stock.name}')
        struct.pack_into('<I', data, off, PATCH_INSN)
        pe.write_bytes(bytes(data))
        new = hashlib.sha256(data).hexdigest()
        print(f'已打补丁：mov w0, wzr；新 SHA-256 {new}')
        if new != PATCH_SHA:
            print('注意：新 SHA-256 与已知上游补丁值不同，说明本文件还叠加了其它改动')
        return 0

    # --revert
    if not stock.exists():
        raise SystemExit('没有 .stock 备份，无法还原')
    pe.write_bytes(stock.read_bytes())
    print(f'已从 {stock.name} 还原为原厂 {STOCK_SHA[:16]}…')
    return 0


if __name__ == '__main__':
    sys.exit(main())
