# 第二张屏照逐行核对（2027-01-01，DXE 初始化全过程）

对应照片：`IMG_0781_still.heic`（1920×1080，拍后旋转 −90° 成正向）。本文件把这一屏**逐行**转写，
并逐行与仓库里的 `houji.fsc/fdf`、`Include/DXE.inc`、`board.toml`、驱动常量对照。

**证据等级**：仍是屏照（画面状态），不是解码日志。下表「判定」区分「与仓库文件逐字相符」与「屏幕直读、无法交叉验证」。
切图：`shots3/{rot-90.png, ban.png, map0.png, m0..m3.png, hob.png, d0..d3.png}`；文本区 x≈40–1010、y≈40–1330，行高 ≈21 px。

## 1. 逐行转录

### 1.1 PEI → DXE 交接（横幅与 DxeCore）

| # | 屏幕原文 | 判定 |
|---|---|---|
| B1 | `Project Silicium for Xiaomi Xiaomi 14`（左端被边框挡住，起首字符不可见） | 与 `houji.dsc` 的 `PcdSmbiosSystemManufacturer="Xiaomi"` + `SystemModel="Xiaomi 14"` 组合一致；起首字缺失 |
| B2 | `Firmware Version 4.0 Build at 02:49:24 on Dec …`（年份被边框挡住） | 屏幕直读；**这是固件自带版本串（12 月构建）**，不是我们 1 月 1 日 10:26 那次构建的戳；说明该字符串来自被引入的 vendor 模块 |
| B3 | `4DBPROBE-QCOM: Schedular=0xA703FD38 DtbExt=0xA70xx…x8` | 屏幕直读（右侧被边框截断）；`Schedular` 拼写即源码拼写 |
| B4 | `Loading DxeCore at 0x00A52C0000 EntryPoint=0x00A52CDCE8` | 屏幕直读，与 DxeCore 加载格式一致 |
| B5 | `HOBLIST address in DXE = 0xA5103018` | 屏幕直读 |

### 1.2 DXE 内存映射（关键区段，按屏幕顺序）

| # | 类型 | 区间 | 说明 |
|---|---|---|---|
| M1 | `00000004` | `0xA2C00000 - 0xA2CFFFFF` | 1 MiB |
| M2 | `00000004` | `0xA2D00000 - 0xA2FFFFFF` | **3 MiB = 我们的 FD 区**（`SILICIUM_UEFI.fd` 3 145 728 B = 0x300000） |
| M3 | `00000004` | `0xA3000000 - 0xA31FFFFF` | 2 MiB |
| M4 | `00000006` | `0xA3201000 - 0xA3201FFF` | 4 KiB |
| M5 | `00000004` | `0xA3202000 - 0xA3204FFF` | 12 KiB |
| M6 | `00000006` | `0xA3205000 - 0xA320CFFF` | 32 KiB |
| M7 | `00000004` | `0xA320D000 - 0xA324CFFF` | **UEFI 主核栈**：起点与 `houji.dsc` 的 `PcdCPUCoresStackBase = 0xA320D000` 逐字相同 |
| M8 | `00000004` | `0xA324D000 - 0xA32D8FFF` | |
| M9 | `00000004` | `0xA32D9000 - 0xA36D8FFF` | |
| M10 | `00000004` | `0xA36D9000 - 0xA3AD8FFF` | |
| M11 | `00000004` | `0xA3AD9000 - 0xA3BFFFFF` | |
| M12 | `00000007` | `0xA3C00000 - 0xA60FFFFF` | 0x2500000 = 37 MiB，type 7 = 常规可用内存（分配从这里顶端往下掏） |
| M13 | `00000000` | `0xA7000000 - 0xA70FFFFF` | 1 MiB 保留 |
| M14 | `00000000` | `0xA7100000 - 0xA7FFFFFF` | 15 MiB 保留（ramoops 区，与 dsc 注释「避开 ramoops@0xA7000000」一致） |
| M15 | `00000000` | `0xA8000000 - 0xB7FFFFFF` | **0x10000000 = 256 MiB 保留：正好等于 `HOUJI_SCAN_START(0xA8000000)` 到 `HOUJI_SCAN_END(0xB8000000)` 减一字节** |
| M16… | `00000004` | `0xA60FF000`→`0xA60E5000` 等，一页一条 | 从 M12 顶端往下掏的逐页分配（驱动镜像/栈），约 40 条 |

