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

- houji 真机实测 **16 GiB**（2027-01-02 TWRP root）；`dram_size`/DTS 内存段已改 16 GiB（0x400000000）。跟进：高别名段(0x8c0000000 起)是否需扩 gDramSize span，参照 fuxi/yoga。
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

## G. fw23：UFSDxe 唤醒补丁（2027-01-01，上游评论 8283734425 本机复算）

**上游结论（Kizashi3 评论 8283734425，Issue #2）**
- fastboot boot 经 ABL `ExitBootServices`/`UFSSuspend` 后 UFS 留在 Sleep/PowerDown 低功耗态；原厂 UFSDxe 假设器件刚上电，`w20==0xD0` 路径先发 TEST UNIT READY（`0xca4c`，CDB 全零 opcode 0x00），对未唤醒器件必触发 `04/02`。
- 补丁：`0xD0` 路径改为先发 START STOP UNIT（`0xcb78`，opcode 0x1B，Power Condition=1/ACTIVE，返回值忽略）唤醒器件，再走 Device Descriptor / REQUEST SENSE / 带返回值检查的 START STOP；Sense 解析器（`0xbe30`，仍只对 key=6 重试）未改。

**本机逐比特复算（stock `80a0b886…ed2fc4a1`，151,552 B）**
- 指令核对：`0x0b008` stock `bl 0xca4c`(0x94000691) → 补丁 `mov w1,#1`(0x52800021)；`0x0b00c` stock `cbnz w0,…`(0x35fffd80) → 补丁 `bl 0xcb78`(0x940006db)；`0x0b000` `cmp w20,#0xd0`、`0x0b004` `b.ne 0xb078` 两态相同。
- 被调函数核对：`0xca4c` 内 CDB 全零（opcode 0x00，且是唯一打出 `ufs_error_log: 28b` 的函数）；`0xcb78` 内 `mov w8,#0x1b`、`w19=w1`；`0xd704` 内 `cmp w9,#0xd0; b.eq` ✓。
- 打完补丁后 `.text [0x0b000,0x0b400)` 1 KiB SHA = `b86dca99…ae9798`，与上游 patched 完全一致 ✓。
- 29 个 vendor 驱动 PE 全量比对：27 个与上游 stock 逐字节一致；ClockDxe = 上游 patched `e92f2fec…`；UFSDxe 为我方 stock。本地多出 `RscDxe`/`RscRtDxe`（上游 `b0b17257…` FD 内不含）。
- **未决差异**：我方 stock 与上游 patched 之间，除补丁块 `0x0b000` 外另有两个 4 KiB 块 `0x13000`、`0x14000` 不匹配；OS3/OS4 官方解包 UFSDxe 均为 `80a0b886`。已在 Issue #2 回帖请上游确认这两块是另有改动还是基线版本差异。我方补丁整 PE = `312bd113…e330a4`，不等于上游 `da42c0f6…`（即受这两块影响）。

**fw23 产物（未上机，待相机确认后发车）**
- 补丁脚本：`scripts/patch-ufs-wakeup.py`（`--apply/--revert/--status`，双向哈希校验，`.stock` 备份）。
- FD `182156e2…eb00cd4`（3,145,728 B）；boot.img `88d1421c…fd1b545`；菜单版 `854d792c…da14c1`（186,738,688 B，Restart / Power off）。
- 基线：uefi-houji@2f660c5 + Mu_Basecore cfb93724；重编前已 `git checkout -- .` 复位 MuPatch，清洗环境（去 PYTHONPATH/PYTHONPYCACHEPREFIX/PIP_CACHE_DIR/PYTHONUSERBASE），SSL_CERT_FILE 指向 brew ca-certificates。
- 上游板级核对结论（供后续）：APRIORI 9 条/144 B 与公开 2f660c5 一致；70 条 gMemoryDescriptor + 42 条 gConfigurationDescriptor 与 MemoryMap/ConfigurationMap 一致；BootShim `ad33596a…` 相对原编 `140fdb81…` 仅 `_FillFrame`(0x124)/`_Delay`(0x148) 改 `ret`（去红屏闪烁）；`houji-bcb=recovery`、`houji-autoreboot=0`、`houji-cam=5` 为其本机调试开关；DTB 取自安卓运行期 `/sys/firmware/fdt`（961,025 B，含屏幕参数不入库）。
- 预期：越过 UFSDxe 断言；若 `0x13000`/`0x14000` 两块差异引入新问题，再回查该两段反汇编。

## H. fw23 上机：越过 UFS.c:2544，新断言 RpmbListener.c:160（2027-01-02，屏照 IMG_0838）

**现象（fw23 菜单版 `854d792c…da14c1`，fastboot boot 内存引导）**
- 链路：`PurUtilsDxe → RpmhDxe → NpaDxe → VcsDxe → ClockDxe → ICBDxe → DALTLMM → I2C → [STORAGE] LOAD/START UFSDxe`。
- **原 `ASSERT UFS.c +2544`（Device Error / sense 04/02）已消失**：唤醒补丁使器件协议层不再回 NOT READY。
- 新断言：`ASSERT_EFI_ERROR (Status = Not Found)`，`ERROR: C90000002:V03000007 IO 0135C18E-…-0F0189F76567`，`ASSERT RpmbListener.c +160: !EFI_ERROR(Status)`（OCR 写作 RpmListener.c，UFSDxe 内源文件名为 `RpmbListener.c`）。

