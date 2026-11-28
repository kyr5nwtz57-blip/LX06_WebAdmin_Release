# OH2P 最终全量调用链核对 — tap 已编进固件之后

**日期**：2026-11-28（tap 编进固件后，交付用户测试前最后一道关）
**范围**：`clean-rootfs/`（§15 的 tap 版）对照 DB-C rc45 rootfs + fork 源码（`kws/lx06-installer/hooks/`）
**方法**：沿用上轮（CALLCHAIN-AUDIT-2026-11-28.md）：每条链从 DB-C 源码找出调用方与调用路径（谁调、调哪个路径、带什么参数；二进制硬编码路径用 `strings` 挖出），再到 OH2P 新 rootfs 沿同一路径走一遍：调用方在不在、被调文件是不是 DB-C 版（MD5 与 rc45 比对）、权限/gid 对不对；同时核 build 脚本里有无断言。
**参照物**：只认 rc45（rootfs + 源码）。移植者清单只当“地图”，不当标准。
**结论先行**：14 条链（上轮 12 条 + tap 新增 2 项）中 12 条通过；**发现 2 项漏接：#1 高（processed-mic-read 仍是 arecord 垫片，tap 音频无人消费）、#2 中（xiaoai-recovery init + S71 缺失）**。tap 的绑定事件发射本身验证正确。**交付结论：官方绑定可测；录音词唤醒改善不可测——须先补 #1，否则 §15 的验证项 2 不成立。**

---

## 1. 漏接清单

### #1processed-mic-read 仍是 arecord 垫片 —— tap 的处理后音频无人消费，录音词唤醒不会改善

**调用链（应有的）**：
```
VPM asr 回调
→ libvpm-tap.so asr_wrap() 复制音频
→ 发布 LXA1 到 /tmp/lx06-mic（16 字节头 + 320 字节 PCM）
→ processed-mic-read（真正版）订阅 /tmp/lx06-mic/<name>.sock
→ 输出单声道 16k PCM 给 kws-supervisor
→ wakeword_template 做 CNN/DTW 匹配
→ /tmp/lx06-ww-event → 脚本拉起
```

**断点**：`clean-rootfs/usr/lib/lx06/xiaoai/processed-mic-read` 是 **ASCII 文本垫片**，内容只有：
```
# OH2P: Capture + fixed 30x gain (micboost). Raw PDM bypasses VPM gain.
exec arecord -D micboost -f S16_LE -r 16000 -c 1 -t raw -q
```
rc45 的同路径文件是 **ELF 32-bit ARM 静态二进制**（398,576 B，MD5 `42de680f649ea59ba1c28c2b2b166cc9`），strings 含 `/tmp/lx06-mic/kws.kt1`、`/tmp/lx06-mic/kws.ke2`、`/tmp/lx06-mic/kws.lock` 等订阅路径；源码 `processed-mic-read.c` 在 `/tmp/lx06-mic/<name>.sock` 上 bind + flock + recvmsg，只读 tap 的 LXA1，不读 arecord。

**影响**：tap 往 `/tmp/lx06-mic` 发处理后音频，但没有任何订阅者；wakeword_template 吃的仍是垫片的 arecord 裸音频。**§15 交付时写的验证项 2（“喊‘你好小智’，录音词唤醒应比 arecord 时灵敏”）用这版固件测不出来**——不是 tap 没工作，是 tap 的音频没接进匹配器。官方绑定不受影响（绑定事件走 wakeup 回调，与音频路径无关）。

**为什么会漏**：tap 任务的 brief 只写了“加 libvpm-tap.so + pns LD_PRELOAD”，没写“恢复真正的 processed-mic-read”。垫片是 tap 之前的临时桥（arecord + micboost），当时留着是正确的；但 tap 编进固件时没人把它换回来，音频链就断在最后一环。这是与 wakeup.sh 同类的错误——只改了生产方，没改消费方。

**严重程度**：高——录音词唤醒改善是 tap 的两个验收目标之一（另一个是官方绑定）；用户已明确问过“录音词不能唤醒跟 tap 有直接关系吗”，答复是“是，tap 是根本解”。若这版发给用户测录音词，他会看到毫无改善，等于 tap 白做。

**修复方法**（只报告、不动手）：
- 把 rc45 的 processed-mic-read 二进制（MD5 `42de680f649ea59ba1c28c2b2b166cc9`，静态链接，设备可直接跑）拷进 clean-rootfs，替换垫片；`build-clean-rootfs.py` 加 SHA256 断言。
- 重打 rootfs + OTA + 安装包，走同一 Drive id 替换。

