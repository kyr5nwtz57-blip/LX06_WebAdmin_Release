# OH2P 全量调用链核对 — 对照 DB-C rc45（源码 + rootfs）

**日期**：2026-11-28（19:59 后，chong 要求）
**范围**：`clean-rootfs/`（§13 修复后的最新版）对照 DB-C rc45 rootfs + fork 源码（`kws/lx06-installer/hooks/`）
**方法**：每条链从 DB-C 源码找出调用方与调用路径（谁调、调哪个路径、带什么参数；二进制里硬编码的路径用 `strings` 挖出），再到 OH2P rootfs 沿同一路径走一遍：调用方在不在、被调文件是不是 DB-C 版（MD5 与 rc45 比对）、权限/gid 对不对。
**参照物**：只认 rc45（rootfs + 源码）。移植者清单只当“地图”，不当标准。
**结论先行**：12 条链中 11 条通过；**发现 1 项高严重漏接（#1）**——官方唤醒绑定的触发事件无人写，§13 的 wakeup.sh 修复是必要但不充分；另有 4 项外观级观察（低，不影响运行）。

---

## 1. 漏接清单

### #1官方唤醒绑定的触发事件 `/tmp/lx06-official-bind-wake` 在 OH2P 上无人写

**调用链**：
```
VPM/flexkws 检出“小爱同学”
→ mipns-xiaomi 内 mdspeech winner 回调
→ native-wake-bridge.dispatch_mdspeech_winner()
→ lx06_official_bind_signal_at() 写 /tmp/lx06-official-bind-wake
→ webd.lx06_bind_poll() 认领该文件
→ lx06_official_bind_decide_at() 查 /data/wakeword/official_bind
→ lx06_launch_script(id, "小爱同学", "official")
→ run_app_profile() → /usr/bin/lx06-keeper start … /data/lx06/apps/<脚本>
```

**断点**：写 `/tmp/lx06-official-bind-wake` 的唯一生产代码是 `native-wake-bridge.c:375` 的
`lx06_official_bind_signal_at()`（经 `dispatch_mdspeech_winner()` 调用）。实测：
- 全 rc45 rootfs 里引用该路径的二进制只有两个：`processed-mic-tap.so`（写方）和 `lx06webd`（读方）。
- `dispatch_mdspeech_winner` / `stock_mdspeech_winner` / `lx06-native: official bind signal failed`
这三个字符串**只存在于 `processed-mic-tap.so`**；webd、wakeword_template、wakeword_calibrate 里都没有。
- `processed-mic-tap.so` 是 LX06-only：它包 `libxaudio_engine.so` 的 `xaudio_wrapper_dnn`，而 OH2P 没有
`libxaudio_engine.so`；它靠 pns 的 `LD_PRELOAD` 被装进 mipns-xiaomi。OH2P 上该.so 不存在、pns 也不设
LD_PRELOAD，mipns-xiaomi 里没有任何 bridge 字符串。
- DB-C 版 `/bin/wakeup.sh` 只写 `/tmp/lx06-official-wake`（第 167 行），不写绑定事件、不触发拉起。
webd 里 `/tmp/lx06-official-wake` 只进 `ww_official_priority()`（抑制本地词分发）和
`official_wake_recent()`（新近性判断），**没有任何一条代码路径能由该 marker 单独拉起绑定脚本**。
webd 的 `lx06_launch_script(id, "小爱同学", "official")` 唯一调用点在 `lx06_bind_poll()` 内，
而 `lx06_bind_poll()` 的第一步就是 `rename(/tmp/lx06-official-bind-wake, …)`——文件不存在即直接返回。

**影响**：即使 §13 的 OTA（/bin/wakeup.sh 已是 DB-C 版）装上后，喊“小爱同学”仍只会是官方小爱应答，
绑定的脚本（doubao_watch.sh / xz_watch.sh）不会被拉起——因为 webd 永远等不到绑定事件。
§13 只修了“标记”这一半，没修“触发事件”这一半。

**严重程度**：高——官方唤醒绑定是 chong 明确要的“劫持官方小爱唤醒词”能力，也是 tap 之前最可靠的唤醒路；
且 §13 交付时已向 chong 承诺“升完喊小爱同学绑定脚本就起来”，若不补这一环，OTA 验证时会再次落空。