**二进制定位（当前工作 UFSDxe = 补丁态 `312bd113…`，151,552 B；反汇编 `work/ufsdxe-rpmb-probe/ufsdxe.asm`）**
- 断言点 `0x141d4`：`mov w1,#0xa0`（行号 160），`x0` 指向串 `0x1d9a4 "RpmbListener.c"`，`bl 0x7b10` = DebugAssert。
- 失败调用：函数 `0x14178` 内 `gBS->LocateProtocol(&GUID@0x20358, NULL, &iface@sp+8)`（`gBS+0x140`）；`tbz x0,#0x3f` 判定错误后落断言。Locate 失败后 `0x14208` 打印 `"RPMBInitProtocols: %r!"`，返回 `EFI_NOT_FOUND` = `0x8000000000000009`。
- 待定位协议 GUID：`9c1eb71f-dd6c-4ed5-9f6a-5cc0ca789f16`（`.data` `0x20358`）。UFSDxe 内三处引用（`0x13654`/`0x14194`/`0x14c00`）均为 LocateProtocol，**无 Install**（纯消费者）。
- 该 GUID 同时出现在 `ShmBridgeDxeLA`(`0x7018`)、`ScmDxeCompat`(`0xb0a8`)、`TzDxeLA`(`0xe158`)；Shm 串 `"Failed to install ShmBridgeProtocol, Status"` → 疑似即 **ShmBridgeProtocol**（Install 调用尚未逐字节确认，待补）。

**基线复核（先对基线再实验）**
- `Platforms/Xiaomi/houjiPkg/Include/DXE.inc` 与上游 `2f660c5` `diff` 为空（清单/顺序一致）。
- Shm/Scm/Tz PE 哈希与上游 29 驱动表一致：Shm `c707335b…`、Scm `10015c43…`、Tz `ab60cb59…`；三者均打包进 FV（`FVMAIN.inf` + `Ffs/` 目录在）。
- 排除：RscDxe/RscRtDxe 在 DXE.inc 中为注释隔离，未进 FD。

**假设与待办**
- 假设 A（根因方向，未排除）：生产者 ShmBridgeDxeLA 在本板 Start 阶段未能安装 ShmBridgeProtocol（SHM/Smem/Smp2p/IPCC 未就绪），Scm/Tz 连带失败，UFSDxe RPMB listener Locate 不到 → Not Found。需早段控制台日志核实。
- 假设 B（**已被上游 8284453960 证实**）：上游 patched UFSDxe 的 `0x13000`/`0x14000` 两块各含 1 处 4 字节孪生跳过补丁（GPTListener.c+163 / RpmbListener.c+160），stock 缺这两处才走到 listener 断言。本机已逐比特复算对齐（见 §I）。
- 取证缺口：屏照上沿被裁，缺 ShmBridge/Scm/Tz 的 `Loading driver` 行与任何 `Failed to install ShmBridgeProtocol` 早段打印；下一轮需从上电起全程录像，保留 DXE 前半段日志。
- 纪律：不得注释/禁用 UFSDxe 或 listener 绕断言；孪生 4 字节与 Clock CESTA 同属临时规避，根因仍要查清 ShmBridge 为何未就绪。

### H 补遗（2027-01-02，fw23 全程录像帧，按用户给定顺序拼接）

**帧归属与顺序（用户 2027-01-02 明确）**
- 给定的三张屏照按以下顺序拼接即为**同一轮启动的全程录像输出**：① `233dec…heic`（DXE 早段：Project Silicium / DxeCore / HOB / 核心驱动到 HiiDatabaseDxe）→ ② `c106d8b7….heic`（BDS/initrd 段：Serial…BasDxe → RfsProtection → UniXNUDxe/UniXNU/HoujiInitrd → initrd scan crc=0525501F、grow Success、GIULIA WIFI）→ ③ 上轮断言帧 `IMG_0838.HEIC`（UFSDxe LOAD+START → `RpmbListener.c:160` Not Found 断言）。
- 当前阻断点仍以 ③ 断言帧为准：`ASSERT_EFI_ERROR (Status = Not Found)`，`ERROR: C90000002:V03000007 IO 0135C18E-97EA-4F9A-96AF-0F0189F76567`，`ASSERT RpmbListener.c +160: !EFI_ERROR(Status)`。
- ② 中出现的 BDS/initrd 行只作为该轮控制台输出的记录，**不作为"已越过 RpmbListener"的推断依据**；是否越过 listener 以 ③ 断言帧为准。
- 保留的源码事实：`RfsProtection.c:118` Locate 的是 `QcomScmProtocol`，`EFI_ERROR` 后 L121 直接 `return EFI_SUCCESS`，属非致命告警，不 halt。

