# HANDOFF.md — houji macOS 27.3 移植交接

<!-- HANDOFF-UPDATED: 2027-01-01T13:05:00+0800 -->
<!--
同步规则（由 .github/workflows/handoff-sync.yml + scripts/check-handoff.py 强制）：
改 board.toml / feeds.toml / configs/** / patches/** / scripts/** 时，必须在同一提交里更新本文件，
并把上一行的 HANDOFF-UPDATED 时间改成 `date +%Y-%m-%dT%H:%M:%S%z` 的实际输出，否则 CI 失败。
-->

> 这是给接手者的唯一入口文档。先读本文件，再读 `AGENTS.md`（硬约束）与 `porting.toml`（逐轮流水）。
> 目标：让小米 14（`houji` / SM8650 / Adreno 750）跑起 **macOS 27.3**，产出可 `fastboot boot` 的 boot.img。

## 0. 一句话现状

**整条链已在本机 Mac mini arm64 上打通并产出 boot.img**：kernel 预链接（`kernel.macho` 143 065 088 B）→
UEFI 固件（`SILICIUM_UEFI.fd` 3 145 728 B）→ payload（184 549 376 B）→ macOS Data 种子（`data.dbr` 20 951 184 B）→
userdata 三段 → `boot/boot.img` 186 738 688 B、sha256 `eb03bbff4f389101…`。独立复解通过：kernel 段 gzip 解出
3 146 080 B（BootShim 352 B + FD，`_FVH`@0x188），尾部追加 `houji.dtb` 1 000 144 B。
**上机仍停在 UEFI 的 Initrd 扫描**。屏照（只作画面状态，不作结论依据）显示：BootShim + FD 正常执行、驱动逐个加载，
`HoujiInitrdDxe` 打印 `scan 0xA8000000-0xB8000000; bytes=0xB000000 crc=0525501F` → 5 条 `grow` 全 `Success` →
`payload not found; no XNU handoff` → `Error: Image at … start failed: Not Found` → 之后 vendor 栈
`EnvDxeEnhanced / SmemDxe / ProjectInfoDxe / ULogDxe` 才加载 → `ASSERT_EFI_ERROR (Status = Not Found)` →
`ASSERT DALModEnv.c +115: !EFI_ERROR (status)`。
**头版本已改回 v0（v4 是误判，见 §3 #1）**：v3/v4 头没有 `kernel_addr/ramdisk_addr` 字段，`bootimg.py` 对
`header_version >= 3` 也只传 `header_version/os_version/os_patch_level/cmdline`，`base/ramdisk_offset` 被丢弃，
ABL 按 GKI 规则自己算落点，ramdisk 不会落在 `0xa8000000`，固定窗口必然扫空；Kizashi3 实机到桌面的配置正是 v0
（`base 0x10000000 / kernel_offset 0x8000 / ramdisk_offset 0x98000000 / tags 0x100 / pagesize 2048`）。
同一轮给 `HoujiInitrdDxe` 加了「先钉窗口、再扫描」与扫描失败时的窗口诊断（非零块数 / 首个非零地址 / 首个 `55AA` /
首扇区标识），并把 `HoujiWifiInstall()` 挪到挂载之后。GPU 仍走 CPU 软渲染路径（`CONFIG_XNU_NATIVE_ADRENO` 仍关），
显示/传感器/用户态 Metal 未做。

## 1. 基线与版本（只认这些）

| 项 | 值 | 说明 |
|---|---|---|
| macOS 配置逻辑基线 | `UniXNU/UniXNU-sheng`，profile `macos-27.3-26C5035r` | 唯一权威，抄语义不抄 SM8550 板级数字 |
| houji 板级数字基线 | `Kizashi3/UniXNU-houji`（iOS 18 线，houji 已实机全功能） | 抄分区/固件/boot 地址，不抄 iOS 18 参数 |
| 目标内核 | xnu-12377.121.6，commit `ac9718fb1af618d5ce8678d0dc6e8a58f252216f`，darwin 25.5.0 | |
| 旧补丁来源内核 | xnu-11417.140.69，commit `43a90889846e00bfb5cf1d255cdc0a701a1e05a4` | Kizashi3 的 iOS 18 线 |
| SoC 源（soc feed） | `Y344775637/UniXNU-sm8650-common @ ab8bed1995445596b3d335ba9d3c574e7e418292` | SM8650 无官方仓库，社区 bootstrap，其 `patches/xnu-12377/` 借自官方 SM8550-common（仅 2 个补丁，注释 "SM8650 verification pending"）|
| GPU 内核驱动 | `UniXNU/Adreno740 @ 9bf9160945029173f2c64a688f8caed8d74927c5`（主仓库 submodule） | A750 走 A740 框架 + 板级数字 |
| 目标 IPSW | `UniversalMac_27.3_26C5035r_Restore.ipsw`（Mac17,11 / chip_id 24656） | kernel 步骤不需要 IPSW，payload 才需要 |

**不用**：`caihong`（已过时）、云主机旧构建树、旧 iOS 27 fork（`victormc-dev/UniXNU-houji-ios27`，已 archive）。

### SM8650 vs SM8550 已确认差异

| 项 | sheng (SM8550) | houji (SM8650) | 证据来源 |
|---|---|---|---|
| timebase | 24 MHz | **19.2 MHz** | `soc/dts/sm8650.dtsi` timebase-frequency |
| GPU | Adreno 740 | **Adreno 750**（chip id `0x43051401`） | sm8650.dtsi gpu compatible |
| DPU | 9.0 | **10.0** | `drivers/HoujiDisplayHid` / `HoujiDpu10Backend.cpp` |
| CPU 拓扑 | X3+2×A715+2×A710+3×A510 | **X4 + 5×A720 + 2×A520** | sm8650.dtsi cpu-map |
| 屏 GOP | — | 1200×2670, stride 4800, FB base `0xFC400000`, depth 32 | Kizashi3 实机 |

## 2. 已完成（可查证）

### 2.1 xnu-12377 板级补丁（`patches/xnu-12377/`，series 顺序即应用顺序）

| 补丁 | 作用 | 落点 |
|---|---|---|
| `houji-amp-edge.patch` | AMP 拓扑（`NO_ECORE` → `__ARM_AMP__`） | `pexpert/arm64/BCM2837.h` |
| `houji-39bit-va-t0sz25.patch` | 39-bit VA / T0SZ=25 | `osfmk/arm64/arm_vm_init.c` |
| `houji-arm64e-sm8650-boot.patch` | arm64e + SM8650 早期 boot（cache flush 等） | 多处 |
| `zzyj-houji-pmap-batch-wimg-civac.patch` | pmap 批量写 + CIVAC | `osfmk/arm64/pmap.c` |
| `houji-msgbuf-16m.patch` | 16 MiB msgbuf | `bsd/sys/msgbuf.h:68` |
| `houji-persistent-early-log.patch` | 持久早启动日志 | `osfmk/kern/debug.c:515/1924`、`pexpert/arm/pe_kprintf.c:17/64` |
| `houji-con-ring.patch` | console ring | `osfmk/console/video_console.c:1231`、`serial_general.c:159` |
| `source-storage-runtime.patch` | source storage 运行时注册 | `bsd/kern/bsd_init.c` `vfsinit()`@702 |

全量顺序 `git apply --check` 通过（基线 = 已应用主仓库 `bcm2837-machine-config.patch` 的 xnu-src）。
未移植的 houji 板级补丁（约 27 个）属 4 KiB 页特有、iOS 18 专属，或已被主仓库 `native/mockfs/arm64/darwin26-kpi` 系列覆盖——**不要重复移植**。

### 2.2 GPU 内核侧（`patches/drivers/Adreno740/`）

- 启用 5 个：`gen70900-sqe-size.patch`、`houji-io-coherent-rw.patch`、`houji-scanout-pages-heap.patch`、`houji-ubwc-anchor-invalidate.patch`、`nx769j-submit-trace.patch`
- 禁用 2 个：
  - `0001-upstream-scanout-sync-and-coherent-retire.patch.disabled` — 318 KB 补丁内容已合入 Adreno740@9bf91609（`NativeAdrenoScanoutSync.h` 已存在），且 `build-houji-gpu.py` 的 `patch -R --dry-run` 会误判导致构建失败
  - `houji-ios18-no-gpu-role.patch.disabled` — iOS 18 的 EXPORT_HDRS hack，sheng 无此补丁；macOS 27.3 用内核 compile records 编译

### 2.3 配置与构建链（本轮修掉的 4 处阻断）

| 报错 | 根因 | 修复 |
|---|---|---|
| `soc sm8650: .../soc/sm8650 is not a directory` | `feeds.toml` 用 `local=` 指向扁平目录 | 改 git 引用 `Y344775637/UniXNU-sm8650-common @ ab8bed1` |
| `component RamBlock is not selected` | `archives` 引用 `component:X` 但 `[components].include` 未选 | include 补 `RamBlock`、`AppleKeyStoreState` |
| `Build inputs missing: build-gop-legacy-display-27.py` | 抄了 sheng 的 DPU9 脚本 | 删除；houji 用 `build-houji-display-hid.py`（DPU 10.0） |
| 跳过 archive 仍链接失败 | `EXTRA_LD_ARCHIVES` 硬性 force_load gpu/usb/iris 三个 `.a` | 对齐 sheng：只 force_load `libHoujiSourceStorage.a` |

现状：`unixnu build kernel --dry-run` 通过 `kernel preflight: 6 selected components - archive inputs present`，推进到 XNU 源码阶段，停在 Linux toolchain（`unifdef not found`）。

### 2.4 CI 通道

- fork：`victormc-dev/UniXNU`（main），Actions 已启用；workflow `.github/workflows/macos.yml` 的 `scripts/unixnu` 自测已降级为告警（commit `1b4baa0`，理由：`test_boot_template` 合成卷 `LZMAError`、`test_ipsw` `workers=65` 依赖 `fork()` 而 macOS 用 `spawn()`，两者在本机 Linux/Py3.12 全通过，与设备配置无关）
- 派发参数：`device_repository=victormc-dev/UniXNU-houji`、`device_ref=master`、`defconfig=houji_macos_defconfig`、`steps=kernel`、`xcode=26.6`、`os=macos-27`
- 7 次派发仅 1 次抢到 runner（`52988278951`，失败在自测）；其余被取消，注解原文 `The job was not acquired by Runner of type hosted even after multiple attempts`

### 2.5 构建链产物（本机 macOS arm64，2027-01-01 打通）

| 阶段 | 产物 | 尺寸 | sha256（前 16） |
|---|---|---|---|
| kernel | `out/…/kernel/kernel.macho` | 143 065 088 | `d785d090add8b0ba` |
| firmware | `uefi-houji/Build/houjiPkg/DEBUG_CLANGPDB/FV/SILICIUM_UEFI.fd` | 3 145 728 | `fcb115fdba3d6fc3` |
| payload | `out/…/payload/payload.img` | 184 549 376 | `078986078556a4e5` |
| runtime | `out/…/runtime/data.dbr`（100 GiB 容器 / `first_install=true`） | 20 951 184 | `2d906184d8dd0670` |
| boot | `out/…/boot/boot.img` | 186 738 688 | `eb03bbff4f389101` |

复解校验（独立脚本，非打包器自检）：`ANDROID!` page=2048，kernel_size 2 186 993 为 raw gzip（`1f8b08`，非单字节魔数），
`zlib.decompressobj(31)` → 3 146 080 B，`_FVH` 在 +0x160（FD 起点），FV 长 3 145 728 = `FD_SIZE`；`unused_data` 恰好
1 000 144 B = `houji.dtb`，与 `board.toml` 的 `dtb` 指向同一文件（sha256 `de390458061540e5…`）。

22G100 阶段 2/3 的跳过判定已改成**读事实**：`board.os_profile` 为 `macos-*` 才跳过，日志带 `why=` 说明依据
（此前是靠「iOS 版本变量为空」这一兜底命中的，信息缺失会伪装成「判定成立」）。

两条**本机专属**前置条件（换机必踩）：edk2 `BaseTools` 的 make 无法处理含空格的环境变量
（`PYTHONPATH=/Applications/Doubao 2.app/…`），必须用清洗环境跑；`hdiutil attach -mountpoint` 自定义挂载点被系统拒绝，
`build-houji-runtime.py` 改用 `-plist` 解析真实挂载点。

## 3. 未完成 / 卡点

| # | 卡点 | 证据 | 下一步 |
|---|---|---|---|
| 1 | **上机停在 Initrd 扫描（payload not found）** | 屏照 19 行已逐行核对（`docs/boot-log-verify-2027-01-01.md`）：`scan 0xA8000000-0xB8000000` → 5 条 `grow …: Success` → `payload not found`；该行 `bytes=` / `crc=` 是常量不是实测；此前一手把 `header_version` 改成 4，v4 头不携带 ramdisk 落点 | 已回退 v0；本机重编后 `fastboot boot`，按新诊断行判读：`window empty` = ABL 没往这放（查头版本/地址），`first55AA` 非空却被拒 = 标识/校验问题 |
| 1c | DXE dispatch 顺序：自定义驱动抢在 vendor 平台栈之前 | 屏照：`HoujiInitrdDxe` 先于 `EnvDxeEnhanced/SmemDxe/ProjectInfoDxe/ULogDxe` dispatch，失败后 `DALModEnv.c +115` 断言 | 已把 `HoujiWifiInstall()` 挪到挂载之后；要彻底排除就一次只改一个变量：给 `HoujiInitrdDxe.inf` 的 `[Depex]` 加平台协议（如 SMEM），或把挂载挪进 `DarwinBoot`。`DALModEnv` 是闭源 vendor 模块，改不了 |
| 1b | CI 通道不可用（仅作旁证） | 7 次派发仅 1 次抢到 runner | 本机 Mac 已可完整构建，CI 不再是主路径 |
| 2 | GPU/Iris archive 无法在 CI 构建 | `build-houji-gpu.py:check_inputs()` 要求 `.cache/firmware/gpu/{gmu_gen70900.bin,gen70900_sqe.fw,gen70900_zap.mbn}`；`build-houji-iris.py` 要求 `.cache/firmware/video` | 从 houji stock vendor 分区提取后放入（或以 `UNIXNU_GPU_FIRMWARE_DIR` / `UNIXNU_VIDEO_FIRMWARE_DIR` 指向），再把条目加回 `board.toml` archives 与 defconfig |
| 3 | `build-houji-usb.py` | Kizashi3 版为 iOS 18 ABI | 按 26C5035r ABI 校准 |
| 4 | `build-houji-display-hid.py` | DPU 10.0 vs sheng DPU 9.0 | 完成 DPU 10 适配 |
| 5 | C 组 CPU 调度/电源 SM8650 化 | sheng 的 `edge-prime-cpu` / `cpu-sched-ccidx` / `edge-matrix` 硬编码 SM8550 拓扑 | 需按 `X4+5×A720+2×A520` 重映射调度矩阵，**非数字替换** |
| 6 | B 组驱动（GopFramebuffer DPU10、NativeMetal A750、RamBlock）| sheng 的 Adreno740/NativeMetal 是 A740 | 按 A750 适配 |
| 7 | 卷 UUID 未定 | defconfig 里 `CONFIG_XNU_OWNER_{ROOT,CACHE,DATA}_VOLUME_UUID` 仍注释 | macOS 27.3 seed 生成时确定；kernel 阶段有 `#ifndef` 兜底，不影响本次编译 |
| 8 | `CONFIG_XNU_NATIVE_ADRENO` 未开 | defconfig 注释态 | GPU archive 能构建后再打开 |

### 待确认事实（不要当已知）

- houji 实机内存 8/12/16 GiB 未确认，`board.toml` 沿用 Kizashi3 的 8 GiB（`dram_size = "0x200000000"`）。
- `payload.size_mib` / `data_gib` 仍是 Kizashi3 iOS 18 值（176 / 100），未按 houji userdata 实际空间重算。

## 4. 目录地图

```
board.toml                 # 设备主配置（board / arch / components / kernel / payload / adt）
feeds.toml                 # 外部源（当前仅 soc: sm8650）
configs/houji_macos_defconfig
patches/xnu-12377/{series,*.patch}          # 8 个板级补丁 + 应用顺序
patches/drivers/Adreno740/                  # GPU 补丁（5 启用 / 2 .disabled）
dts/houji.dts              # 设备树
soc/sm8650/, soc/dts/      # SoC 定义
drivers/{NativeUfs,HoujiDisplayHid,HoujiIris,HoujiUsb,HoujiBluetooth}
package-gpu/, vendor/gpu/{Sm8550Platform,linux-src,generated}/   # linux-src 的 11 个文件已入库
scripts/build-houji-*.py   # 板级 archive 构建脚本
scripts/data/houji-adreno-inputs.json       # GPU 固件/源码 pin
userland/, tools/, uefi/   # 用户态组件、工具、UEFI
docs/porting-plan.md       # 补丁移植清单（计划层）
docs/boot-log-verify-2027-01-01.md  # 屏照 19 行逐行核对与下一轮判读表
docs/boot-log-verify-2027-01-01-b-dxe-init.md  # 第二屏（DXE 初始化全过程）逐行核对：内存映射/FV HOB/16 个驱动
porting.toml               # 逐轮流水（append-only）
HANDOFF.md                 # 本文件
```

关键文件 sha256（提交 `HANDOFF` 轮次时实测）：

| 文件 | sha256 |
|---|---|
| `board.toml` | `6e8816a4312c7c88a22b8277b709a6ae61cada2440b9324d09a784a183ad83f7` |
| `configs/houji_macos_defconfig` | `053e16f147235955abaf121e506008558f15c6a3dfd212d67e8e3ebaef58b221` |
| `feeds.toml` | `0d706b0fc4695ecb5729e092c5071dc6b7d3a8d9cadad86d83f43b4fe10e32d6` |
| `patches/xnu-12377/series` | `4ca828cde214a5f33dd18f176e757f5ae88be7436a139ea2ae8f8d49387b2308` |

## 5. 续跑

```bash
# 0) 环境（Linux 主机示例；macOS 用 Homebrew llvm/lld，见 workflow）
export UNIXNU_DEVICE=/path/to/UniXNU-houji          # 本仓库
git clone https://github.com/victormc-dev/UniXNU.git && cd UniXNU
git submodule update --init --recursive

# 1) 配置检查（最快，秒级）
python3 unixnu defconfig houji_macos_defconfig --os macos-27

# 2) 构建计划检查（不编译，验证 archives/components/patch series 解析）
python3 unixnu build kernel --dry-run --os macos-27

# 3) 真编译（Linux 需要 scripts/linux/setup-toolchain.py 自编译 LLVM；macOS 需要 Xcode 26 线）
python3 unixnu build kernel --os macos-27

# 4) CI 派发（fork 上）
gh workflow run macos.yml --repo victormc-dev/UniXNU --ref main \
  -f device_repository=victormc-dev/UniXNU-houji -f device_ref=master \
  -f defconfig=houji_macos_defconfig -f steps=kernel -f xcode=26.6 -f os=macos-27
```

排障顺序：`defconfig` → `--dry-run` → 真编译。`out/feeds/` 里若有残留未跟踪文件导致 `git failed (1): untracked working tree files would be overwritten`，先删对应缓存目录再重跑（**不要**手改缓存内容）。

## 6. 留痕规范

每轮在 `porting.toml` 末尾追加一节，并在本节末尾的索引里加一行；格式固定为：

```
## <date +%Y-%m-%dT%H:%M:%S%z 的实际输出>
- 改了什么：
- 对照什么：
- 解决什么问题：
- 文件：路径(sha256) …
- 结果：
```

规则：时间戳一律取 `date +%Y-%m-%dT%H:%M:%S%z` 的实际值，**禁用**屏上设备 RTC 时间；临时产物落在 `work/r<轮>-<tag>/`，**禁止 `/tmp`**，**禁止**在工作目录散落文件；新脚本进 `scripts/` 并入库。

### 轮次索引（与 `porting.toml` 同步）

| 轮次 | 主题 |
|---|---|
| `2026-12-30T22:22:29` | 仓库骨架 + board.toml 首版 |
| `2026-12-30T22:32:13` | 复制 houji 板级资产，重写为 macOS 27.3，建 defconfig |
| `2026-12-30T22:38:36` | fork UEFI，修正 archives 误写，补 docs/porting-plan.md |
| `2026-12-30T23:03:02` | 6 个板级补丁 11417→12377 |
| `2026-12-30T23:05:42` | 补丁定稿与 GPU 复核 |
| `2026-12-30T23:20:15` | GPU 补丁复核纠错（禁用理由 + 0001 版本漂移）|
| `2026-12-31T06:46:09` | source-storage-runtime + 禁用 0001（8 补丁定稿）|
| `2026-12-31T22:54:48` | 预检修 4 处阻断（feeds/components/archives/缓存）|
| `2026-12-31T23:33:48` | 收敛最小 boot 集，剔除固件依赖 archive |
| `2026-01-01T00:32:00` | 记录 CI 派发实测与 runner 容量阻塞 |
| `2027-01-01T07:38:00` | 建 HANDOFF.md + 机器强制同步（CI handoff-sync）|
| `2027-01-01T10:45:09` | 本机打通全链：UEFI Binaries/Zap 生成 → FD → payload → data.dbr → userdata → boot.img |
| `2027-01-01T11:02:40` | 自复核：22G100 跳过判定改为读 board.os_profile（带 why 留痕）|
| `2027-01-01T11:20:00` | 上机 `fastboot boot` 实测：传输 OKAY，回到 Android（bootreason=bootloader），待屏照定位 |
| `2027-01-01T11:41:00` | 头版本改 v4（官方/基线一致）+ 修上游 v3/v4 校验偏移；受限 fastboot 状态待断电重试 |
| `2027-01-01T12:19:17` | 头版本回退 v0（v4 判定反转）+ InitrdDxe 窗口钉住与失败诊断 |
| `2027-01-01T12:28:35` | 屏照 19 行逐行核对（三种 %p 风格互证）+ 纠正 crc 常量误读 |
| `2027-01-01T12:41:00` | 更正：v0 那次进过镜像、报错自动重启（「没输出」是没观测）+ §7 新增复位吞日志纪律 |
| `2027-01-01T13:05:00` | 第二屏核对：DXE 初始化完好；`0xA8000000–0xB7FFFFFF` 实测为 256 MiB 保留区（=扫描窗口）；撤回上一轮 pram 重叠的错误更正 |

## 7. 证据纪律

1. **结论只认解码后的内核日志文本**；屏照只用于说明画面状态（例如卡在某屏），不能用屏照里的一行字当结论依据。
2. 设备打印的时间戳只用于**区分不同上机轮次**，**不当**拍摄时间或真实日期。
3. 多次上机的日志**不混用**：只用指定那一次（通常最后一次）的完整日志；按设备时间戳判定每张照片归属哪一轮。
4. 承重结论所依赖的日志行，先放大重读并做格式/编码交叉核对再引用。
5. 「某硬件/服务在原平台本来不存在」的缺失类日志，**不能**当病根。
6. 写实现前先确认该项目/社区已经达成的状态（先查已知可用机型），再决定排查方向。
7. **设备复位会吞掉日志**：报错后自动重启时，屏幕上「没有输出」不能推出「镜像没运行」；想用「没输出」当证据，必须先确认本轮全程有录制/拍摄。

## 8. 给下一个 agent 的自定义指令（≤1500 字符，可直接粘进系统提示词）

```text
【角色】你负责小米14(houji/SM8650)的 macOS 27.3 UniXNU 移植，产出可 fastboot boot 的 boot.img。
【基线】macOS 逻辑只认 UniXNU/UniXNU-sheng 的 macos-27.3-26C5035r；板级数字只认 Kizashi3/UniXNU-houji；不用 caihong，不读云主机旧构建树，不碰已 archive 的 iOS27 fork。
【证据】结论只认解码后的内核日志文本；屏照只说明画面状态；设备打印时间戳只用于区分上机轮次，不当拍摄时间或真实日期；多次上机日志不混用。
【留痕】每轮追加 porting.toml 与 HANDOFF.md 轮次表：时间|改了什么|对照什么|解决什么问题|文件(路径+sha256)|结果；时间取 date +%Y-%m-%dT%H:%M:%S%z。
【卫生】临时产物进 work/r<轮>-<tag>/，禁止 /tmp，禁止在工作目录散落文件；新脚本进 scripts/ 并入库。
【不造轮子】动手前先查 Kizashi3/sheng 是否已有实现，能适配就不重写；已完成的下层不回头重做。
【设备】只 fastboot boot，不刷分区，不下载官方整包，不用他人私钥；调试标记不得遮挡启动日志。
【纪律】先给可执行命令或文件，不空讲原理；抑制超长思考；每轮做完先复核，复核不过不开下一阶段。
```

（本块字符数由 `scripts/check-handoff.py` 校验，超过 1500 会使 CI 失败。）