**修复方向**（只报告、不动手，等定夺）：
- 首选：把绑定事件发射接进正在做的 VPM tap（`workspace/goals/oh2p-tap-vpm/vpm-tap.c`）。
tap 已包 `vpm_init`、换了 wakeup 回调指针（config +0x18c）；在 wakeup 回调里读
`/data/wakeword/official_bind`，若已绑定则写 `/tmp/lx06-official-bind-wake`（内容为脚本名 + `\n`，
与 `lx06_official_bind_signal_at` 同格式）并写 `/tmp/lx06-native-wake`（`official <serial> 1` 格式，
与 `record_wake` 同格式，供 `ww_official_priority` 读）。注意：写事件前须先调原回调、不阻塞、不吞回调，
否则影响官方 flexkws 唤醒；且须与 tap 的音频复制共用同一份回调包装。
- 备选：单独写一个只做“VPM wakeup 回调 → 写绑定事件”的小 LD_PRELOAD 桥，不碰音频；但与 tap 重复挂钩同一回调，
两处都要维护，不推荐。
- 不推荐：改 webd 让它看到 `/tmp/lx06-official-wake` 就直接拉脚本——会绕过 bridge 的仲裁逻辑
（bind ARMED 判定、session 抢占、stream 停止），且偏离 DB-C 的设计，今后上游升级难移植。
- 无论选哪条，修好后须进 `build-clean-rootfs.py` 断言（文件 + MD5/SHA），并走 OTA 下发；真机验证点：
喊“小爱同学”后 `/tmp/lx06-official-bind-wake` 应出现并被 webd 认领、`/tmp/lx06-official-wake` 应出现、
绑定脚本应拉起（`xiaozhi.talk.log` / doubao 日志有新会话）。

---

## 2. 已确认无问题的链（简表）

| # | 链 | 验证方法 | 结论 |
|---|---|---|---|
| 1a | 官方唤醒绑定 · 标记一半 | mipns strings 确认硬编码 `/bin/wakeup.sh`；两处 wakeup.sh MD5 均为 `fb63067a`；OFFICIAL-GATE 138–170 行在、167 行写 `/tmp/lx06-official-wake`；webd 含两 marker + bind event 路径；official-router 与 rc45 逐字节一致 | 通过（§13 已修；但触发事件见 #1） |
| 1b | `/tmp/lx06-native-wake` 产生方 | bridge 编进 wakeword_template、wakeword_calibrate、webd（均含 `LX06_WAKE_NATIVE` / record syslog）；三者与 rc45 逐字节一致；`record_wake` 写 `"<kind> <serial> <event>\n"`，与 webd 的 `strncmp(kind,"official ",9)` 格式对得上 | 通过（读侧）；写侧的 VPM 回调挂钩见 #1 |
| 2 | 本地录音词唤醒 | watch-ww.sh：`capture=--kws-framed`（强制）、tpl/reader/supervisor/event 路径对；processed-mic-read 垫片：`--ready-file` 处理 + `exec arecord -D micboost …`；wakeword_template、kws-supervisor MD5 与 rc45 一致；模型校验门（enabled、feature、threshold ∈ (0,0.26]、model_sha256 比对、`check`）都在 OH2P 版 watch-ww.sh 里 | 通过（检测本身弱是音频质量问题，非接线） |
| 3 | 录音 | ww-record.sh:104 `arecord -D micboost`、:100 template capture、:161 ww-enroll-asr.sh；ww-enroll-asr.sh 与 rc45 逐字一致（wake_cloud_asr / wake_sample_commit / `/tmp/lx06-control-asr-probe.sock`）；两 helper MD5 一致；asound.conf：Capture=dsnoop→hw:0,3，micboost=route 30x | 通过 |
| 4 | 脚本配置 | script-settings MD5 一致；7 个助手二进制 MD5 全一致；调用方：lx06-model-tool←5 个语音脚本，lx06-model-audio/voice/dialogued←chatgpt/deepseek/grok；lx06-model-asr、lx06-dialog-light 在两边树里都无运行时调用方（见 §3 备注）；lx06-native-audio-supervisor 由 preflight 与 control-asr-bootstrap.so 引用 | 通过 |
| 5 | mico_aivs_lab 探针 | init 脚本与 rc45 逐字节一致；3 个 LD_PRELOAD.so MD5 一致；preflight MD5 一致；safe_file 清单逐项核对：除 `/etc/init.d/lx06-native-audio`（刻意缺 → bridge 兜底）外全在且 mode/uid/gid 对；`/usr/bin/mico_aivs_lab` 与 `libaivs_sdk.so` 内容不同是官方硬件版，mode 755、0:0 对（safe_file 只查 mode+属主） | 通过（真机 19:30 已验 probe socket 出现、asr ok） |
| 6 | OTA | 源码 `ota-verify.c:83` 接受 LX06 或 OH2P；rootfs 内 webd SHA256 `440b99cd…`（放宽版），与 vendored `lx06webd-oh2p-new` 一致；非 rc45 原版 `502c3fdd…` | 通过 |
| 7 | Init 服务 | lx06xiaoai、lx06-portwatch、lx06-watchdog、lx06officialrouter、mico_aivs_lab 与 rc45 逐字节一致；pns diff 只有：-r opus32 保留（刻意）、无 tap LD_PRELOAD（刻意）、model 表加 OH2P（正确）、STOP=05（官方）；rc.d：S54/S55/S60lx06-user/S62lx06wakeword/S65/S70/S84router 全在且指向一致，S84lx06-native-audio 缺（刻意）；init-launch.sh MD5 一致 | 通过 |
| 8 | 语音脚本 | session-run MD5 一致；安装包 ZIP 内 8 个脚本都在，xz/doubao 均含 `# LX06-OFFICIALWAKEUP: on` 与 CLIENT_SHA；client 二进制嵌在脚本 payload 里（非固件文件）；session-run 被 5 个语音脚本 + mcp_task_watch.sh 引用 | 通过 |
| 9 | 音频 | asound.conf micboost 定义在；arecord 调用点两处都用 `-D micboost`（ww-record.sh:104、processed-mic-read 垫片） | 通过 |
| 10 | Router | official-router、lx06-listen-window MD5 一致；S84 init 一致；strings 含 `/tmp/lx06-native-wake` 与 `/data/wakeword/official_bind` | 通过 |
| 11 | Web88 | webd 放宽版（见 #6）；NEEDED（libssl/libcrypto 1.0.0、libc、libgcc_s、ld-linux）全在 rootfs；最高 GLIBC 需求 2.22 < 设备 2.25；favicon.ico MD5 一致；index.html 是 LibreVox 版（预期改动） | 通过 |
| 12 | Keeper / watchdog | lx06-keeper、lx06-health-keeper、lx06-watchdog.sh MD5 一致；keeper.c `JOB_FILE_CAP 262144`；watchdog：88+89 双死 120s（12×10s）→ reboot -f；webd 经 `/usr/bin/lx06-keeper start … /data/lx06/apps/%s` 拉脚本，keeper socket `/var/run/lx06-keeper.sock` 在 webd strings 里 | 通过 |

