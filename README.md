# UniXNU-houji

小米 14（`houji` / SM8650 / Adreno 750）的 **macOS 27.3** UniXNU 设备仓库。

> 状态：**骨架已搭好，尚未能构建出 boot.img。** SM8650 + macOS 27.3 是全新组合，上游没有现成组件，正在按 sheng 基线逐项补齐。

## 两块来源

| 来源 | 抄什么 |
|---|---|
| [`UniXNU/UniXNU-sheng`](https://github.com/UniXNU/UniXNU-sheng) | macOS 27.3 的配置逻辑：`macos-27.3-26C5035r` profile、`os:configs/macos.config`、macOS 专用 `kernel_args`（无 `-v`/`serial=3`/`aks-sls=3`）、`chip_id=6050`、`text_fixups`、runtime `target=macos27 / build=26C5035r` |
| [`Kizashi3/UniXNU-houji`](https://github.com/Kizashi3/UniXNU-houji) | houji 板级数字：`userdata` 分区几何、UEFI `houjiPkg`、固件包哈希、boot.img v0 加载地址、`dram_size` |

## 目标

产出能 `fastboot boot` 的 macOS 27.3 boot.img（内核级），不刷分区、不覆盖 HyperOS。

## 当前缺口（按优先级）

1. **houji 的 macOS 27.3 内核组件不存在**：`ShengUfs`→houji UFS、`Adreno740`→Adreno 750、`ShengPreflight`→`HoujiPreflight`，全部要从 Kizashi3 的 iOS 18 版适配。
2. **`dts/houji.dts` 未复制**：从 Kizashi3 仓库取。
3. **`scripts/` 全部待适配**：`make-macos-data-seed.py`、`build-boot-runtime.py`（macos27 target）、`build-houji-*` 系列。
4. **`configs/houji_macos_defconfig` 未建**：参照 sheng 的 `sheng_macos_defconfig`。
5. **UEFI 固件仓库**：`Kizashi3/uefi-houji`（构建时经 `--uefi` 或 `UNIXNU_UEFI` 传入）。

## 参考

- sheng 官方基线：`https://github.com/UniXNU/UniXNU-sheng`（`board.toml` 的 macOS 27.3 override 是唯一权威）
- houji 板级：`https://github.com/Kizashi3/UniXNU-houji`
- 官方模板（SM8650 起步）：`https://github.com/Y344775637/UniXNU-houji` 与 `Y344775637/UniXNU-sm8650-common`
- 官方移植步骤：`https://unixnu.com/zh/porting/steps`

## 命令（构建已有设备时）

```sh
./unixnu defconfig houji_macos_defconfig -D ../UniXNU-houji
./unixnu fetch
./unixnu status --json
./unixnu tree
# macOS 每条构建命令带 --os macos-27
```
