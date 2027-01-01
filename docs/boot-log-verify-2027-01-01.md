# 上机屏照逐行核对（2027-01-01，fastboot boot 之后的 UEFI 控制台）

本文件只做一件事：把屏照上的 19 行**逐字**转写下来，并逐行与源码里的格式串/常量对照，
说明哪些字是可信的、哪些结论只能算「画面上看到的」。

**证据等级说明**：来源是手机拍的屏幕照片（1170×2532，拍后旋转 −90°，按行切组放大 2–7 倍读）。
按 `HANDOFF.md` §7 的纪律，屏照只能说明画面状态；下面所有「推断」都标为屏照级，不等同于解码日志。

复核脚本产物（不入库，路径见 `porting.toml`）：`rot.png`、`chunk0..4.png`、`addr1.png`、`tail3.png`、
`err_token2.png`（切图参数：`top≈405`、行高 `≈29 px`、x 从 290 到 1960）。

## 1. 逐行转录与核对

| # | 屏幕原文（逐字） | 核对依据 | 判定 |
|---|---|---|---|
| 1 | `Loading driver at 0x000A4971000 EntryPoint=0x000A4972AEC SimpleTextInOutSerial.efi` | Mu `MdeModulePkg/Core/Dxe/Image/Image.c:869` 的格式串 `"Loading driver at 0x%11p EntryPoint=0x%11p "`；`%11p` = 11 位十六进制、左补 0 | 位宽与格式**完全对得上**（`0x` + 11 位）；值 = 载入 `0xA4971000`、入口 `0xA4972AEC` |
| 2 | `Loading driver at 0x000A47CB000 EntryPoint=0x000A47CCAEC PrintDxe.efi` | 同上 | 同上；入口 − 载入 = `0x1AEC` |
| 3 | `Loading driver at 0x000A47B0000 EntryPoint=0x000A47B1AEC HoujiInitrdDxe.efi` | 同上 | 同上；入口 − 载入 = `0x1AEC`（与 1、2 一致） |
| 4 | `GIULIA WIFI: prepare protocol v5 installed: Success` | `HoujiInitrdDxe/WifiPcie.c:415` `"GIULIA WIFI: prepare protocol v5 installed: %r"`；`%r` 对 `EFI_SUCCESS` 打 `Success` | 逐字命中源码，**无误差** |
| 5 | `[HOUJI INITRD core63-screen-log] scan 0xA8000000-0xB8000000; bytes=0xB000000 crc=0525501F` | `HoujiInitrdDxe.c:451` `"…scan 0x%lx-0x%lx; bytes=0x%x crc=%08x"`；`HOUJI_SCAN_START/END`、`HOUJI_PAYLOAD_BYTES 0xb000000U`、`HOUJI_PAYLOAD_CRC32 0x0525501fU` | 格式对得上（`%lx` 不补零 ⇒ 8/9 位；`%08x` ⇒ `0525501F`）。**注意：bytes 与 crc 是常量，不是实测值** |
| 6 | `[HOUJI INITRD] grow 0x880000000-0x8AF900000: Success` | `mDdrRanges[0] = {0x880000000, 0x8AF900000}` + `HoujiInitrdDxe.c:337` `"grow 0x%lx-0x%lx: %r"` | 首尾两值**逐字相符** |
| 7 | `[HOUJI INITRD] grow 0x8B0000000-0x8B7F00000: Success` | `mDdrRanges[1]` | 逐字相符 |
| 8 | `[HOUJI INITRD] grow 0x8C0000000-0x980000000: Success` | `mDdrRanges[2]` | 逐字相符 |
| 9 | `[HOUJI INITRD] grow 0x980000000-0xB00000000: Success` | `mDdrRanges[3]` | 逐字相符 |
| 10 | `[HOUJI INITRD] grow 0xBE6A0000-0xD8000000: Success` | `mDdrRanges[4] = {HOUJI_OS_TAIL_BASE 0xBE6A0000, HOUJI_OS_TAIL_END 0xD8000000}` | 逐字相符（10 个数全对 ⇒ 这 5 行不存在「数字读错」） |
| 11 | `[HOUJI INITRD] payload not found; no XNU handoff` | `HoujiInitrdDxe.c` 同一字符串 | 逐字相符 |
| 12 | `Error: Image at 000A47B0000 start failed: Not Found` | `Image.c:1902` `"Error: Image at %11p start failed: %r"`（**没有 `0x` 前缀**）；`%r`(EFI_NOT_FOUND) = `Not Found` | 与 3 行同为 `0xA47B0000`；「有 0x / 无 0x」的差别与两处格式串一致 ⇒ 转写可信 |
| 13 | `Loading driver at 0x000A511D000 EntryPoint=0x000A511E000 EnvDxeEnhanced.efi` | 同 1 | 入口 − 载入 = `0x1000` |
| 14 | `Loading driver at 0x000A47B6000 EntryPoint=0x000A47B7000 SmemDxe.efi` | 同 1 | 入口 − 载入 = `0x1000` |
| 15 | `Loading driver at 0x000A479B000 EntryPoint=0x000A479C000 ProjectInfoDxe.efi` | 同 1 | 入口 − 载入 = `0x1000` |
| 16 | `Loading driver at 0x000A4774000 EntryPoint=0x000A4775000 ULogDxe.efi` | 同 1 | 入口 − 载入 = `0x1000` |
| 17 | `ASSERT_EFI_ERROR (Status = Not Found)` | `MdePkg/Library/BaseDebugLibSerialPort` 的 `ASSERT_EFI_ERROR(Status)` 宏打印 | 逐字相符（`%r` → `Not Found`） |
| 18 | `ERROR: C90000002:V03000007 IO E43128A8-8692-42B6-8AFA-676158578D18` | 闭源 vendor（DAL）错误上报格式，本仓无源码 | 屏幕直读；`IO` 也可能是 `I0`（字形分不清），此点**未定** |
| 19 | `ASSERT DALModEnv.c +115: !EFI_ERROR (status)` | vendor 模块的 DEBUG 断言格式 `ASSERT <文件> +<行>: <表达式>`；`!EFI_ERROR (status)` 小写 `status` 在本仓源码**零命中** | 屏幕直读；文件名/行号无法用源码交叉验证（vendor 二进制不在本仓） |