之后紧接：`Memory Allocation 0x00000004 0xA320D000 - 0xA324CFFF`（重复出现一条）、
`0xA60CF000 - 0xA60DEFFF`（128 KiB）、`0xA59E4000 - 0xA60CEFFF`、`0xA52FA000 - 0xA59E3FFF`（0x6EA000 ≈ 7.26 MiB，这是解压后的 DXE FV 落位）、
`0x00000003 0xA52CC000 - 0xA52F9FFF`（两条）。

### 1.3 FV HOB

| # | 屏幕原文 | 判定 |
|---|---|---|
| H1 | `FV Hob　0xA2D00000 - 0xA2FFFFFF` | 3 MiB，与 M2 同一段；长度与我们 FD 的 3 145 728 B 相同 |
| H2 | `FV Hob　0xA52FA000 - 0xA59E2FFF` | 0x6E9000 ≈ 7.23 MiB，解压后的 `FVMAIN` |
| H3 | `FV2 Hob　0xA52FA000 - 0xA59E2FFF` + `00000000-…-000000000000 - 9E21FD93-9C72-4C15-8C4B-E77F1DB2D792` | 该 GUID 正是 `houji.fdf` 里 `FILE FV_IMAGE = 9E21FD93-…` 的内层 FFS2 文件 GUID，**与本仓 FDF 逐字相同** |
| H4 | `FV3 Hob　0xA52FA000 - 0x59E2FFF - 0x0 - 0x1` | 屏幕直读（第二列前两位被边框吃掉） |

### 1.4 驱动 dispatch（屏幕最后一屏）

| # | 载入 | 入口 | 模块 | 入口−载入 |
|---|---|---|---|---|
| D1 | `0xA4B21000` | `0xA4B22AEC` | `PcdDxe.efi` | +0x1AEC |
| D2 | `0xA5130000` | `0xA5140BA0` | `ReportStatusCodeRouterRuntimeDxe.efi` | +0x10BA0 |
| D3 | `0xA4AD0000` | `0xA4AE0AEC` | `StatusCodeHandlerRuntimeDxe.efi` | +0xAEC |
| D4 | `0xA4A60000` | `0xA4A70AEC` | `RuntimeDxe.efi` | +0xAEC |
| D5 | `0xA4A35000` | `0xA4A36FF4` | `ArmCpuDxe.efi` | +0x1FF4 |
| D6 | `0xA4A2A000` | `0xA4A2BC48` | `ArmGicDxe.efi` | +0x1C48 |
| D7 | `0xA4A22000` | `0xA4A23AEC` | `MetronomeDxe.efi` | +0x1AEC |
| D8 | `0xA4A19000` | `0xA4A1AAF0` | `ArmTimerDxe.efi` | +0x1AF0 |
| D9 | `0xA4845000` | `0xA4846AEC` | `SecurityStubDxe.efi` | +0x1AEC |
| D10 | `0xA4A10000` | `0xA4A11AEC` | `WatchdogTimer.efi` | +0x1AEC |
| D11 | `0xA4620000` | `0xA4630B??` | `VariableRuntimeDxe.efi` | 屏幕截断，低位不可辨 |
| D12 | `0xA4990000` | `0xA49A0AEC` | `EmbeddedMonotonicCounter.efi` | +0x1AEC |
| D13 | `0xA47E0000` | `0xA47F0B8C` | `ResetSystemRuntimeDxe.efi` | +0xB8C（末位存疑） |
| D14 | `0xA494B000` | `0xA494CAEC` | `HiiDatabase.efi` | +0x1AEC |
| D15 | `0xA4938000` | `0xA4939AEC` | `DevicePathDxe.efi` | +0x1AEC |
| D16 | `0xA497A000` | `0xA497BAEC` | `SimpleFbDxe.efi` | +0x1AEC |

D16 之后屏幕下方全黑，没有第二条任何输出。

## 2. 这一屏与仓库文件的对齐