**两个 SCM/TZ 相关协议 GUID 区分（本地 dec 核对）**
- `QcomScmProtocol` = `77ED108D-8524-4B8B-9D2E-34987AECB9C1`（QcomPkg.dec:66）；生产者 `ScmDxeCompat`；消费者含 TzDxeLA / UFSDxe / RfsProtectionLib。
- `9c1eb71f-dd6c-4ed5-9f6a-5cc0ca789f16` = **gEfiShmBridgeProtocolGuid**（上游 8284453960 命名）；本地反汇编坐实生产者 `ShmBridgeDxeLA`：`0x2760` 经 `gBS+0x28`（InstallProtocolInterface）安装，失败串 `"Failed to install ShmBridgeProtocol, Status = (0x%p)"`；同 PE 内另有一份 GUID 副本用于引用。
- `RfsProtection.c:118` Locate 的是 `QcomScmProtocol`；`EFI_ERROR` 后 L121 **直接 `return EFI_SUCCESS`**，属非致命告警，不 halt。
- 依赖链推断：ShmBridge 产 ShmBridgeProtocol → ScmDxeCompat 依赖它构建 QcomScmProtocol → Tz/UFS/Rfs 消费；若 ShmBridge Start 失败，下游 SCM 协议整体缺失。仍需中段日志确认是哪一环 Start 失败。

**取证缺口**：在已给的帧内，仍未见 ShmBridge/ScmDxeCompat/TzDxeLA 三者各自的 `Loading driver`/Start 打印，以及任何 `Failed to install ShmBridgeProtocol` 早段报错；仅凭现有帧无法判定是哪一环 Start 失败、协议未装上。

### I 补遗（2027-01-02，孪生补丁复算对齐，fw24 待构建）

**上游评论 8284453960**：除已复算的唤醒补丁外，UFSDxe 另含两处对称 4 字节；三处共 16 字节还原后整文件反向 SHA-256 与原厂 `80a0b886…` 100% 一致，29 个 vendor 驱动再无隐藏改动。

**本机逐比特复算（脚本 `scripts/patch-ufs-wakeup.py`，4 个站点）**

| RVA | 函数/源文件 | stock word | patch word |
|---|---|---|---|
| `0x0b008` | `ufs_open()` 唤醒 | `0x94000691` `bl 0xca4c` | `0x52800021` `mov w1,#1` |
| `0x0b00c` | `ufs_open()` 唤醒 | `0x35fffd80` `cbnz w0,…` | `0x940006db` `bl 0xcb78` |
| `0x13670` | `GPTListenerAllocMem()` GPTListener.c+163 | `0xB6F80180` `tbz x0,#0x3f,0x136a0` | `0x14000014` `b 0x136c0` |
| `0x141b0` | `RPMBListenerAllocMem()` RpmbListener.c+160 | `0xB6F80180` `tbz x0,#0x3f,0x141e0` | `0x14000014` `b 0x14200` |

- 站点 3/4 语义：LocateProtocol(ShmBridge) 失败后，stock 先断言再用陈旧接口指针调 `[x0,#0x8]` 监听分配回调；补丁无条件跳到 `mov x0,xzr; ret`，跳过断言与回调，返回 `EFI_SUCCESS`，不分配 TZ 监听缓冲。
- 复算结果：打三处补丁后 PE SHA-256 = `da42c0f63f32828d8f45c2aa2efec1d6856ad67646875e98438f26ba4d86ebe1`，与上游 `b0b17257…` 内 UFSDxe 逐字节一致；当前工作树 `Binaries/.../UFSDxe/UFSDxe.efi` 已是该态，`.stock` 为原厂。
- 已发 Issue #2 评论 `8294138510`（双语：复算表 + fw23 断言原文 + 向 ShmBridge 安装失败的前置依赖提问）。
- 下一步：重建 fw24 FD/boot.img 上机；发车前按规矩弹窗确认相机就位。

### J 补遗（2027-01-02，fw24 上机：越过 listener 断言，进到 UniXNU 菜单）

**产物哈希**
- FD `da4ffd0f6e4f390e7b2c0dc3cdc46ebc0fae03086487050c2dacd36746263fe0`（3,145,728 B）；内嵌 UFSDxe PE 复核 = `da42c0f6…`（三处补丁对齐上游）。
- 菜单镜像 `work/fw24/houji-fw24-menu.img` `ef6b7384d6505b1b4cd2de0a01328d531d35b497b65d9ed8585203a15b87da4c`（186,738,688 B）。
- 非菜单 `boot.img` `d96763800770310a89430c078b65d474a6f74dc63e2f8145ca08e5256993ae30`（默认 xnu 条目，超时自动引导）。

**帧证据（四连拍，同一轮 fw24）**
1. `IMG_0842` vendor DXE：PurUtils/Rpmh/Npa/Vcs/Clock/ICB/DALTLMM/I2C → **UFSDxe LOAD/START/RETURN Success**，无 `RpmbListener.c:160` 断言；随后 DRInfoDxe、ConfigWordsDxe、PILProxy、ButtonsDxe、SmbiosTable、Iort、CapsuleRuntime、RealTimeClock、HiiDatabase；`PrepareRfsProtection: Failed to Locate SCM Protocol, Not Found`（已知非致命）；UniXNUDxe/HoujiInitrdDxe；`HoujiGpuPowerDxe` 全流程：12 路 clk + 9 路 map + 3 路 enable、ACP complete=1、domain enable、cold-HUB 200MHz，`result Success complete=1 phase=6 code=0`。
2. `IMG_0843` BDS：`[STORAGE] LOAD/START 41EBB6A6-… ShmBridgeDxeLA`，**`SHM START STATUS: Success LOCATE_STATUS: Success PROTOCOL: A42320A8`**；`ScmDxeCompat IsArmV8Smc() return TRUE`；`RPMBListenerInit: RPMB Listener, Status 0x00000009 / Failed to initialize RPMB Listener, Status 0x00000009`；`GPTListenerInit: GPTListenerParams is NULL / Failed to initialize GPT Listener, Status 0x00000009`；TzDxeLA、BootGraphicsResourceDxe；`CreateFvBootOption: Failed to Read EFI Application Section… Not Found`、`RegisterFvBootOption: Failed to Create a New FV Boot Option! Not Found`。
3. `IMG_0844`：`SetupKeypad: Failed to Locate STI Device Path! Not Found`。
4. `IMG_0845`：**UniXNU 菜单渲染成功**，version 0.1.0，`config \EFI\UniXNU\unixnu.toml`；`[Bds] Connect ConIn failed - Not Found!!!`；条目 `1 Houji fw24 - Restart` / `2 Power off`；`diag FAT=10 [0]HOUJIXNU [1]LOGFS`；`drivers 0 loaded / 0 failed`，`kits 0`，`acpi 0`，`blk 132 max 502448MB`，`pci0 us…`。

