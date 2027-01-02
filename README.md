# UniXNU-houji

小米 14（`houji` / SM8650 / Adreno 750）的 **macOS 27.3** UniXNU 设备仓库。

> **状态：板级资产 + macOS 27.3 配置框架 + 8 个 xnu-12377 板级补丁已完成，但还不能直接构建出 boot.img。**
> SM8650 + macOS 27.3 是全新组合，上游没有现成的 macOS 27.3 驱动，正在逐项适配。

> **接手这个仓库先读 [`HANDOFF.md`](HANDOFF.md)**：基线、已完成项、卡点、续跑命令与逐轮留痕规范都在那里，
> 并有 CI（`.github/workflows/handoff-sync.yml`）强制它在同一提交里随配置/补丁/脚本一起更新。

## 两块来源（边界划死）

| 来源 | 抄什么 | 不抄什么 |
|---|---|---|
| [`UniXNU/UniXNU-sheng`](https://github.com/UniXNU/UniXNU-sheng) | macOS 27.3 语义：`macos-27.3-26C5035r`、`os:configs/macos.config`、`chip_id=6050`、`target=macos27`、16K 页、macOS 专用 kernel_args | SM8550 板级数字（timebase 24MHz、Adreno 740、DPU 9.0、内存布局）|
| [`Kizashi3/UniXNU-houji`](https://github.com/Kizashi3/UniXNU-houji) | houji 板级资产：`dts/houji.dts`、`soc/sm8650`、`userdata` 分区、UEFI、固件包、boot.img v0、驱动 `NativeUfs`/`HoujiDisplayHid`/`HoujiIris`/`HoujiUsb`/`HoujiBluetooth`、GPU `package-gpu` | iOS 18 语义（`aks-sls=3` 等 iOS 参数、`chip_id=0x8120`、xnu-11417）|

## SM8650 与 SM8550 的关键差异（已抓到）

| 项 | sheng (SM8550) | houji (SM8650) |
|---|---|---|
| timebase | 24 MHz | **19.2 MHz**（sm8650.dtsi）|
| GPU | Adreno 740 | **Adreno 750** |
| DPU | 9.0 | **10.0**（`HoujiDpu10Backend.cpp`）|
| CPU | X3/A710/A510 | **X4/A720/A520** |
| 触摸 | Novatek | houji SPI（`HoujiNativeTouch.cpp`）|

## 当前缺口（按优先级）

1. **GPU 需适配（非从零重写）**：内核侧 houji 和 sheng 都用 UniXNU 的 **Adreno740 内核框架**，houji 额外有 5 个 A750 适配补丁（`patches/drivers/Adreno740/*.patch`）+ `package-gpu/` 板级数字（GMU/DVFS/UBWC），需移植到 macOS 27.3 构建链；用户态 NativeMetal 需 macOS 27.3 版 A750 适配。详见 `docs/porting-plan.md`。
2. **SM8650 的 macOS 27.3 内核补丁 series**：`patches/xnu-12377` 需从 sheng(SM8550) 对照 Kizashi3 的 `xnu-11417` houji 补丁移植。
3. **`ShengPreflight` → `HoujiPreflight`**：SM8650 版预检组件不存在，需新建。
4. **`fetch-sheng-dts.py` → `fetch-houji-dts.py`** 及 `build-gop-legacy-display-27.py` 的 DPU 10.0 适配。
5. **实机内存已实测 16 GiB**（2027-01-02 TWRP root）：`dram_size`=0x400000000，DTS 内存段同步 16 GiB；`owned_memory_size`=6 GiB 托管窗口为独立项。

## 已就位（可确定的板级事实）

- `board.toml`：houji 板级 + macOS 27.3 语义，逐项标 `[TODO]`
- `dts/houji.dts` + `soc/dts/sm8650.dtsi`：houji 板级设备树（Kizashi3 上机验证）
- `soc/soc.toml`：SM8650 SoC 定义
- `feeds.toml`：`local = "soc/sm8650"`
- `configs/houji_macos_defconfig`：16K + source storage + houji 组件库
- `drivers/`、`package-gpu/`、`scripts/`、`userland/`、`tools/`、`uefi/`、`vendor/`：houji 板级资产（iOS 18 版，待 macOS 适配）

## 参考

- sheng 基线：`https://github.com/UniXNU/UniXNU-sheng`
- houji 板级：`https://github.com/Kizashi3/UniXNU-houji`
- 官方移植步骤：`https://unixnu.com/zh/porting/steps`
