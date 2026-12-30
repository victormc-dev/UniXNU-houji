# Adreno740 (A750) 适配补丁

这些补丁应用在 UniXNU 主仓库 `drivers/Adreno740/` 内核框架之上，由
`scripts/build-houji-gpu.py` 复制框架后逐个 `patch -p1` 应用。
build-houji-gpu.py 用 `glob('*.patch')` 收集补丁，因此**被禁用的补丁
一律以 `.disabled` 后缀移出 glob 范围**，不删除、保留复核记录。

| 补丁 | 作用 | 状态 |
| --- | --- | --- |
| gen70900-sqe-size.patch | gen70900 SQE 大小 | 启用 |
| houji-io-coherent-rw.patch | IO 一致性读写路径 | 启用 |
| houji-scanout-pages-heap.patch | scanout 页从堆分配 | 启用 |
| houji-ubwc-anchor-invalidate.patch | UBWC anchor 失效 | 启用 |
| nx769j-submit-trace.patch | 提交跟踪 | 启用 |
| 0001-upstream-scanout-sync-and-coherent-retire.patch | 上游 scanout 同步 + coherent retire | **禁用（已合入 upstream）** |
| houji-ios18-no-gpu-role.patch | iOS 18 的 GPU role EXPORT_HDRS hack | **禁用（iOS18 专属）** |

## 禁用 1：0001-upstream-scanout-sync（已合入 upstream）

`0001-upstream-scanout-sync-and-coherent-retire.patch`（318KB，`diff -ruN` 格式）是
Kizashi3 针对 2026-12-07 前后 Adreno740 版本的补丁。当前主仓库 submodule
`drivers/Adreno740` 已 checkout 到 `9bf91609`，复核确认改动**已合入 upstream**：

- 补丁新增的 `NativeAdrenoScanoutSync.h` 已在 submodule 中存在；
- `ScanoutSync` / `coherent_retire` / `CoherentRetire` 标识已在
  `NativeAdrenoGlobalImportIndex.h`、`NativeAdrenoPublish.cpp`、
  `NativeAdrenoUserClient.cpp` 等多处出现。

且 `build-houji-gpu.py` 的"已应用检测"（`patch -R --dry-run`）对"已合入但上下文
漂移"的补丁会误判为未应用，随后 `patch --forward` 失败中断构建。故显式改
`.disabled` 移出 glob。若真机构建时发现 scanout 同步缺失，再对照 upstream 逐 hunk 核对。

## 禁用 2：houji-ios18-no-gpu-role（iOS 18 专属）

该补丁是为 iOS 18 的 xnu-11417 打的补丁：当时 IOKit C++ 驱动的编译环境拿不到
BSD 私有的 `PRIO_DARWIN_GPU_*` 与 `task_get_gpu_role`（`<sys/resource_private.h>`
不进入 KDK/EXPORT_HDRS），所以它在 `NativeAdrenoUserClient.cpp` 里本地定义这三个
宏并写死 `task_get_gpu_role` 返回 0。

macOS 27.3 的参考实现 **sheng 没有此补丁**（`UniXNU-sheng/patches/` 无任何
gpu-role 相关项），且其 Adreno740 用内核 compile records 编译、能取到真实 GPU
角色。xnu-12377 源码里符号本身也在：`bsd/sys/resource_private.h:133`
`PRIO_DARWIN_GPU_BACKGROUND=0x3`、`osfmk/kern/task.h:1332`
`task_get_gpu_role`。因此 macOS 27.3 不需要这个 iOS 18 hack，强行应用反而会
覆盖内核真实 GPU 角色传递。已改名为 `.disabled`。

> 注意：该结论以 sheng 的 macOS 27.3 构建链为准；`resource_private.h` 在 12377
> 仍不在 `bsd/conf/MASTER` 的 export 列表，最终以真机构建时 Adreno740 能否编译
> 通过为准。
