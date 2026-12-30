# Adreno740 (A750) 适配补丁

这些补丁应用在 UniXNU 主仓库 `drivers/Adreno740/` 内核框架之上，由
`scripts/build-houji-gpu.py` 复制框架后逐个 `patch -p1` 应用。
build-houji-gpu.py 用 `glob('*.patch')` 收集补丁，因此**被禁用的补丁
一律以 `.disabled` 后缀移出 glob 范围**，不删除、保留复核记录。

| 补丁 | 作用 | 状态 |
| --- | --- | --- |
| 0001-upstream-scanout-sync-and-coherent-retire.patch | 上游 scanout 同步 + 一致性 retire | 启用 |
| gen70900-sqe-size.patch | gen70900 SQE 大小 | 启用 |
| houji-io-coherent-rw.patch | IO 一致性读写路径 | 启用 |
| houji-scanout-pages-heap.patch | scanout 页从堆分配 | 启用 |
| houji-ubwc-anchor-invalidate.patch | UBWC anchor 失效 | 启用 |
| nx769j-submit-trace.patch | 提交跟踪 | 启用 |
| houji-ios18-no-gpu-role.patch | iOS 18(xnu-11417) 未导出 `PRIO_DARWIN_GPU_*`/`task_get_gpu_role`，把进程当前景角色 0 | **禁用** |

## 禁用原因（houji-ios18-no-gpu-role.patch）

该补丁是为 iOS 18 的 xnu-11417 打的补丁：当时 `EXPORT_HDRS` 不向 IOKit
C++ 驱动暴露 BSD 私有的 `PRIO_DARWIN_GPU_BACKGROUND/UTILITY/DENY` 与
`task_get_gpu_role`，所以它在 `NativeAdrenoUserClient.cpp` 里本地定义这三个
宏并写死 `task_get_gpu_role` 返回 0。

macOS 27.3 的目标内核是 **xnu-12377.121.6**，已直接暴露这两个符号：

- `bsd/sys/resource_private.h:133` → `PRIO_DARWIN_GPU_BACKGROUND = 0x3`
- `osfmk/kern/task.h:1332` → `extern darwin_gpu_role_t task_get_gpu_role(task_t)`

因此该 hack 在 12377 不再需要，强行应用反而会重定义符号、覆盖内核真实
GPU 角色传递。已改名为 `houji-ios18-no-gpu-role.patch.disabled`。
