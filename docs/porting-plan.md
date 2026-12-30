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

**核心启动（必须移植，决定能否 boot）**
- `houji-arm64e-sm8650-boot.patch` — SM8650 boot 初始化
- `houji-39bit-va-t0sz25.patch` — SM8650 VA 位宽 / TCR.T0SZ
- `houji-shared-region-slide-clamp.patch`
- `houji-source-storage-hook.patch`
- `houji-persistent-early-log.patch`
- `houji-con-ring.patch`
- `houji-msgbuf-16m.patch`
- `houji-video-console.patch`
- `houji-p3x-power-sched-storage.patch`
- `zzyf-houji-amp-edge.patch` — SM8650 AMP 异构拓扑（对照 sheng 的 `zzyf-sheng-amp`）
- `zzyj-houji-pmap-batch-wimg-civac.patch`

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
2. `[TODO]` clone UniXNU 主仓库，拿 xnu 11417 / 12377 源码 + sm8650 / sm8550 soc 源
3. `[TODO]` 移植 A 组核心启动补丁（先能 boot，再谈外设）
4. `[TODO]` 移植 B 组驱动补丁 + C 组 SM8650 化
5. `[TODO]` 组件 D 组 macOS 适配 + 新建 HoujiPreflight
6. `[TODO]` 构建（需 macOS 27.3 IPSW + UEFI + 高通固件）
7. `[TODO]` 真机 `fastboot boot` 迭代验证

## 已知待核验的板级事实

- houji 实机内存 8/12/16 GiB（当前沿用 Kizashi3 的 8 GiB）
- macOS 27.3 卷 UUID（需 seed 生成时确定，当前注释掉）
- `data_gib` / `size_mib` 按 houji userdata 实际空间（~119 GiB）重算
