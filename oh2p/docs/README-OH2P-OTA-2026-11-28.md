# OH2P 首个 .ota 升级包 — 说明（2026-11-28）

**只做了包 + 校验。没有传到真机、没有安装、没有传 Drive。**

## 包

| 项目 | 值 |
|---|---|
| 文件 | `~/workspace/ota/LibreVox-1.0.0-OH2P.lx06ota` |
| 大小 | 41,127,936 B（= 4096 header + 6,291,456 kernel + 34,832,384 rootfs） |
| SHA256（整包） | `260fcd390fad1b9a38837a749ac3f53c8c29077d9f23adb7405bc331c676702b` |
| 版本 | 1.0.0（LibreVox 版本号，与 LX06 同版） |
| 型号字段 | `model=OH2P` |

Header（4096 B，LX06OTA1 格式，NUL 填充）：

```
LX06OTA1
model=OH2P
version=1.0.0
kernel_size=6291456
kernel_sha256=82e66507775dab08ca7217687573b7d4f792cfcb6bae99ab87f8e05c5b08a8f3
rootfs_size=34832384
rootfs_sha256=9c02f7975e580a73b60a0ba9835e8f271cab05d92ee8674d7eea4ee9abdd7551
payload_sha256=358cffe667b90773b282cedd905582dbe087ec8f5d1767cf6f3e8d2a6a67c81e
data_schema=1
```

## 包里是什么

- **内核**：OH2P 真机 /dev/mtd2（boot0）导出的 Android boot 镜像
  `~/workspace/ota/oh2p/kernel/oh2p-kernel-2026-11-28.bin`，6,291,456 B，
  SHA256 `82e66507…`（与 header 一致）。**不是 LX06 内核**
  （LX06 内核 SHA256 是 `46b3fdb5…`）。内核 3,842,048 B + ramdisk
  1,449,984 B + second 108,544 B，page 2048。
- **根文件系统**：最新 LibreVox OH2P 固件
  `~/workspace/ota/oh2p-installer/stage/oh2p-official-ssh/root.squashfs`，
  34,832,384 B（33.22 MB，< 40 MB 槽位），SHA256 `9c02f797…`。
  已开包核对：含音频增益修复（asound.conf `pcm.micboost` route 30 倍，
  ww-record.sh 与 processed-mic-read 均用 `arecord -D micboost`）
  和 7 个补回的二进制（lx06-model-tool/-audio/-voice、lx06-dialogued、
  lx06-dialog-light、lx06-model-asr、lx06-native-audio-supervisor）。

## 格式

与 DB-C 的 `.lx06ota` 完全相同：4096 字节 ASCII header + 原始 boot.img +
原始 root.squashfs，无压缩、无签名，SHA-256 只做完整性校验。打包工具是
DB-C `online_upgrade_package.py` 的复制品
（`~/workspace/ota/oh2p/build_oh2p_ota.py`），唯一改动是 model 字段允许
OH2P（另见下节）；哈希、大小上限（内核 ≤6 MB、rootfs ≤40 MB）、镜像头
校验（Android boot / SquashFS v4 XZ）全部未动。

## 校验结果（四组对照，全部有据）

| 校验 | 结果 |
|---|---|
| 改版打包器自带 verify（build 内已跑一次 + 单独跑一次） | **通过**，exit 0 |
| 改版 Python verifier | **通过**，exit 0 |
| 独立哈希复核（python hashlib 直接算三段） | kernel/rootfs/payload 三个 SHA-256 与 header 一致；总大小精确，无尾随字节 |
| C 校验器（ota-verify.c 原码 + vendored LibTomCrypt 编译，model 检查放宽为 LX06/OH2P） | **通过**，`{"ok":true,"version":"1.0.0","kernel_size":6291456,"rootfs_size":34832384}` |
| 原版 DB-C Python verifier | **拒绝**，`error: unsupported model or data schema`，exit 1 |
| 原版 C 校验器（未改 model 检查） | **拒绝**，`error: invalid LX06OTA1 header`，exit 1 |
| 原版 C 校验器验 LX06 包（对照，证明原版工具本身正常） | 通过 |

结论：**包本身结构与哈希全部正确；原版工具拒绝它唯一的原因是
model=OH2P**，其余没有任何一项不通过。

## 关键发现：型号门（model gate）——装之前必须先定

设备端（OH2P 固件里的 webd 与 rc45 逐字节相同）只有一个型号检查点：

- `ota-verify.c` 的 `ota_parse`：`model` 必须是 `LX06`，否则整个包无效。
  webd 的注释也写明“model=LX06 亦在其内校验”。`ota-policy.h` 另有一道
  `unsupported_model` 检查，但 webd.c 里没有调用它，不生效。
- Web88 上传框只接受 `.lx06ota` 后缀的文件（`accept=".lx06ota"`），
  所以 OH2P 包的文件名必须保持 `.lx06ota` 结尾才能被选中。

也就是说：**这个 model=OH2P 的包，用现有固件在 Web88 上点“固件升级”
会直接被拒（verify-only 也一样），不是包错了，是固件只认 LX06。**
要真正走通 OTA，二选一：

- **A（推荐，干净）：先 USB 重刷一次**带新 webd 的固件——把 webd 的
  model 检查放宽为接受 OH2P（改 `ota_parse` 一行，重新交叉编译 webd，
  打进 rootfs）。之后所有 OH2P 包都用 model=OH2P，型号标签诚实，
  LX06 的包永远装不上 OH2P，OH2P 的包也永远装不上 LX06。
  代价：再烧录一次（最后一次 USB 烧录，之后全走 OTA）。
- **B（不推荐，走捷径）：把这个包的 model 改回 LX06 再打。** 现有固件
  会直接接受，OTA 立刻能用。但型号标签是错的——万一这个文件被传到
  一台真 LX06 上，设备也会接受并刷入 OH2P 内核，直接变砖。
  文件名里写 OH2P 也拦不住一次手滑。

## 下一步（真机 verify-only 测试，待定）

1. 先定 A 或 B（建议 A）。
2. 若选 A：改 webd → 重编 rootfs → 重打安装包 → USB 重刷一次 →
   再用这个包在 Web88「固件升级」先点校验（verify-only，不装），
   确认 `verified:true`。
3. 若选 B：用 `build_oh2p_ota.py build --model LX06 …` 重打一版
   （文件名仍带 OH2P），同样先 verify-only。
4. verify-only 通过后，再在备机（不要先用主力机）点安装，观察
   A/B 翻转 + 重启 + Web88 恢复；确认无误后才谈量产。

## 安全红线（重申）

- 这个包只能上 OH2P。LX06 的 `.lx06ota` 也绝不能上 OH2P。
  两边内核不同，刷错即变砖。
- 任何时候不要把 model=LX06 但内容是 OH2P 的包发给别人（见 B 的风险）。
