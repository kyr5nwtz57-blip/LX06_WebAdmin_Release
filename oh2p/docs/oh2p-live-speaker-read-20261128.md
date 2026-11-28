# OH2P 真机读取记录 — 2026-11-28

来源：chong 的 OH2P 真机（旧包 v1.0.17，固件 1.62.2），IP 192.168.1.6，SSH 22 口。
登录方式：Windows 上 `D:\AI-Work\release\doubao-installer-v1.0.17-20261122\configs\installer_rsa`
私钥（OpenSSH，3389 B），用户 root；须加 `-o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedKeyTypes=+ssh-rsa`
（旧 dropbear 只提供 ssh-rsa 主机密钥，现代 OpenSSH 默认拒绝）。
Mac 不能当桥（无终端/SSH）；桥只能是 Windows（Tailscale + OpenSSH）。

## 系统
- 内核 Linux 4.9.61（gcc 6.3.1 Linaro，2026-04-17 构建）
- 内存 MemTotal 247332 kB（≈256 MB，非网上说的 2 GB）
- 官方音频引擎：`/usr/bin/mipns-xiaomi -c /usr/share/mipns/ -r opus32`（与 LX06 同名）
- 旧包还在跑：`/data/xiaoai-plus/xiaoai_plus_speaker`（kslr xiaoai-plus）、`arecord -D noop`
  采麦克风（open-xiaoai 路线）、`curl https://ai-learning.opctool.top/device`（他的服务器报到）

## MTD 分区表（首份真机实测，网上无此表）
| mtd | 大小 | 名字 |
|-----|------|------|
| mtd0 | 2 MB | bootloader |
| mtd1 | 8 MB | tpl |
| mtd2 | 6 MB | boot0 |
| mtd3 | 6 MB | boot1 |
| mtd4 | 40 MB | system0 |
| mtd5 | 40 MB | system1 |
| mtd6 | 148 MB | data |

内核在 boot0/boot1（各 6 MB），可用 `dd if=/dev/mtd2` 从真机导。system 槽 40 MB（与 squashfs 40 MB 上限吻合）。

## 音频路径（tap 的关键）
- ALSA：Capture = dsnoop `hw:0,3`，48 kHz S32_LE，**4 声道**；播放 `hw:0,2`。
  `pcm.noop` 与 `pcm.mico_record` 都指向 Capture（open-xiaoai 的 hw:0,3→noop 改法）。
- **无 `libxaudio_engine.so`**（LX06 的 tap 目标在 OH2P 上不存在）。
- 有 **`libvpm.so`**（112,436 B）——VPM SDK（Dubhe insight 0.0.1，2025-07-15 编译）。
  导出接口（strings 实测）：`vpm_init`、`vpm_set_status`、`vpm_process`、`vpm_set_paras`、
  `vpm_get_paras`、`vpm_set_external_state`，回调 `vpm_sdk_data_callback` / `vpm_sdk_event_callback`。
  三路数据回调：`s_vpm_wakeup_data_callback`、`s_vpm_asr_data_callback`、`s_vpm_voip_data_callback`。
  `vpm_process` 入参含 `size / frame_size / data_frame_number`；处理结果走回调，不走输出 buffer。
- `/usr/share/mipns/` 下有 `mdspeech/` 与 `vpm/` 两个子目录（VPM 配置）。
- pns 启动脚本（`/etc/init.d/pns`，START=55，procd）：多机型共用。LX06 与 OH2P 同走
  `mipns-xiaomi -c /usr/share/mipns/ -r opus32 -l`；其它机型才走
  `-c /usr/share/xiaomi/xaudio_engine.conf`。脚本内还有 Nuance / SoundAI / gmems / soundiot
  四条别的引擎分支（LX01/LX05A 等机型用）。
- 官方唤醒引擎是 VPM 内的 **flexkws**（log 有 "notify flexkws current volume/combine status"），
  不是作者的 lwake CNN，也不是小智拼音 KWS。
- mipns 进程还加载了 `libspeexdsp`（回声/降噪），映射了 `/dev/snd/pcmC0D3c`（采）与 `pcmC0D2p`（放）。

## 结论
- **LX06 的 tap 不能原样移植**：它包的是 libxaudio_engine.so 的 `xaudio_wrapper_dnn`，
  OH2P 上既无此库也无此函数。OH2P 的对等物是 libvpm.so 的 `vpm_process`，
  但处理结果走回调（wakeup/asr/voip 三路），不是输出 buffer；
  要 tap 须拦截 `vpm_init` 注册的回调指针，是新的逆向工作，不是换个函数名就能搬。
  在 tap 做出来之前，OH2P 音频继续走 arecord 公开路线（无原厂降噪，与现在小智路径相同）。
- **唤醒引擎恢复不受 tap 影响**：作者的 lwake 引擎走 arecord 采 Capture，与 tap 无关，仍可按原计划恢复。
- **OTA 已具备分区表**：system0/system1 各 40 MB，内核在 boot0/boot1（dd 可导），可按作者的
  A/B 槽事务模型搭 OH2P 的 OTA；仍缺一次真机内核导出与备机验证。
- 语音客户端（豆包/小智）链接层已验证可在 OH2P 上跑（见 2026-11-28 移植核查），只剩真机通话验证。
