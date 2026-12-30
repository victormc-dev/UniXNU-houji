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

## 0001 补丁版本告警（待构建阶段核对）

`0001-upstream-scanout-sync-and-coherent-retire.patch`（318KB）是 Kizashi3 用
`diff -ruN` 生成的"上游 scanout 同步 + coherent retire"全量补丁，针对的是
2026-12-07 前后的 Adreno740 版本。当前主仓库 submodule `drivers/Adreno740`
已 checkout 到 `9bf91609`（更新），`git apply --check` 在 `NativeAdrenoABI.h:13`
即失败，说明上下文已漂移。

- 其余 5 个小补丁（gen70900-sqe-size / houji-io-coherent-rw /
  houji-scanout-pages-heap / houji-ubwc-anchor-invalidate / nx769j-submit-trace）
  `git apply --check` 全部通过。
- `build-houji-gpu.py` 对每个补丁先 `patch -R --dry-run` 检测是否已合入、已合入
  则跳过，故 0001 若已并入 upstream 会被自动跳过。
- **待办**：GPU 构建阶段对照 `UniXNU/Adreno740` upstream HEAD，确认 0001 的改动
  是"已合入"还是"需重生成"，再决定保留/更新/删除，不本轮盲删。