**结论**
- 孪生 4 字节规避生效：原 `RpmbListener.c:160` / `GPTListener.c:163` 断言不再 halt，UFSDxe RETURN Success，链路走到 BDS/菜单。
- **假设 A 本轮不成立**：ShmBridgeDxeLA 实际 START + LOCATE 均 Success，`9C1EB71F…` 协议已安装（句柄 `A42320A8`）。RPMB/GPT listener 仍报 `0x9`/NULL，需区分：补丁直接跳过 alloc 回调导致的 listener NULL，还是真实 SCM 协议未就绪。
- 现存非致命告警（未阻断菜单）：RfsProtection SCM Not Found；ButtonsDxe 找不到 PmicGpioProtocol（0xE）；ConfigWords 分区读写 Not Found；ConIn/SetupKeypad STI 设备路径缺失（手机无键盘输入，菜单当前无法手选）；FV Boot Option 注册 Not Found。

**下一步**
- 用非菜单 `boot.img`（`d9676380…`）自动引导默认 xnu 条目，看内核阶段结果；发车前弹窗确认相机就位。
- 根因待查：`ScmDxeCompat` 在 `IsArmV8Smc TRUE` 之后是否成功 Install `QcomScmProtocol`（`77ED108D…`）；RfsProtection 与 listener 的 `0x9` 是否同源。

### K 补遗（2027-01-02，非菜单轮：kernel.macho 读取 `Bad Buffer Size`，定位为 128MiB 限幅）

**屏照原文**：`HOUJI` / `XNU: reading kernel.macho` / `HOUJI XNU: load failed: Bad Buffer Size`。

**定位**
- 报错来自 `uefi-houji/UniXNUPkg/Driver/DarwinBoot/DarwinBoot.c`（`houji.dsc:103` 编译的就是这个包）。`ReadFile()` 唯一的 `EFI_BAD_BUFFER_SIZE` 分支在 `DarwinBoot.c:847-850`：目录 / `FileSize==0` / `FileSize > Limit` 三选一。
- 基线复核：本地 `DarwinBoot.c` 与 `origin/main` 逐字节一致（`git diff` 为空）；上游 `origin/main:1645` 内核读取 Limit 同样是 `SIZE_128MB`，通用上游 `KERNEL_LIMIT = SIZE_256MB`。
- payload FAT 本地 `mdir` 实测：`kernel.macho` = **143,065,088 B（136.44 MiB）**，`SIZE_128MB` = 134,217,728 B（128.00 MiB），**超出 8,847,360 B（8.44 MiB）**；同目录 `kernel.macho.adt` 18,236 B 正常可见。非卷挂载/缺文件问题。
- 侧车限幅未超限：ADT 16MB、trustcache 16MB、gpuaddon 64MB；payload 当前无 trustcache/vroot/gpuaddon 侧车（`NOT_FOUND` 被容忍）。

**改动**
- `DarwinBoot.c:1645`：内核 `ReadFile` Limit `SIZE_128MB` → `SIZE_256MB`（对齐通用上游 `KERNEL_LIMIT`）；窗口 2GB，136 MiB 内核在容量上无冲突。

**fw25 产物哈希**
- FD `569d2b23125b2fc1fb5105deecc6a172e009537ca792e6f3cb90953f65526336`（3,145,728 B）；UFSDxe FFS `pe32[4:]` 复核 = `da42c0f6…`（三处补丁态未变）。
- 新 DarwinBoot.efi `6657325e…`（旧 `ed608c1f…`）；反汇编内核读取调用现场 `mov w2,#0x10000000`（256 MiB），ADT/trustcache 仍 16MB、gpuaddon 仍 64MB。
- 非菜单 `boot.img` `ed06cdc0ddb72fd468620f157ceb3aa61131e10ab08ecd16f91cd3d98d858345`（186,738,688 B）；payload.img `07898607…`（未变，Jan 1 10:25）；dtb `de390458…`。
- 待上机：`fastboot boot` 该镜像；发车前弹窗确认相机就位。

### L 补遗（2027-01-02，fw25 上机：越过 128MiB 限幅，卡在 Mach-O 校验 `Unsupported`；定位为 arm64e MH_FILESET 解析缺失）

