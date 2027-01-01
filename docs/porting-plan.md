# houji macOS 27.3 移植清单

> 本文件是"houji 板级资产 + sheng macOS 27.3 语义"的移植任务分解，随每轮进展更新（append-only）。
> 结论都来自已读取的真实源码/补丁，未经验证的标 `[TODO]`。

## 核心结论（复核后修正）

1. **GPU 不是"从零写 Adreno 750 驱动"**。Kizashi3 的 `build-houji-gpu.py` 注释明确：
   > Adreno740 is copied to build/nx769j-gpu/adreno740 first and patches/drivers/Adreno740/*.patch applied there.
   即 houji 的 GPU 内核驱动 = **UniXNU 的 Adreno740 内核框架 + 5 个 A750 适配补丁**。sheng（macOS 27.3）用的也是同一个 Adreno740 框架。所以缺口是"把 A750 适配补丁 + package-gpu 板级数字移植到 macOS 27.3 构建链"，不是重写。
2. **内核补丁分两类**：通用 native 补丁由 UniXNU 主仓库随 xnu 版本维护（xnu-12377 上已有对应），真正要移植的是 **houji 板级补丁**（约 50 个，见下）。

## A. houji 板级补丁：xnu-11417 → xnu-12377 移植

来源：`Kizashi3/UniXNU-houji/patches/xnu-11417/`（series 顺序）。

**核心启动（已移植 8 个，落盘 `patches/xnu-12377/`，`git apply --check` 全绿）**
- ✅ `houji-arm64e-sm8650-boot.patch` — SM8650 boot 初始化（仅 cpu_ttep flush + include；4K 项跳过）
- ✅ `houji-39bit-va-t0sz25.patch` — SM8650 VA 位宽 / TCR.T0SZ
- ✅ `zzyf-houji-pmap-batch-wimg-civac.patch` — 非 Apple SoC pmap WIMG dc civac
- ✅ `zzyf-houji-amp-edge.patch` → `houji-amp-edge.patch` — SM8650 AMP 异构拓扑
- ✅ `houji-persistent-early-log.patch` — 持久早启动日志
- ✅ `houji-con-ring.patch` — console ring（去掉 iOS18 applelogo RLE）
- ✅ `houji-msgbuf-16m.patch` — 16M 消息缓冲
- ✅ `source-storage-runtime.patch` — macOS 27.3 source storage 运行时注册（对照 sheng，替代 iOS18 source-storage-hook）

**待办（复核判定，非 boot 阻塞）**
- `houji-shared-region-slide-clamp.patch` — 大 dyld cache 防护，待 macOS 27.3 dyld 布局确认
- `houji-video-console.patch` — boot framebuffer 文本模式，待显示阶段
- `houji-p3x-power-sched-storage.patch` — vnodes 下限，非阻塞

**外设（第二优先级）**
- `houji-wifi-native.patch` / `houji-wifi-kern-event-mcl.patch` / `houji-wifi-build-wiring.patch`
- `zzzb-houji-bluetooth.patch`
- `zzzc-houji-voice-on-ap.patch`
- `zzza-houji-location-eureka.patch`

**iOS 18 专属（macOS 27.3 不需要，跳过）**
- `houji-ios18-daemon-polish.patch`
- `houji-ios18-apps-and-posterboard.patch`

## B. 驱动补丁：移植到 macOS 27.3 构建链

来源：`Kizashi3/UniXNU-houji/patches/drivers/`。

- `Adreno740/*.patch`（5 个）→ macOS 27.3 的 Adreno740（A750 适配，GMEM/UBWC/一致性）
- `GopFramebuffer/houji-sm8650-display.patch` → DPU 10.0 后端
- `NativeMetal/0005-houji-ios18-nativemetal-v2.patch` → macOS 27.3 的 NativeMetal（用户态 Metal，A750）
- `RamBlock/houji-ramblock-perf.patch`

## C. sheng macOS 27.3 补丁：SM8550 项需 SM8650 化

来源：`UniXNU/UniXNU-sheng/patches/xnu-12377/`（series 顺序）。

- `zzyf-sheng-amp.patch` → SM8650 拓扑（对照 houji `zzyf-houji-amp-edge`）
- `sheng-cpu-sched-ccidx.patch` / `sheng-edge-prime-cpu.patch` / `zzzzzzzzzzz-sheng-edge-matrix.patch` → SM8650 核心/缓存拓扑
- `sheng-psci-idle.patch` / `zzye-sheng-cpu-idle.patch` → SM8650 PSCI
- 其余 macOS 语义补丁（`source-storage-runtime`、`sheng-bootstrap-checkpoints`、`sheng-process-exit-log` 等）可作参考，但板级数字需换 houji。

## D. 组件 macOS 27.3 适配

| 组件 | iOS 18 版（Kizashi3） | macOS 27.3 动作 |
|---|---|---|
| NativeUfs | `drivers/NativeUfs` | 适配（sheng 用 ShengUfs，需对照）|
| HoujiDisplayHid | `drivers/HoujiDisplayHid`（DPU10/touch/panel）| 适配 |
| HoujiUsb | `drivers/HoujiUsb` | 适配 |
| HoujiIris | `drivers/HoujiIris` | 适配 |
| HoujiBluetooth | `drivers/HoujiBluetooth` | 适配 |
| GPU | `package-gpu`（A750 GMU/DVFS/UBWC）| 适配（见核心结论）|
| HoujiPreflight | 无 | **[TODO] 新建**（对应 sheng 的 ShengPreflight）|

## E. 执行顺序

1. ✅ fork `victormc-dev/uefi-houji`（已完成）
2. ✅ clone UniXNU 主仓库 + xnu-12377 源码（已完成）
3. ✅ 移植 A 组核心启动补丁 7 个（`patches/xnu-12377/`，apply 全绿）；GPU 补丁复核完成（6 启用 + 1 iOS18 禁用）
4. `[TODO]` 移植 B 组驱动补丁（GopFramebuffer/NativeMetal/RamBlock）+ C 组 SM8650 化
5. `[TODO]` 组件 D 组 macOS 适配 + 新建 HoujiPreflight + 移植 source-storage-hook
6. `[TODO]` 构建（需 macOS 27.3 IPSW + UEFI + 高通固件）
7. `[TODO]` 真机 `fastboot boot` 迭代验证

## 已知待核验的板级事实

- houji 实机内存 8/12/16 GiB（当前沿用 Kizashi3 的 8 GiB）
- macOS 27.3 卷 UUID（需 seed 生成时确定，当前注释掉）
- `data_gib` / `size_mib` 按 houji userdata 实际空间（~119 GiB）重算

## F. 固件线进展（2027-01-01，fw21 → fw22，append-only）

**结论一：ClockDxe 卡点 = `Clock_InitCESTA` 里的 rail 配置调用，不靠 APRIORI/DEPEX 解决**
- fw21（公开 9 条 APRIORI + 28 个 vendor `.depex` 全 `06 08` + 原厂 ClockDxe `f498e08b…`）在 `21:52:29` 上机，仍停在 `Loading driver … ClockDxe.efi` 之后零输出 → order/policy 不是充分条件（已回帖 `8282514824`）。
- 上游成功 FD `b0b17257…` 内的 ClockDxe PE 是 `e92f2fec…`，与原厂只差 **RVA `0xA810` 四个字节**：`bl 0xa668`(0x97ffff96) → `mov w0, wzr`(0x2a1f03e0)。该点在 `Clock_InitCESTA`(0xA6F4，由 0x7D3C 调用) 第二轮循环里；`0xA668` 内部遍历 `[x19+0x70]` 指针表逐条配 CESTA rail。
- **定位：这 4 字节不是根因修复**，是「未启用 SPMI/PmicDxe 时的临时规避/定位手段」（`DXE.inc` 里 SPMI/PmicDxe 因 `0x0C775008` external abort 被注释，CESTA 依赖的 PMIC/RSC 栈缺席）。
- 复现脚本：`scripts/patch-clock-skip-cesta.py`（`--apply/--revert/--status`，带 `f498e08b…`→`e92f2fec…` 双向校验）。

**结论二：fw22 越过 ClockDxe，卡点前移到 UFSDxe 断言（且与 CESTA 无因果）**
- fw22 = fw21 + 上述 4 字节；FD `329f5c4a…`（3,145,728 B）、菜单版 boot.img `32ad6f5c…`（186,738,688 B）。`22:08:30` 上机：`NpaDxe → VcsDxe → ClockDxe → ICBDxe → DALTLMM → I2C → [STORAGE] LOAD/START → UFSDxe`，随后：
  `UFS Sense Data 70 00 02 00 / 00 00 00 0a / 00 00 00 00 / 04 02 00 00` → `ufs_error_log: 28b` → `ASSERT_EFI_ERROR (Status = Device Error)` → `ASSERT UFS.c +2544`。
- Sense 解码：`resp=0x70`、`sense key=0x02 (NOT READY)`、`ASC/ASCQ=04/02` = **LOGICAL UNIT NOT READY, INITIALIZING COMMAND REQUIRED**。器件能回 0x70 响应 → 链路/UIC/DME/PHY 正常，失败在协议层，**与跳过 CESTA 无因果关系**。
- 二进制定位（`UFSDxe.efi` 无源码，151,552 B）：`0x46ac: mov w1, #0x9f0` = `DebugAssert("UFS.c", 2544, "!EFI_ERROR (Status)")`；上游 0x20 条为 `DEBUG` 打印 + 常量 `0x8000000000000007`。Sense 解析器在 `0xbe30`，`0xbea8` 判 `0x70`、`0xbeb8` 只对 `key=6 (UNIT ATTENTION)` 放行，其余在 `0xbed8` 打印 `"UFS Sense Data"` 并报错。
- 冷启动（长按电源硬断电后 `fastboot boot`）复现 → 非暖复位残留、非偶发。

**结论三：上游成功包里的 UFSDxe 与我们不同，只差 `.text`**
| 段 | 上游 `b0b17257…` | 我方（官方 `uefi.elf` 导入） |
|---|---|---|
| 整 PE | `da42c0f6…d86ebe1` | `80a0b886…ed2fc4a1` |
| `.text [0x1000,0x1f000)` | `cbc0a2ca…ab54e6d8` | `fb0d8d84…337c846a` |
| `.data [0x20000,0x24000)` | `e0f86aa9…ce5ea198` | 同（逐字节相同）|
| `.reloc [0x24000,0x25000)` | `f508caa3…f42817892` | 同（逐字节相同）|

`.data`/`.reloc` 逐字节一致、仅 `.text` 不同 → 同一构建、代码段被改过（与 ClockDxe `0xA810` 同形态）。已在 `Kizashi3/UniXNU-houji#2` 提问其 `.text` 补丁偏移。

**本轮配置要点**
- `board.toml`: `bootimg.image.header_version` 由 4 改回 **0**；实测 fw22 boot.img 头部 `@0x28 = 0` 且 `fastboot boot` 成功（v4 在本机 install 路径会扫空 boot id）。
- `scripts/`: 新增/入库 `extract-vendor-ffs.py`、`gen-houji-apriori.py`、`houji_depex.py`、`restore-houji-depex.py`、`patch-clock-skip-dfs.py`、`patch-clock-skip-cesta.py`。
- 相关产物：`work/fw22/houji-fw22-menu.img`、`work/ufs.asm`（UFSDxe 反汇编）。
