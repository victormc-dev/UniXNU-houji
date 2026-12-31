# AGENTS.md — houji macOS 27.3 设备仓库

给在本仓库工作的 AI 协作者的硬约束。先读 `HANDOFF.md`（现状、基线、卡点、续跑命令），再读这个。

> 改动 `board.toml` / `feeds.toml` / `configs/` / `patches/` / `scripts/` 时，必须在**同一提交**里更新
> `HANDOFF.md` 并刷新它的 `HANDOFF-UPDATED` 时间戳，否则 `.github/workflows/handoff-sync.yml` 会失败。

## 任务

让小米 14（`houji` / SM8650 / Adreno 750）跑起 **macOS 27.3**，产出可 `fastboot boot` 的 boot.img。

## 基线（只有一个）

- **macOS 27.3 配置逻辑 → `UniXNU/UniXNU-sheng`**。它是唯一 macOS 27.3 官方基线，`board.toml` 里 `macos-27.3-26C5035r` 的 override 是唯一权威。
- **houji 板级数字 → `Kizashi3/UniXNU-houji`**（iOS 18 线，houji 已实机全功能）。
- **不参考 caihong**（已过时）。

## 抄的边界（防错）

1. 抄 sheng 的 **macOS 逻辑**，不抄它的 **SM8550 板级数字**（内存、UFS、GMU 地址全是 sheng 的）。
2. 抄 Kizashi3 的 **houji 板级数字**（分区、固件、boot 地址），不抄它的 **iOS 18 参数**（`aks-sls=3`、`houji-*` 系列未在 macOS 27.3 验证）。
3. `chip_id=6050` 是 macOS 模拟的 Apple 芯片（T6050=Mac17,11），与设备 SoC 无关，别用 Kizashi3 的 `0x8120`。
4. macOS 的 `kernel_args` 里**没有** `-v`、`serial=3`、`aks-sls=3`（sheng 注释明说）。

## 证据纪律

- 结论只认解码日志（`msgbuf.txt`），不认屏照。
- 每处改动的"抄了什么、为什么"写进 `porting.toml`。
- 不照抄未经核验的板级数字；不确定就标 `[TODO]`，不要猜一个值当事实。

## 禁止重复造轮子

写任何新脚本/组件前，先确认 Kizashi3 或 sheng 里已有对应实现，能适配就别重写。

## 落盘规范

- 临时产物进 `work/r<轮>-<tag>/`，不进 `/tmp`。
- 脚本进 `scripts/` 并进 git。
- 每轮在 `porting.toml` 追加记录：时间｜改了什么｜对照什么｜文件（路径+sha256）｜结果。