**风险提示（须一并告知用户）**：真正版 processed-mic-read 在 `/tmp/lx06-mic` 上 bind 后 recvmsg 等包，**没有 fallback**——若 tap 不发包（回调偏移量错了、vpm_init 没包上），匹配器将收不到任何音频，唤醒会彻底死掉，比现在“脆弱但能用”的 arecord 状态更差。稳妥 rollout 分两步：(a) 先发当前版固件，用 `LX06_VPM_TAP_DEBUG=1` 看日志确认 tap 在发 asr 帧（tap 发包不依赖订阅者，日志可直接证明）；(b) 确认发包后再换真正版 processed-mic-read 发第二版 OTA，再测录音词唤醒。或一步到位直接换，靠 OTA 回退兜底（上一版 OTA 在 `~/workspace/ota/LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`）。两种走法都可行，选哪种由 chong 定。

### #2xiaoai-recovery 的 init 脚本 + S71 软链缺失 —— 语音栈崩溃级联恢复不启动

**调用链（应有的）**：
```
procd（S71）→ /etc/init.d/xiaoai-recovery start
→ /bin/sh /usr/lib/lx06/xiaoai-recovery.sh
→ 监视 pns/media/mico_aivs_lab，崩溃时级联重启（mediaplayer → mibrain_service → voip → mico_aivs_lab），不 reboot
```

**断点**：`/usr/lib/lx06/xiaoai-recovery.sh` 在 OH2P rootfs 里**有**（8,790 B，MD5 `c5b1658b6899c7f398aae0946a9874f8`，与 rc45 一致），但 `/etc/init.d/xiaoai-recovery` **缺失**，`/etc/rc.d/S71xiaoai-recovery` **缺失**——服务永远不会启动，脚本文件成了孤儿。rc45 里三者齐全（init 在 `hooks/robust/xiaoai-recovery.init`，S71 软链在 rc.d）。该脚本不引用任何 LX06-only 路径（无 libxaudio、无 processed-mic-tap、无 lx06-mic），重启的都是 OH2P 上存在的服务（pns、mediaplayer、mibrain_service、voip、mico_aivs_lab），在 OH2P 上可直接跑。

**影响**：语音栈（mediaplayer/mibrain/voip/mico）崩溃时无人级联重启；mipns 本身有 pns 的 procd respawn（3600 5 0）可自拉起，但级联里的其他服务半死不自愈。S70 watchdog 只管 88+89 双死 120s 后整机 reboot，覆盖不了“语音栈瘫痪但 Web88 还活着”的情况。

**严重程度**：中——不影响正常功能，是 robustness 缺口。但现在 tap 刚接进 mipns（新增的崩溃风险点），缺了这层恢复，tap 若导致 mipns 异常，级联恢复兜底也没有，风险比平时更大。

**修复方法**（只报告、不动手）：把 repo 的 `hooks/robust/xiaoai-recovery.init` 拷为 `/etc/init.d/xiaoai-recovery`，加 S71 软链指向它；`build-clean-rootfs.py` 加 MD5 断言；随下次 OTA 一起下发。

---

## 2. tap 集成验证（新增 2 项，均通过）

### 2a. 官方绑定事件发射 —— 通过

| 核对点 | 方法 | 结果 |
|---|---|---|
|.so 含两事件文件路径 | strings libvpm-tap.so | `/tmp/lx06-official-bind-wake`、`/tmp/lx06-native-wake`、` /data/wakeword/official_bind`、`/data/wakeword/official_xiaoai`、` /tmp/lx06-mic` 全在 |
| vpm_init 导出 | readelf -Ws | GLOBAL FUNC `vpm_init` |
| NEEDED / GLIBC | readelf -d / -V | 仅 libdl.so.2 + libc.so.6；最高 GLIBC 2.4（设备 2.25） |
| 绑定名校验与 webd 一致 | 对照 `official-bind.h:30` `lx06_bind_name_ok` 与 tap `bind_name_ok` | 逐字一致：非空、≤64、无前导点、仅 `[a-zA-Z0-9._-]` |
| 绑定事件文件格式与 bridge 一致 | 对照 `official-bind.h:163` `lx06_official_bind_signal_at` | 一致：`<id>\n`，tmp+rename 原子写 |
| native-wake 行格式与 bridge 一致 | 对照 `native-wake-bridge.c:250` `record_wake` | 一致：`official <serial> 1\n`（serial 单调递增） |
| 官方开关 | 对照 `official-bind.h:45` `lx06_official_kws_enabled_at` | 一致：缺文件=开，只有首字节 `0` 才关 |
| 原回调先调、不阻塞、不吞 | 读 `wakeup_wrap` | 先调 `orig_wakeup`，再 `emit_official_bind()`；失败静默跳过；errno 保持 |
| 开关 | 源码 | `LX06_VPM_TAP_BIND=0` 关闭发射（默认开） |
| pns 只给 mipns 加 LD_PRELOAD | 读 clean-rootfs `/etc/init.d/pns` | 仅 `_start_mipns_xiaomi()` 内第 90 行 1 处，`grep -c LD_PRELOAD` = 1 |
|.so 在位且 SHA 对 | sha256sum | rootfs 内 `89f52799325b65b94d93e0d06d21083e172ff71e93abff986d319ccef3e3b27e`，与 vendored 一致；13,616 B |
| build 脚本断言 | 读 `build-clean-rootfs.py` 4p | vendored.so 存在 + SHA 断言、拷后 SHA 断言、pns 行断言（恰好 1 处）全在 |

