# 并行线 S：复刻 sheng 的根卷实现

状态：**分支 `sheng-root-line`（离线完成基线对照，未上机、未重编）**。分支自 `master`（`997e24e`）切出。

## 0. 为什么单开一条线

主线卡在 `container_rootmount:2689` → `cannot mount root, errno = 19`。同一目标构建（macOS 27.3 `26C5035r`）在 sheng（`UniXNU/UniXNU-sheng` + `UniXNU/ShengUfs`）上能过根挂载，所以按用户指示把 sheng 的根卷层单独拉一条线复刻，与主线（devno 拓扑 + 上游答复）互不干扰：本线只碰根卷/授权/镜像布局，**不动** storage 读路径、DMA 零页写法、探针与 `houji-boot-guard`。

## 1. 基线对照表（sheng vs 我们 houji，逐项带证据）

参照件已落到 `docs/reference/sheng/`（`RootLayout.h`、`RootPublication.h`、`RootLayout.diff`）。sheng 侧取自 `UniXNU/ShengUfs@main`、`UniXNU/UniXNU-sheng@main` 的 `board.toml`。

| # | 项 | sheng | 我们（houji） | 差异性质 |
|---|---|---|---|---|
| 1 | `RootPublication.h`（窗口发布：SystemOS → App → OS 顺序、`publish_done`、窗口校验） | `3c289b44…` | `3c289b44…`（`drivers/NativeUfs/RootPublication.h`） | **逐字节相同**，不是差异点 |
| 2 | 根分区选择 | 固定两名：`unixnu` 优先，其次 `userdata`；重复命中即失败（`RootLayout.h` diff `@@ -112`） | `houji-root-partition` bootarg + `fallbackNames[] {ios18, SHNGROOT, unixnu, userdata}` 四级优先级 + GPT 扫描打印 | 选择逻辑不同，但本机走 `houji-root-partition`/`ios18` 已能选中同一个分区 |
| 3 | 根 manifest 版本 | **v1 + v2**；v2 增加 `objects[4]`（flags `4096/3`，内核自己读的数据：policy tables、firmware），v2 解析器拒绝 v1 之外的 flags | **只有 v1**（`RootLayout.h:208` `if (version == 1 && n && n <= 4)`） | 结构性缺失：我们的根镜像无法携带非块设备对象 |
| 4 | `payload.root_policies` | `"{tree}/build/sheng-source-storage/root-policies.bin"`，macOS 27.3 override **未**移除 | **没有该键**，`scripts/build-houji-source-storage.py` 也不产出 root-policies | sheng 特有层：内核经 DT `RootPolicies` 映射拿到 policy bundle（框架 `devicetree.py:420`） |
| 5 | `VerifiedRoot` 组件 | macOS 27.3 `components.include` 含 `VerifiedRoot` | `[components] include` = `ArmDTPlatform/ArmCpu/XnuPrelink/DarwinBoot/RamBlock/AppleKeyStoreState` | 没有 VerifiedRoot 驱动，`native_verified_block_*` 恒无人调用 |
| 6 | `payload.runtime.boot_shims` | `true`（把 owner `apfs_boot_util` 打进 addon 的 `bootshim/`，配合 `apfs-boot-shim=1`，由 `native_owner_macos_boot_shims` 在 `native_owner_macos_data_prepare` 末尾挂上） | 只有 bootarg `apfs-boot-shim=1`，**没有 boot_shims addon** | 我们有开关没有货：shim 二进制没打进 addon |
| 7 | Data 卷初始化 | `payload.install` + `data_seed_tool = scripts/make-macos-data-seed.py` + `data_gib = 210` | 只有 `data_gib = 100`，无 install / data seed 流程 | 缺"初始化 Data 并启动"这条入口 |
| 8 | 驱动源码 | `ShengUfs/NativeUfs.cpp` 175 971 B（SM8550 板级：SMMU/GCC/ICE/DMA） | `drivers/NativeUfs/NativeUfs.cpp` 191 902 B（SM8650 板级） | 体量差异主要在板级，发布逻辑由 #1 的共用头文件决定，故非差异点 |

## 2. 结论：sheng 的根卷实现里，**没有一条落在 2689 的查找路径上**

`container_rootmount` 的失败点在「命中节点 → `AppleAPFSContainerScheme` → `AppleAPFSMedia`」这段向下的**注册表拓扑查找**（地址见 `HANDOFF.md` §9.2）。而 sheng 的三条特有层全部在它之后：

- `root_policies` / `VerifiedRoot` → 授权层（`native_verified_block_*`），round18 已实测 `houji-rootauth-skip=1` 对它 no-op；
- `boot_shims`（`apfs_boot_util`）→ launchd `mount-phase-1/2`，即**根已经挂上之后**的启动任务；
- manifest v2 `objects` → 镜像布局层，只为携带非块设备数据。

所以：**复刻这些不会直接解掉 2689**。它的价值是补齐"根挂上之后能不能起来"的下游（否则就算 2689 修好，`mount-phase-1` 也会因为没有 `apfs_boot_util` 而 abort——框架文档 `docs/zh/devices/tb321fu-wzfh001.md` 有实机记录："Every boot of a root stage without `apfs-boot-shim=1` ends there"）。因此本线定位为**并行准备金**，不替代主线变量③/上游答复。

## 3. 本线的变量顺序（一次只改一个）

- **S1（纯解析层，向后兼容）**：`RootLayout.h` 移植 sheng 的 manifest v2 + `objects[4]` 解析，同时支持 `unixnu` 优先的根分区选择；`RootLayout.diff` 已落盘可直接照着改。注：只改解析器对现有 v1 镜像**零行为变化**，必须配 installer 侧写 v2 manifest 才生效。
- **S2（授权层）**：`payload.root_policies` + `[root]` 三卷摘要 + `devicetree.py` 的 `RootPolicies` 映射 + `VerifiedRoot` 组件。**硬前置**：`scripts/policies/<os_profile>` 的签名策略 fixtures（`manifest.header.bin` 544 B + `trusted-key.bin` anchor + `verification.json`）。我们既没有 fixtures 也不能自造 Apple 签名 —— 这是本线的**已知硬阻塞**，需要先确认能否用 `verified-root-host/verified-root.dylib` 本地重签（框架 `root_policies.py` 支持 `build/verified-root-<name>` 本地集合优先）。
- **S3（用户态）**：`payload.runtime.boot_shims = true`，把 `bootshim/apfs_boot_util` 编进 addon；这是三项里唯一不依赖签名的，可以先做、且即使主线 2689 未解也能离线核验产物（addon 里应有 `bootshim/apfs_boot_util` mode 755 + 一条 SHA-256 CodeDirectory）。

## 4. 待办 / 不要做的事

- 不要在未拿到 sheng 实机 mountroot 段日志前，把 `ShengUfs/NativeUfs.cpp` 整块搬过来：板级（SMMU/GCC/ICE）差异会打断现在唯一能工作的读路径。
- 不要为了"看起来像 sheng"去改窗口发布顺序或窗口边界——`RootPublication.h` 证明这层两边一致，改它等于在没有证据的情况下动已验证通过的代码。
- 上游 `Kizashi3/UniXNU-houji#4` 的答复优先：如果对方确认 `container_rootmount` 的 devvp 应为**容器媒体**而非卷媒体，那主线变量③（只读 IORegistry 转储）比本线更快出结论。