## 2. 三类十六进制风格互证（转写可信度的硬证据）

同一张屏上出现了三种打印风格，且各自落在「它们应该在的行」上：

| 风格 | 出现在 | 源码出处 | 长度 |
|---|---|---|---|
| `0x` + 11 位补零 | 1、2、3、13、14、15、16（`Loading driver at`） | `Image.c:869` `0x%11p` | 正好 11 位 |
| 11 位补零、无 `0x` | 12（`Error: Image at`） | `Image.c:1902` `%11p` | 正好 11 位 |
| 最小位数、不补零 | 5–10（本驱动 `%lx`/`%08x`） | `HoujiInitrdDxe.c` 自有格式 | `0xA8000000`（8 位）、`0x880000000`（9 位） |

三处独立一致，说明这不是「凭印象凑出来的数字」，而是照着格式串一字一字读下来的。

另外两个自洽性检查：

- **入口偏移**：Mu 侧三个镜像（`SimpleTextInOutSerial`、`PrintDxe`、`HoujiInitrdDxe`）的入口都在载入地址 + `0x1AEC`；vendor 四个模块（`EnvDxeEnhanced`、`SmemDxe`、`ProjectInfoDxe`、`ULogDxe`）都在 + `0x1000`。前者是 CLANGPDB 的 PE32（头部 0x1AEC），后者是被 `GenFw` 转成 TE 的镜像（节数据从 0x1000 起）——两套构建产物各自成组，逻辑自洽。
- **内存复用**：`HoujiInitrdDxe` 载入在 `0xA47B0000`，start 失败后 `SmemDxe` 落在 `0xA47B6000`——正好是被释放的这块镜像内存被回收重分配，符合「entry 返回错误 ⇒ DxeCore 卸载镜像、页被释放」。

## 3. 分段结论

1. **控制台与 dispatch 是好的**：`SimpleTextInOutSerial.efi` → `PrintDxe.efi` 最先跑，之后所有输出都打得出来，说明串口文本输出正常。
2. **我们的 Initrd 驱动确实被 dispatch 了，也确实扫了窗口**：`scan 0xA8000000-0xB8000000`，窗口 256 MiB（`0xB8000000−0xA8000000 = 0x10000000`），而 identity 声明的 payload 只有 176 MiB（`0xB000000`）——**窗口比 payload 大 80 MiB**，所以「窗口空」和「窗口有东西但被拒」必须靠新增的诊断行区分，不能靠这一行。
3. **5 段 DDR grow 全部 Success**：`mDdrRanges` 五段全部成功加入内存映射，说明 `GrowMemory` 这条路径没有失败。
4. **失败点是「窗口里找不到 payload」**：`ScanForPayload` 返回 `EFI_NOT_FOUND` ⇒ 打 `payload not found; no XNU handoff` ⇒ entry 返回该状态 ⇒ DxeCore 打 `start failed: Not Found` 并卸载镜像（#14 的地址复用即证）。
5. **之后 vendor 栈继续 dispatch**（`EnvDxeEnhanced`→`SmemDxe`→`ProjectInfoDxe`→`ULogDxe`），没有因为我们的驱动返回错误而停摆。
6. **`DALModEnv.c +115` 断言发生在 vendor 栈内部**：它的 `Loading driver at … DALModEnv.efi` 那一行**不在画面里**（不是被我们挤掉，是同屏上方没有对应行），所以「哪个模块抛的、它要找什么」在现有证据下**无法定位**；只能说它同样拿到了 `Not Found`，且紧邻一条 `ULogDxe`（DAL 走 ULog 上报）——把它当成本驱动失败的「果」是推测，不是证据。

## 4. 必须纠正的两处旧读法

