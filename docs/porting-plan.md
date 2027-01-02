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