**补充**：全树 MD5 diff（rc45 2129 文件 vs OH2P 2088 文件）已跑完。仅 rc45 有的 154 个文件全是 LX06 硬件
（WiFi/蓝牙固件、内核模块、DLNA、libxaudio_engine.so、processed-mic-tap.so、DNN 模型、mico.l06a 配置）；
仅 OH2P 有的 113 个文件全是 OH2P 硬件（seekwave 固件、skw 模块、libvpm.so、libflexkws.so、VPM kws 模型、OH2P init 服务）。
348 个内容不同的文件里，除 `/usr/lib/lx06/` 下 5 处预期改动（wake-stack.json、watch-ww.sh、ww-record.sh、
web/index.html、processed-mic-read）+ webd（放宽版）+ pns（刻意）+ asound.conf（micboost）外，
其余全是官方底包硬件文件（声音、内核模块、micocfg、lib）。gid 差异 0 个（§12 的 chown 修复保持住了）。
wake-stack.json 66 条逐条校验：0 缺失、0 SHA 不符。

---

## 3. 备注（不是漏接）

- **lx06-model-asr、lx06-dialog-light 无运行时调用方**：全 repo 源码 + 全 rootfs 二进制 strings 都找不到调用者
（只有 wake-stack.json 清单与 dialog-light-api.md 文档提到）。两边树里都是如此——DB-C 原样出货的闲置工具，
在 OH2P 上同样闲置。文件在且与 rc45 逐字节一致即为正确，不报漏接。
- **lx06-native-audio-supervisor**：由 preflight 与 control-asr-bootstrap.so 引用，属 native-audio 栈；
服务本身刻意不装（S84 缺 → preflight 失败 → bridge 兜底），二进制在位即可。
- **`/usr/bin/mico_aivs_lab` 与 `libaivs_sdk.so` 内容与 rc45 不同**：是官方硬件版二进制（OH2P 518916 B vs LX06 424704 B），
非 DB-C 改动；safe_file 只校验 mode 与属主，两者均为 755、0:0，通过。

## 4. 外观级观察（低，不影响运行，不列入漏接）

| # | 项 | 说明 |
|---|---|---|
| O1 | `etc/rc.local` 缺 DB-C 注释块 | rc45 的 rc.local 有一段 DB-C 注释（说明用户代码只走 S60 lx06-user + keeper，本文件是 no-op `:`）；OH2P 版只有 stock 头 + `exit 0`。功能完全相同（都不执行任何命令）。如要与 rc45 逐字一致可补注释，无功能影响。 |
| O2 | `etc/asound.conf` mode 644 vs 664 | 不在 preflight safe_file 清单里，ALSA 读取不受 mode 影响。无功能影响。 |
| O3 | `usr/lib/lx06/web/index.html` mode 755 vs 644 | webd 只读文件内容，执行位无意义。无功能影响。 |
| O4 | `bin/shut_led`：rc45 是 symlink→show_led，OH2P 是同内容实体文件 | MD5 与 show_led 相同，调用效果一致。无功能影响。 |

## 5. 刻意偏差（已在 §12.3 留档，本次复核确认无变化，不重复报）

- pns 保留 `-r opus32`；lx06-native-audio（S84）不加；preflight `--check` 在 OH2P 上注定失败走 bridge 兜底；
processed-mic-tap.so、libxaudio_engine.so 不装（LX06-only）。

---

**核对人注**：本次是“调用链”核对，不是文件存在核对。唯一的高严重项 #1 正是文件存在核对查不出来的类型——
`/bin/wakeup.sh`、webd、official-router、wakeword_template 全部在位且版本都对，但写绑定事件的那一环
（VPM winner 回调挂钩）只存在于 LX06 的 tap.so 里，OH2P 上没有任何等价物。建议在向 chong 交付 OTA 验证结论前，
先把 #1 的修复路径定下来，否则 OTA 装完喊“小爱同学”仍不会拉脚本。
