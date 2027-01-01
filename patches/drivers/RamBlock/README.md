# RamBlock 设备补丁

`houji-ramblock-perf.patch.disabled` — 已停用。
上游 `UniXNU/RamBlock` 在 `847e720`（Merge PR #7, perf/storage-4mib-pipelined-readv）
已把 `kStagePages` 32→64、`kStagePool` 8→16、`kRanges` 16→32 合入，本补丁内容与上游重复，
继续应用会 `patch` 冲突（2027-01-01 实测 2/2 hunk 失败）。按“不重复造轮子”保留文件仅作留痕，
由 `scripts/build-houji-source-storage.py` 的 `*.patch` 通配自动忽略。