### 2b. VPM 音频 tap —— 代码通过，消费方缺失（见 #1）

| 核对点 | 方法 | 结果 |
|---|---|---|
| vpm_init 包装三路回调 | 读 `vpm-tap.c` | wakeup +0x18c、asr +0x190、voip +0x194，NULL 槽不动、已包装不重复包 |
| 帧切分 | 读 `feed_mono`/`feed_stereo` | staging 缓冲拼 320 字节整帧；asr 声道模式 `LX06_VPM_TAP_ASR_CH` 0/1/2 |
| 默认只发 asr 路 | 读 `load_config` | `cfg_pub_asr=1` 默认，wakeup/voip 默认不发（环境变量可开） |
| LXA1 发布格式 | 读 `publish_frame` | magic `0x3141584c`、16 字节头 + 320 字节 PCM、KWS3/KWT1；与 LX06 的 processed-mic-tap.c 同机制 |
| 线程安全 | 读源码 | GCC 原子自旋锁，无 pthread；NEEDED 不含 libpthread |
| **消费方** | 查 rootfs | **processed-mic-read 仍是 arecord 垫片（见 #1），tap 音频无人订阅** |

---

## 3. 回归检查（tap 编进固件后，之前修好的东西没丢）—— 全部通过

| 项 | 验证 |
|---|---|
| /bin/wakeup.sh 仍是 DB-C 版 | 两处 MD5 均为 `fb63067a`，与 rc45 一致 |
| 7 个助手二进制 | MD5 全与 rc45 一致（lx06-model-tool/-audio/-voice、lx06-dialogued、lx06-dialog-light、lx06-model-asr、lx06-native-audio-supervisor） |
| webd 仍是放宽版 | `/usr/sbin/lx06webd` SHA256 `440b99cd…`（非 rc45 原版 `502c3fdd…`）；NEEDED（libssl/libcrypto 1.0.0、libc、libgcc_s、ld-linux）全在；最高 GLIBC 2.22 < 2.25 |
| pns 其余内容未动 | 与 rc45 的 diff 只有：LD_PRELOAD 行（processed-mic-tap.so→libvpm-tap.so）、STOP=05、`-r opus32` 保留（刻意）、model 表加 OH2P、删 1 行 lx06-baked 注释 |
| wake-stack.json | `files` 66 条：0 缺失、0 SHA 不符；rc45 多出的 2 条是 `etc/init.d/lx06-native-audio` 与 `usr/lib/lx06/xiaoai/processed-mic-tap.so`（刻意排除）；OH2P 无多余条目 |
| mico_aivs_lab 探针 | init 与 rc45 逐字节一致；3 个 LD_PRELOAD.so MD5 一致 |
| init 服务 | lx06xiaoai、lx06-portwatch、lx06-watchdog、lx06officialrouter 与 rc45 逐字节一致；rc.d S54/S55/S62/S65/S70/S84 全在（S71 缺失见 #2） |
| 语音脚本 | session-run MD5 一致；ZIP 内 8 个脚本都在；xz/doubao 均含 `# LX06-OFFICIALWAKEUP: on`、CLIENT_SHA、lx06-model-tool 调用 |
| 音频 | ww-record.sh:104 `arecord -D micboost`；asound.conf 含 micboost（route 30x）；录音仍走 arecord（正确：tap 只供唤醒/会话流，不供录音） |
| Router | official-router strings 含 `/data/wakeword/official_bind` 与 `/tmp/lx06-native-wake` |
| Keeper/watchdog | lx06-keeper、lx06-watchdog.sh MD5 与 rc45 一致 |
| 唤醒引擎 | wakeword_template、kws-supervisor MD5 与 rc45 一致 |
| gid | 全树 gid ≠ 0:0 的文件 0 个（§12 的 chown 修复保持住了） |

---

## 4. 全树 MD5 diff（rc45 vs 新 clean-rootfs）