**屏照原文**：`HOUJI XNU: validating ARM64 Mach-O` / `HOUJI XNU: load failed: Unsupported`；菜单条目 `1 Xiaomi 14 macOS 27.3 xnu`、`2 Restart`；底部 `DARWINBOOT: no previous handoff breadcrumb (magic=0x14003500)`。

**头部实测**（本机 python 直解 `kernel.macho`）
- magic `0xfeedfacf`，cputype `0x0100000c`（ARM64）；**cpusubtype raw `0xC0000002`（低 24 位=2，arm64e）、filetype=12（MH_FILESET）**，ncmds=97，sizeofcmds=7024；顶层 entry `0xfffffff00bcbd490`。
- 首条 `LC_FILESET_ENTRY`（cmd `0x80000035`）成员名 `com.apple.kernel`，成员 Header 文件偏移 `0x198000`；成员 ft=2、subtype `0xC0000002`、flags `0x80218001`（高位置位），entry 与顶层一致。
- 顶层 10 段：`__TEXT`/`__PRELINK_TEXT`/`__DATA_CONST`/`__DATA_SPTM`/`__TEXT_EXEC`/`__PRELINK_INFO`/`__DATA`/`__LINKEDIT`/`__KLDDATA`/`__BOOTDATA`；入口落在 `__TEXT_EXEC`（maxprot=0x5，EXEC 位在）；段间无重叠；基址 `0xfffffff007004000`、窗口 `0x8870000`（约 136 MiB），2GB 窗口内。
- 顶层无 `LC_SYMTAB`（cmd2，Nsyms=0）；符号查找路径在 `Nsyms==0` 时安全返回 0，探针降级不崩。

**根因**
- houji 分叉 `ParseKernel`（`DarwinBoot.c` 旧 867-941 行）头部校验：`subtype != 0 || filetype != 2` 直接 `EFI_UNSUPPORTED`；只有单层段/入口解析，**无 `LC_FILESET_ENTRY` 成员遍历层**。arm64e 子类型与 FILESET 文件类型均被拒。
- 通用上游拆成 `ParseKernelHeader(Data,Size,Header,Kernel)` + `ParseKernel` 两层：头部校验放宽为 subtype 低 24 位 ∈ {0,2}、根 filetype ∈ {2,12}、成员 filetype=2；顶层 ft=12 时遍历 `0x80000035`，按名定位 `com.apple.kernel`，按成员 Header 偏移递归 `ParseKernelHeader`，并校验成员段被父段覆盖、成员 Entry 与顶层 Entry 一致。

**改动（对齐通用上游，保留 houji 特有逻辑）**
- 旧 `ParseKernel` 改名 `ParseKernelHeader`：偏移全部参数化到 `Header`；头部条件按上游放宽；**保留 houji 分叉自有的 `Command==0x2` LC_SYMTAB 符号表分支**（Symoff/Nsyms/Stroff/Strsize，供后续板级探针）。
- 新增 `ParseKernel` 包装层（上游 214-288 行逐字移植）：先 `ParseKernelHeader(…,0,Kernel)`；非 FILESET 直接返回；FILESET 遍历成员，覆盖校验（Header 文件偏移/VA 命中父段）+ 成员 ft/subtype/flags 高位/Entry 一致性 + 成员段父段覆盖校验。
- 本机复算全部通过：entry 一致、96 个成员段均被父段覆盖、顶层无重叠、`com.apple.kernel` 成员 Header `0x198000` 命中父段 `__PRELINK_TEXT`（foff=0x8000，VA 0x…719c000 一致）。
- 未动 D3/PMGR/AMFI/IMG4 hook、向量探针、ConsoleMirror 等板级逻辑；`WINDOW_SIZE=2GB`、`BLOCK_SIZE=SIZE_2MB` 维持 houji 原值。

**fw26 产物哈希**
- FD `039ab816f0bcfbfcf80af734d2d8313af09ba761fb48e2ac6ea982db5d30d0aa`（3,145,728 B）；UFSDxe 复核 = `da42c0f6…`（三处补丁态未变）；dtb `de390458…`；shim 352 B；payload.img `07898607…`（未变）。
- 新 DarwinBoot.efi `7b226eb5389fe288dcfd6ac74228504638b61ccc88999184281a1d89d29835d5`（strings 含 `com.apple.kernel`，FILESET 包装层已编入）；反汇编内核读取现场 `mov w2,#0x10000000`（256 MiB 限幅保留）。
- 非菜单 `boot.img` `d2ef8809307560a60c504f9e842a4aee5e0c3ab2ce23d148e0323eb05f610aff`（186,740,736 B）。
- 待上机：`fastboot boot` 该镜像；发车前弹窗确认相机就位。

### M 补遗（2027-01-02，fw26 上机：越过 Mach-O 校验，固件阶段 EL1 data abort；定位为 PatchLateBridge 前置 Context 槽为 0 下溢解引用）

**屏照原文**（IMG_0847）：ARM64 异常寄存器转储；`ESR 0x96000005`、`FAR 0x18B900078A`、EC `0x25`、IL `1`、ISS `0x5`；`Data abort: Translation fault, first level`；`ASSERT [ArmCpuDxe] CpuExceptionHandlerLib,c(438)`；`Synchronous Exception at 0x…A4210E68`。