1. **FD 尺寸**：`FV Hob` 与 `M2` 都是 `0xA2D00000–0xA2FFFFFF`（0x300000 = 3 MiB），与我们 `SILICIUM_UEFI.fd` 的 3 145 728 B **完全一致**；stock 包里的 `bin/firmware/uefi.img` 是 2 949 120 B（0x2D0000），对不上这一行。
2. **栈起点**：`M7` 的 `0xA320D000` 与 `houji.dsc` 的 `PcdCPUCoresStackBase` 逐字相同。
3. **FV 内层 GUID**：`H3` 的 `9E21FD93-9C72-4C15-8C4B-E77F1DB2D792` 与 `houji.fdf` 里 `FV.FVMAIN_COMPACT → FILE FV_IMAGE` 的 GUID 逐字相同。
4. **驱动顺序**：D1–D16 的顺序与 `Platforms/Xiaomi/houjiPkg/Include/DXE.inc` 的行序一致（`Pcd`→`ReportStatusCodeRouter`→`StatusCodeHandler`→`RuntimeDxe`→`CpuDxe`→`ArmGicDxe`→`Metronome`→`TimerDxe`→`SecurityStub`→`WatchdogTimer`→`Variable`→`EmbeddedMonotonicCounter`→`ResetSystem`→`HiiDatabase`→`DevicePath`→**`SimpleFbDxe`（DXE.inc 第 29 行）**）。
5. **下一跳就是 A 屏的第一行**：`DXE.inc` 第 30 行是 `EmbeddedPkg/SimpleTextInOutSerial/SimpleTextInOutSerial.inf`，而上一张 19 行屏照的第一行正是 `Loading driver at … SimpleTextInOutSerial.efi` —— 两屏在这三行上首尾相接，是同一条 dispatch 链的两个时刻。

   但**不要把 A 屏的行序当成完整 dispatch 顺序**：A 屏 `PrintDxe`（DXE.inc 第 31 行）之后紧跟的是 `HoujiInitrdDxe`（第 52 行），中间 20 行驱动（`GraphicsConsoleDxe`/`DiskIoDxe`/`FAT`/`BdsDxe`…）全不在 A 屏上；且本仓 `HoujiGpuPowerDxe/HoujiStorageProbe.c` 有 3 处 `gST->ConOut->ClearScreen()`。所以 A 屏更可能是「被清过屏、且只截到一段」的画面，A 里 `HoujiInitrdDxe` 靠前出现只证明它**那一次确实被 dispatch 过**，不能用来推 FV 顺序。

## 3. 三条由此可定的结论

1. **DXE 初始化本身是好的**：DxeCore 起来、内存映射建好、FV（含 7.23 MiB 解压后的 `FVMAIN`）被正确处理、16 个通用驱动依次 dispatch，没有一条 ASSERT。
2. **暂存窗口在正常路径上就是「保留区」**：`0xA8000000–0xB7FFFFFF` 以 type 0（`EfiReservedMemoryType`）出现，长度 256 MiB，边界与我们驱动的扫描窗口**恰好重合**（结束于 `0xB8000000` 前一字节）。这说明：**窗口本来就存在、本来就读得到**，所以 `payload not found` 只能是「ABL 没往这里放东西」或「放了但不是我们要的卷」，不可能是「这块内存没被描述/被别的东西占了」。
   顺带：`PinStagingWindow()` 在这一路径下是多余的保险（type 0 本来就不会被分配），但保留无害。
3. **`DALModEnv.c +115` 一定发生在本屏之后**：本屏 16 个驱动里没有 DAL 系模块（`DALSys` 在 `DXE.inc` 第 64 行，晚于全部 D1–D16），所以那条断言只可能出现在 vendor 批次（`EnvDxeEnhanced`/`DALSys`/… 之后），与 A 屏的行序吻合。

## 4. 与本轮记录的冲突之处（自我更正）

上一轮我在 `porting.toml` 里写过「pram 覆盖 `0xA7000000–0xAB000000`，ramdisk 落点 `0xA8000000` 落在其中」。**这条更正本身是错的**：
本屏的映射把保留区切成 `0xA7000000–0xA70FFFFF` + `0xA7100000–0xA7FFFFFF`（合计 16 MiB，止于 `0xA7FFFFFF`），
再往上 `0xA8000000–0xB7FFFFFF` 是**另一段**独立保留区（即我们的窗口）。
所以 `0xA8000000` **不在** `0xA7000000` 那段里，原先「不重叠」的说法是对的，我那次「更正」把 ADT 里的尺寸字段当成保留区长度，反而把对的改成了错的。以本屏为准。

## 5. 这张屏照**不能**说明什么

- 不能说明「dispatch 死在 `SimpleFbDxe`」：屏上最后一行之后是空的，既可能是拍摄时还没继续，也可能是就在这一跳断了。单张照片分不开这两者（这正是本轮要改的采样纪律：从 `fastboot boot` 前 1–2 s 起连拍/录屏）。
- 不能说明这屏与 A 屏是同一次开机：这屏从 PEI 横幅起就有输出，A 屏第一个可见行是 `SimpleTextInOutSerial`（而且 A 屏上方空白、行序不连续，见 §2.5 的说明）。同一条链，但可能是两次开机、也可能 A 屏是清屏后的一段。
- 不能说明 `0xA8000000` 里当时有没有数据：这屏没有 `[HOUJI INITRD]` 任何行（还没轮到它）。