1. **`crc=0525501F` 不是实测 CRC。** 它是 `HOUJI_PAYLOAD_CRC32` 常量（`PayloadIdentity.h`），由 `HoujiInitrdDxe.c:451` 直接打印。也就是说这一行**只能**证明「驱动在找 0x0525501f 这个卷」，**不能**证明内存里那份数据 CRC 就是这个值。此前把这一行当成「内存里就是我们的 payload」是误读。
2. **`0x000A4971000` 不是「少了位的地址」。** 11 位是 `%11p` 的位宽，不是丢字；换算成值是 `0xA4971000`（不是 44 位地址）。

## 5. 这张屏照能推出什么、不能推出什么

**能**：UEFI 起来了、控制台通、我们的驱动被 dispatch、窗口是 `0xA8000000` 起的 256 MiB、五段 grow 成功、扫描结果是 NOT_FOUND、镜像被卸载、vendor 栈随后继续、最后 vendor 侧断言。

**不能**：

- 不能判定窗口「空」还是「有东西被拒」——这需要新增的 `window non-zero blocks=… first=0x… first55AA=0x…` 或 `window empty` 行（见 §6）。
- 不能把 `DALModEnv.c +115` 归因到本驱动失败（因果未证）。
- 不能判定这张屏照属于哪一次上机（设备 RTC 时间戳不在画面里）；但**可以判定它出自哪一版固件**——见下条。

## 6. 由「行序」定死的固件版本

画面里的行序是：`scan` 行 → 5 条 `grow` → `payload not found` → 下一条 `Loading driver`（`EnvDxeEnhanced`），
而 `GIULIA WIFI` 那行出现在 `scan` **之前**，且 `payload not found` 之后**没有** `window non-zero blocks=…` 诊断行。

对照今天推上去的驱动（`uefi-houji` `5f7e991`）：那条路径的顺序是
`scan` 行 → `PinStagingWindow()` → 5 条 `grow` → 扫描 → 失败时先打 `window …`/`window empty` → **最后**才 `HoujiWifiInstall()`。

两处顺序（Wi-Fi 在前、无窗口诊断）都与新代码相反 ⇒ **这张屏照肯定来自 `SILICIUM_UEFI.fd` 时间戳 Jan 1 10:26 那一版（未含本轮补丁）**，与「Mac 没重编」这一事实一致。下一轮上机必须重新读一遍行序来确认新固件真的在跑。

## 7. 下一轮判读表（重编后 `fastboot boot`，只认这几行）

| 新出现的行 | 含义 | 接着做什么 |
|---|---|---|
| `[HOUJI INITRD] window empty: the ramdisk was never staged here` | ABL 根本没往 `0xA8000000` 放东西 | 查镜像头/落点：v0 的 `base 0x10000000 + ramdisk_offset 0x98000000 = 0xA8000000` 是否生效；必要时把扫描扩到我们已 grow 的五段里找 `HOUJIXNU` 标识 |
| `… non-zero blocks=N first=0x… first55AA=0x…`（`N>0` 且 `first55AA=0`） | 有数据但**没有** FAT 结束标记 `55AA` | 说明落点对、内容不对（压缩容器没解开 / 传的是错的东西） |
| `… first55AA=0x…`（有 55AA） | 找到疑似 FAT 首扇区 | 看 `head … sig=55AA bps=0x200 sectors=0x… label=… type=…`：`sectors×512` 是否 = `0xB000000`、`label` 是否 `HOUJIXNU  `、`type` 是否 `FAT32   ` |
| `GIULIA WIFI` 行出现在 `payload not found` **之后** | 新固件确实在跑（顺序已生效） | 以此确认本轮补丁已上机 |

## 8. 「v0 那次没输出」的更正：它进过镜像，报错后自动重启

**（这一节的现场信息来自用户口述，不是日志证据；但它推翻了本文原先的推断，必须单列。）**

- 更正：v0 那次上机（镜像 `eb03bbff…`）**不是没进 UEFI**。设备确实跑到镜像里、内部报错后**自动复位**，
  ABL 回落到正常启动才进的 Android。当时只盯了 `adb`/`fastboot`、没有拍屏，所以「没有输出」只是
  **没有被观测到**，不是真的没打印。
- 与既有观测相符：`ro.boot.bootreason=bootloader` 表示复位由 bootloader 侧发起（= 引导下载镜像失败后
  回落正常 boot），而不是「传输层拒绝、从未加载」。此前把这条解释成「去查 ABL 是否接受该镜像」属于
  过度推断，**作废**。
- 方法上的后果（下一轮必须改）：
  1. 从 `fastboot boot` 发出**前 1–2 s** 就开始连拍/屏录，录到设备回 Android 为止；否则任何
     「报错 → 自动重启」都会被误记成「没有输出」。
  2. 「48 s 内回 Android」不再作为「没进去」的证据，只作为「本轮以复位收尾」的证据。
  3. v0 与 v4 两次**都可能**跑到 Initrd 扫描之后才崩。v4 那张屏照给出的失败点（窗口里找不到 payload）
     不能直接套给 v0；v0 的失败点目前未知，需要新一轮屏录定位。
- 仍然成立的部分：v4 的「扫空」由「v4 头不携带 `ramdisk_addr`」解释；v0 的落点
  `base 0x10000000 + ramdisk_offset 0x98000000 = 0xA8000000` 与驱动扫描窗口一致。