**反汇编解码**（运行时镜像基址 B=`0xA4200000`）
- ELR RVA `0x10E68` = `ReadUnaligned32`（U32）内 `ldrb w8,[x19,#2]`；x19=`0x18B9000788`=入参 x0。调用点 RVA `0xd150: bl 0x10e3c`，返回 `0xd154`；同函数另有 `bl 0x10ef0`（U64）。
- PDB inlinee 编号 0x1039=PatchEarlyVectors、0x103A=PatchKernelProgress、0x1041=PatchLateBridge，均 LTO 内联进 `Boot`（父 2432）。
- 0xD000–0xE3D4 段为内联探针；0xd150 现场：`ldr w24,[x8,x26,lsl#2]`（32 位偏移表 @rdata `0x13000+0x11c`，8 项）、`x0=x8+x24`、`bl U32`；循环计数 `x26` vs `8`。与 `PatchLateBridge` 的 `Offsets[8]` 八站点循环逐一对上。

**根因（复算逐字节命中）**
- 依赖链：`PatchKernelProgress` 写 `Context[28..33]`（Returns[0..5]，行 717）与 `Context[54]`（行 722）；`PatchLateBridge` 行 1227 `ArmInit = Address + Context[33] - Kernel->Base - 4`。
- 本 27.3 内核签名与老钉住内核不符，`PatchKernelProgress` 在站点签名校验（行 707-711）提前 `EFI_UNSUPPORTED`，**未回填 Context 槽**；`Context[33]=0`。
- 复算（Address=`0x8C0004000`，Base=`0xfffffff007004000`）：`ArmInit = 0x8C0004000 + 0 - 0xfffffff007004000 - 4 = 0x18b8fffffc`；`Site = ArmInit + Offsets[0]=0x78c = 0x18B9000788`，与 FAR `0x18B900078A`（Site+2）一致。
- 顺序缺陷（基线 `origin/main` 既有，非本轮解析引入）：`PatchLateBridge` 的八站点解引用循环在**钉住镜像 extent 校验（旧行 1287）之前**执行；老钉住内核上 Context[33] 已被回填，掩盖了该顺序问题。我方 FILESET 解析放开后执行流首次到达此探针才暴露。

**改动（只修根因，不禁用探针）**
- `PatchLateBridge`：把钉住镜像 extent 校验（`Kernel->Base != 0xfffffff003dc8000` 或 End 区间 `0x8000000..0x84000000`）上移到函数最前（变量声明之后、StubBytes 守卫与八站点循环之前），任何由前置 Context 槽派生地址之前先校验；非钉住镜像干净 `EFI_UNSUPPORTED` 返回，不再下溢解引用。
- 复核其余探针：`PatchEarlyVectors`（766/777）、`PatchKernelProgress`（633/644/682/699）所有站点/目标在解引用前都做了 `Address..Address+Used` 范围校验；同类下溢解引用隐患仅 LateBridge。
- 解析层复核：我方 `ParseKernelHeader/ParseKernel` 与通用上游 136-208/214-288 一致（仅多保留 houji 特有 `Command==0x2` LC_SYMTAB 分支）；Base/End/Entry 取自顶层段，`0x7004000`/`0xf874000` 正确，未算错。

**fw27 产物哈希**
- FD `9bb333edd0c37bc3162d02813c9ae128b06de6aeec5ec8e3a6f672a0ccbd85170645a6438212358e43b34c9e98c31be8da005d110c0450145360bb1de8453a68`（3,145,728 B）；新 DarwinBoot.efi `cf40b2d0…`（OUTPUT，94,208 B）。
- boot.img `44a97eccd5489eb3bc34a20fde5ae92bbf19b9eaeefe9a30fddd612ef82200d7534980139d4b28ce3e1d5897ecfc3433508337ec0f4af880da1051e9c291005f`（186,740,736 B）；本地副本 `work/fw27/houji-fw27-boot.img`。
- 待上机：`fastboot boot`；发车前弹窗确认相机就位。预期 LateBridge/Progress 等老钉住探针全部 skip（`DARWINBOOT: late bridge skipped` / `progress hooks skipped`），若仍在固件阶段 data abort 需继续反汇编下一探针。

**fw27 上机（待屏照回填）**
- `fastboot -s ca4c0d7e boot work/fw27/houji-fw27-boot.img`：Sending 182364 KB OKAY 4.199s，Booting OKAY 0.064s，Finished。
- 下发后 22s：adb/fastboot 均无枚举（未回系统、未留 fastboot）；待屏照确认是停在固件 ASSERT/探针 skip 画面，还是已复位复位吞日志。

