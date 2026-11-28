# OH2P 移植（LibreVox）

本目录收录 OH2P 机型的移植构建源码与核对记录，2026-11-28 整理。
上游（DataBase-Cooper 的 LX06_WebAdmin_Release）是 LX06-only，
OH2P 的适配层全部在这里，与上游源码分开，便于上游出新版时同步。

## 文件

- `build-clean-rootfs.py` — 从 OH2P 官方 1.58.6 rootfs + rc45 覆盖层重建
  干净固件的脚本（断言在内：7 个助手二进制、wakeup.sh、tap、垫片、webd）。
- `build_oh2p_ota.py` — 把固件打包成 `.lx06ota` 的脚本。
- `librevox-oh2p-page.html` — OH2P 的 Web88 页面源码（由 LibreVox UI 分支演变来）。
- `vpm-tap.c` — OH2P 的 VPM tap 源码（LD_PRELOAD，拦截 `vpm_init` 回调；
  注意：asr 回调路径已证实不通，音频走 arecord 垫片，tap 只留唤醒 + 绑定事件）。
- `docs/PROVENANCE-REPORT.md` — 构建来源与历次修复记录（§8–§24）。
- `docs/CALLCHAIN-AUDIT-*.md` — 12 条调用链核对报告。
- `docs/MODEL-COPY-AUDIT-2026-11-28.md` — LX06/OH2P 双包型号文案核对报告。
- `docs/README-OH2P-OTA-2026-11-28.md` — OTA 机制说明。
- `docs/libvpm-逆向笔记-2026-11-28.md`、`docs/vpm-tap-说明-2026-11-28.md` — tap 逆向笔记。
- `docs/oh2p-live-speaker-read-20261128.md` — OH2P 真机读取记录（分区表等）。
- `docs/author-delta.txt`、`docs/porter-delta.txt`、`docs/clean-vs-official.txt`、
  `docs/clean-vs-porter.txt`、`docs/porter-provenance.json` — 与原作者版、移植版的
  差异来源记录。

## 注意

- 本目录只含文本源码。构建产物（二进制固件、webd、exe、ZIP、`.lx06ota`）
  不进 git，在 Drive 上以 Release 附件形式保存。
- `build-clean-rootfs.py` 内的路径是 2026-11-28 工作区绝对路径
  （`~/workspace/ota/...`），换机器重建时需按实际路径调整。
- OH2P 的 board_id 不稳定（实测 7→8→9），webd 已删掉 board_id 门禁，
  机型匹配只认 OTA 包的 model 检查。