- rc45：1,447 文件；OH2P：1,414 文件（仅计常规文件；上轮 2129/2088 是含目录与软链的计数，口径不同，结论一致）。
- 仅 rc45 有：131 个——全是 LX06 硬件（nxp/mrvl WiFi 固件、内核模块、DNN 模型、DLNA、mico.l06a 配置、sound-vendor）；其中 lx06/ 相关仅 3 个：`etc/init.d/lx06-native-audio`（刻意排除）、`etc/init.d/xiaoai-recovery`（见 #2）、`usr/lib/lx06/xiaoai/processed-mic-tap.so`（LX06-only，刻意排除）。
- 仅 OH2P 有：98 个——全是 OH2P 硬件（seekwave 固件、VPM kws 模型、alsa-lib）；其中 lx06/ 相关仅 2 个：`lx06-ssh-seq`（SSH 烘焙标记）、`usr/lib/lx06/xiaoai/libvpm-tap.so`（本次新增，预期）。
- `/usr/lib/lx06/` 内内容 diff：除已知 6 处（wake-stack.json、watch-ww.sh、ww-record.sh、web/index.html、processed-mic-read、libvpm-tap.so）外，仅 rc45 有 processed-mic-tap.so，无其他差异。

---

## 5. build-clean-rootfs.py 断言检查

| 项 | 是否进脚本 + 断言 |
|---|---|
| libvpm-tap.so（4p） | 是：vendored 存在 + SHA256 断言、拷后 SHA 断言、pns LD_PRELOAD 行断言（恰好 1 处） |
| /bin/wakeup.sh（4m） | 是：源 MD5 `fb63067a` 断言、拷后 MD5 断言 |
| 7 个助手二进制（4n） | 是：逐个 SHA256 断言 |
| 放宽 webd（4o） | 是：vendored `lx06webd-oh2p-new` 存在 + SHA256 `440b99cd…` 断言 |
| processed-mic-read 真正版 | **否——脚本里没有该项（垫片是当初手工留的，从未写进脚本）；#1 的修复须同时补进脚本** |
| xiaoai-recovery init + S71 | **否——脚本里没有该项；#2 的修复须同时补进脚本** |

---

## 6. 外观级观察（低，不影响运行，与上轮一致，无变化）

| # | 项 | 说明 |
|---|---|---|
| O1 | `etc/rc.local` 缺 DB-C 注释块 | 功能相同（no-op），只差注释 |
| O2 | `etc/asound.conf` mode 644 vs 664 | 不在 safe_file 清单，ALSA 读取不受影响 |
| O3 | `usr/lib/lx06/web/index.html` mode 755 vs 644 | webd 只读内容，执行位无意义 |
| O4 | `bin/shut_led` 是实体文件而非 symlink | 与 show_led 同内容，调用效果一致 |

## 7. 刻意偏差（不报）

pns 保留 `-r opus32`；lx06-native-audio（S84）不加；preflight `--check` 在 OH2P 上注定失败走 bridge 兜底；processed-mic-tap.so、libxaudio_engine.so 不装（LX06-only）；micocfg*、boardupgrade.sh、flash.sh、ota、show_led 等设备专属文件与 rc45 不同属预期；lx06-model-asr、lx06-dialog-light 两边都无运行时调用方（闲置工具，文件在且一致即正确）。

---

## 8. 交付结论

**不能直接把当前版交给用户测“tap 修好了录音词唤醒”。** 分两项说：

- **官方绑定：可以测。** tap 的绑定事件发射验证正确（格式、校验、开关、原子写、原回调优先全与 DB-C 源码对得上），pns 只给 mipns 加了 LD_PRELOAD，wakeup.sh 与 webd 都对。升级后喊“小爱同学”，绑定脚本应拉起。
- **录音词唤醒改善：不能测——会落空。** #1：processed-mic-read 仍是 arecord 垫片，tap 音频无人消费，匹配器吃的还是裸音频。§15 验证项 2 用这版测必定看不到改善。

**建议**：补 #1（换真正版 processed-mic-read + 进脚本断言）与 #2（补 xiaoai-recovery init + S71 + 进脚本断言），重打 OTA 后再交用户一次测完。若求稳，分两步：先发当前版只验官方绑定与 tap 发包日志（`LX06_VPM_TAP_DEBUG=1`），确认 tap 在发 asr 帧后再发第二版 OTA 换 processed-mic-read、验录音词唤醒。无论哪种，#1 与 #2 都须进 `build-clean-rootfs.py` 断言，否则下次重建又丢。

---

**核对人注**：本次是 tap 编进固件后的最终核对。上轮的 #1（绑定事件无人写）已由 tap 补上且验证正确；但核对发现 tap 只接了“生产方”，没接“消费方”——processed-mic-read 仍是垫片。这正是上轮报告里点出的错误模式（文件在 ≠ 接线对），换了个位置又出现一次。另：xiaoai-recovery 的 init 缺失是上轮 12 条链没覆盖到的服务（只核了 4 个 lx06 init + pns + mico），本次按“所有文件、资源”全量扫才扫出来。