**fw27 屏照判读（固件已过探针，停在退出引导服务前后）**
- 探针实际输出：`HOUJI-D3: patched early vectors at 0x8C4CBCE0`；`HOUJI-CINIT-v14: signature mismatch site=2 word=0xEB0900A5 want=0x05033B9F`（Progress 提前退出，未回填 Context）；`HOUJI-SRTRACE-v1: _shared_region_trace_level not in the symbol table`；`DARWINBOOT: progress hooks skipped: Unsupported`；`HOUJI-LATE-v14: image extent 0xfffffff007004000..0xfffffff00f874000 is not the pinned cache`；`DARWINBOOT: late bridge skipped: Unsupported`。
- 退出前打印：`DARWINBOOT: ARM64 va=0xfffffff007004000 pa=0x8C0004000 args=0x8CCB74000 entry=0x8C4CBD490 owned=0x1800000000`；`ramdisk pa=0xAFAD50000 in=0x13FB090 expanded=0x190000000`；`video base=0xFC400000 row=4800 w=1200 h=2678`；`inputs validated: exiting boot services`；`HOUJI-PMGR-v17: ENTRY 0x8C4CBD490 ARGS 0x8CCB74000`；`STEP 0 before ExitBootServices`。此后无新增 DarwinBoot 行，adb/fastboot 均不枚举。
- 复核（均与上游/基线一致，未漂移）：Args 填充（Revision/Version=2、VirtualBase/PhysicalBase/MemorySize/TopOfKernelData/Video/DeviceTree/CommandLine）与通用上游 1237-1247 行逐字段一致；BootArgs.h ABI 一致；退出循环 GetMemoryMap/ExitBootServices/重试顺序未改；内核入口 `0x140006f3` B 分支段内有效（目标 `0xbcbf05c`），首条 `msr spsel,#0`/`daifset,#15`/`mov x20,x0`，从 args +8/+0x10/+0x18 读 VirtualBase/PhysicalBase/MemorySize，为标准 XNU start。
- 窗口：WINDOW_SIZE 宏=0x80000000(2GB)，但 ADT 给出 WindowSize=0x180000000(6GiB) 覆盖宏（行 1757）；high DDR 0x980000000/0x180000000，基线设计。
- 待区分两假设：(a) ExitBootServices 自身挂死/返回错误后 CpuDeadLoop（framebuffer 未被 DarwinEnter 重绘，屏上 UEFI 文字仍完整，倾向此侧）；(b) 已进内核早期干净挂起/被掩盖的异常。下一步 fw28 仪表化：循环内打印 GetMemoryMap Status/MapSize、ExitBootServices Status，确认是否到达 DarwinEnter。

**fw28 仪表化上机（待屏照回填）**
- 退出循环加打印：`memmap ok attempt=%lu mapsize=%lu key=%lx stride=%lu`；失败 `memmap failed status=%lx`；`ExitBootServices status=%lx attempt=%lu`。
- boot.img `964b22940f293951cd66816800ab75856d49b1b7d3b9eba9cd4b71dc349a3d8c6be23b707e941b969c1a727af24f3f1c6e90fcab49fbeb4eac07e69a0d46eb03`；本地副本 `work/fw28/houji-fw28-boot.img`。
- fastboot boot OKAY 后 15s 仍无 adb/fastboot 枚举；待屏照读 memmap/EBS status 行，判定 EBS 挂死/失败还是已进 DarwinEnter。

**§N EBS INVALID_PARAMETER 复核与临界区还原（2027-01-02，Codex 咨询 + 本机独立复核）**

- 现象：fw28 退出循环三拍 `ExitBootServices` 均返回 `0x8000000000000002`（EFI_INVALID_PARAMETER，码 2）；`GetMemoryMap` 成功（mapsize=4224、stride=48、88 描述符）。
- Mu 判定链（本机源码复核）：`CoreExitBootServices`(DxeMain.c:778-809) 不校验 ImageHandle；唯一错误返回透传 `CoreTerminateMemoryMap(MapKey)`(Page.c:2419-2474)。码 2 仅三处：(a) `MapKey != mMemoryMapKey`(2466-2468)；(b1) runtime 段 Start 未对齐；(b2) runtime 段 End+1 未对齐。Key 比较先于对齐检查。
- 粒度：AArch64 带 `__DEPRECATED_AARCH64_4K_RUNTIME_GRANULARITY`，runtime 对齐粒度=4KB（0x1000），64KB 假设排除。
- **复核纠正我此前两处错误：**
  - B5 不成立：`EFI_MEMORY_TYPE_STATISTICS` 字段顺序是 `Special` 在前、`Runtime` 在后（MemoryBin.h:16-24）。Runtime=TRUE 的类型只有 **5 RuntimeServicesCode、6 RuntimeServicesData、13 PalCode**；Reserved/ACPIReclaim/ACPINVS/Unaccepted 均为 Runtime=FALSE，不进 EBS 对齐检查。
  - B7 不成立：`Print()` 走 UefiLib `InternalPrint`(UefiLibPrint.c:65-86)，`AllocatePool((PcdUefiLibMaxPrintBufferSize+1)*2)`=642B(0x282，Pcd 默认 320) → `OutputString` → `FreePool`。池页增长/回收经 `CoreAllocatePoolPages→CoreConvertPages→CoreAddRange` 会 `mMemoryMapKey+=1`。BasePrintLib 只提供格式化，不等价于零分配。
- 根因判断（branch a，高度可信、运行时尚未闭环）：fw28 在最后一次 `GetMemoryMap` 与 `ExitBootServices` 之间插入的诊断 `Print`（及 fw29 遍历块的多次 Print）属于引导服务调用，可能改变内存映射、抬高 MapKey，导致传入 Key 与内部 `mMemoryMapKey` 失配。屏上 Key AA4→AB0→ABC 每拍 +0xC 与该机制吻合，但未抓取 EBS 入口时的内部 Key 做闭环。
- 另一独立隐患：EBS 成功后 Mu 已置 `gBS=NULL`/`ConOut=NULL`(DxeMain.c:841-858)，此时再 `Print` 会走失效服务；故 EBS 后也不得用 `Print`/`DiagDraw`（后者内部 `gBS->LocateProtocol`，约 1461 行），需要阶段标记时用 EntryDiag2.S 的纯 framebuffer 例程。
- 上游映射重标（DescribeInputs/ReleaseOutsidePayload/OutsideRangesEx/DescribeWindow）改的是调用方持有的 Map buffer；`CoreTerminateMemoryMap` 只收 MapKey、遍历内部 `gMemoryMap`，两者不相干，搬回重标逻辑不能修复 MapKey 失配。
- 屏照读数订正（以代码反算为准）：Args=`0x8C8874000`（`ALIGN_VALUE(Address+Kernel.End-Kernel.Base,16KB)`；Address 0x8C0004000 + 0x08870000），Owned=`0x180000000`(6GiB，非 0x1800000000)，Height=2670；此前 0x8CCB74000/0x1800000000/2678 为点阵误读。
- **处置（已落到本机树）**：退出循环还原为基线 2f660c5 语义——临界区零引导服务调用，移除 `memmap ok`/`memmap failed`/`ExitBootServices status` 三处诊断 Print、整段 runtime 遍历块；错误分支直接 `goto Fail`/`CpuDeadLoop`。DarwinBoot.c 剩余未提交 diff 仅业务改动：FILESET 两层解析、256MB 读限幅、LateBridge extent 校验上移。
- 待上机区分：还原后若 EBS 通过 → DarwinEnter → 进 XNU，则本轮 EBS 报错确由诊断过程引入；若仍三拍码 2，再回 branch(b) 或排查 Key 失配的其他来源。**注意 fw27 的静默停顿可能是 EBS 成功之后的另一故障**（缓存/MMU/异常向量/XNU 入口），不要与本轮 EBS 报错混为一谈。

## N. round17 挂根 ENOENT 的离线定因（2027-01-02，append-only）

**症状**（round17 串口 647 行，无 panic）：`Got boot device = IOService:/NativeUfs/NativeUfsBlock/IOBlockStorageDriver/
Native OS Media/AppleAPFSContainerScheme/AppleAPFSMedia` → `BSD root: disk7, major 1, minor 10` →
`container_rootmount:2689: Can't find AppleAPFSMedia for devvp …(root_device)` →
`apfs_vfsop_mount:2650 unable to root from devvp …: 2` → `cannot mount root, errno = 19`，9 次 mount 全失败。

**取证手段**：`kernel.macho` 是 MH_FILESET，`llvm-objdump --start-address` 对 `__TEXT_EXEC` 无输出；改为按段表
（`__TEXT_EXEC` va `0xfffffff008b40000` / fileoff `0x1b3c000`）算偏移、抠函数字节、拼单节 MH_OBJECT 后反汇编，可得真实地址。
函数体 `_container_rootmount` `0xfffffff00b747a00..0xfffffff00b74aa24`（`0x3024` B）。

**结论（三级）**：
1. `2689` 这条日志的唯一出口 = `0xfffffff00b74808c` 汇合块，末尾 `0xfffffff00b7480d0: mov w19,#2` 直接返回 `ENOENT`。
   汇合进该块的三条 `cbz` 在 `0xfffffff00b747ddc` / `0xfffffff00b747e14` / `0xfffffff00b747f64`。
2. 这三个判空都发生在 `lookup_registry_devno()`（`0xfffffff00b7315a8`）之后：该函数按 `BSD Major`/`BSD Minor`
   找 IOService，出参 bool = `IOObjectConformsTo(found,"AppleAPFSVolume")`；随后
   `get_child_entry(service,"AppleAPFSContainerScheme")` → `get_child_entry(scheme,"AppleAPFSMedia")`，
   `get_child_entry`（`0xfffffff00b748940`）是**遍历 IOService plane 子项、按类名 `IOObjectConformsTo` 匹配**。
   round17 日志既无 `2626 boot from ramdisk` 也无 `2646 Can't find (IOMedia) object`，故失败严格在
   「容器媒体 → scheme → media」的**向下子节点链**上。
3. 与三条基线 + 8Gen3 参考的差集（详见 HANDOFF §9.3）里，唯一直指本症状的是 **VerifiedRoot 授权链**：基线②
   显式传 `houji-rootauth-skip=1`，关掉 `NativeUfs.cpp:4479/4489` 的两个 `native_verified_block_*` 函数；我们没传，
   于是 ROT/manifest 恒失败（日志中 `apfs_extract_rot_hash_arm … system-volume-auth-blob` 与
   `import_ibot_forwarded_rothash … error 2`）。caihong 的 `root_match_volume_uuid` 同样是 OS 卷 UUID，说明
   「根 = OS 窗口卷」这个选择本身没错，**不要**据此改窗口发布顺序。

**下一轮变量顺序**（一次只改一个）：① 仅加 `houji-rootauth-skip=1` → `payload` → `bootimg` → 上机；
② 仍 2689 则再加 `boot-uuid` / `apfs-preboot-uuid`（同 caihong，值取 OS 卷 UUID）；
③ 仍 2689 才在 NativeUfs 加「devno 命中节点的类名 + 父链」只读打印（不用会 trap 的探针）。
