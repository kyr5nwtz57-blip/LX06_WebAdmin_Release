# OH2P 固件干净重拼 — 来源与核对报告

日期：2026-11-28。分支：`librevox-oh2p-installer`（commit `1a37502`）。
交付：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`

## 结论（3 行）

- 不再用移植者的预制 `official-ssh` rootfs。已从**官方 OH2P 1.58.6 底包 + DB-C rc45** 干净重拼，每块都知道是谁的。
- 重拼的 `root.squashfs` 34,369,536 B（32.77 MB），< 40 MB system0；SSH 烘焙与 init-apps 追加均已实测通过。
- 安装器（同 exe、同 UI、同流程）+ 干净固件已打成 ZIP；未在真机上刷过，须在 Windows 与真机上验证。

## 1. 来源

| 层 | 来源 | 证据 |
|---|---|---|
| 底包 | 小米官方 OH2P 1.58.6 rootfs（idootop/open-xiaoai release） | SHA256 `c33dfc21a2a3093b6c4e41f3bf0738e1ff21daf59bbccc5203863bdb62dfa493`，与 `firmware/official/root.squashfs` 一致 |
| 叠加 | DB-C `LX06_WebAdmin_Release` rc45（`~/workspace/ota/lx06rc45-rootfs/`） | 74 个文件与 rc45 **逐字节相同**（SHA256 核对，见 §3）；其余为官方底包原样 |
| UI | LibreVox OH2P Web88 页（我们自己的，`librevox-oh2p-page.html`） | SHA256 前 16 位 `ad7fb10eee8e1bd0`，20 处 LibreVox |
| 适配 | LibreVox OH2P 适配（见 §2，脚本 `build-clean-rootfs.py`） | 每处改动都有注释与来源说明 |

重拼脚本：`~/workspace/ota/oh2p-installer/clean-rebuild/build-clean-rootfs.py`
（底包复制 → 叠加 74 个 rc45 文件 → 加入 rc45 `xiaoai/` → 适配替换 → 打补丁 → 重建 squashfs；全程可复现）

## 2. OH2P 适配（只做最小改动）

| 改动 | 做法 | 说明 |
|---|---|---|
| `ww-record.sh` 音频源改 arecord | 作者版为底，录音段重排：提示音播完后再建管道、起 `wakeword_template capture`、起 `arecord -D Capture -f S16_LE -r 16000 -c 1 -t raw`；提示音改 `-D default` | LX06 靠 processed-mic tap（libxaudio），OH2P 没有；先播完提示音再录音，提示音不会进样本 |
| `watch-ww.sh` 强制 framed | 用作者版精简（去 attest/paired/epoch 死代码）+ `capture=--kws-framed` | 作者唤醒引擎，跑在 OH2P 的 arecord 读数上 |
| `processed-mic-read` | 换成 arecord 垫片（265 B 脚本，`--ready-file` 兼容作者 CLI，其余参数忽略） | 作者原版是 tap 订阅二进制，无 tap 时出不来声音；垫片是 drop-in |
| `processed-mic-tap.so` | **删除** | LX06 专属（包 `libxaudio_engine.so` 的 `xaudio_wrapper_dnn`），OH2P 没有对应函数 |
| `pns` tap 挂钩 | **不移植** | 同上；OH2P 官方引擎走 libvpm，`pns` 保持原厂 |
| 小智客户端 / `ww-daemon.sh` / `pinyin-hex.tsv` | **不放** | 唤醒走作者引擎，不走小智 |
| OTA 禁用 | `bin/ota` 的 `download_upgrade()` 与 `upgrade()` 开头加 `return 1`；`bin/flash.sh` 的 `upgrade_param_check()` 开头加 `return 1`（作者 rc45 同款做法） | 与移植者那版逐字节相同（SHA 核对见 §3），属作者方法 |
| `etc/init.d/boot` | 插入作者 oneclick hook（去 LX06 deep-wipe 段）：播种 `/data/init.sh`、有 SSH 配置时跑 `ssh.sh`、跑 `log-seed.sh` | deep-wipe 是 LX06 NAND（mtd6/ubifs）专属，不移植 |
| `etc/init.d/wireless` | 插入作者两处：`config_clean_nosound()` 开头的 ssh-reset-hook；`ota()` 里的 `download_fail`/`exit 3` | 移植者只做了后一处；前一处（重配网时 SSH 回退默认配置）一并按作者做法补上 |
| `etc/pam.d/common-auth` | 直接用 rc45 版（禁用 `libmico-pam.so`、启用 `pam_unix.so`，open-xiaoai 02-login 做法） | OH2P 官方与 LX06 官方此文件逐字节相同，所以 rc45 版直接适用 |
| `etc/inittab` | **保持官方原样，不改** | 移植者把它改成串口直进 root shell（免登录），属调试后门，不带入 |
| `lx06-firmware-version` | 写 `1.0.0`（LibreVox 版号，与 LX06 同版） | — |
| `lx06-init.d` | **不预置空目录** | 作者 rc45 与官方底包都没有它；不预置后，安装器烘焙 init-apps 时不再出现 `_1` 重命名，init-apps 功能恢复正常（实测见 §4） |

**没移植的作者件**（LX06 专属，与 OH2P 无关）：native-audio、portwatch、watchdog、officialrouter、lx06xiaoai（S54）、xiaoai-recovery、lx06-model-*、lx06-dialogued。OH2P 的小爱走原厂 mipns 独立工作，不需要这些桥接。

## 3. 关键文件 SHA 核对（前 16 位）

| 组件 | clean | rc45 | OH2P 官方 | 移植者 | 来源 |
|---|---|---|---|---|---|
| Web88 页（LibreVox OH2P） | ad7fb10eee8e1bd0 | 6910012dace5c2f2 | – | 6910012dace5c2f2 | LibreVox（我们） |
| webd | 502c3fdd3132f3e9 | 502c3fdd3132f3e9 | – | 502c3fdd3132f3e9 | rc45 |
| keeper | c2c96279bab5ccd6 | c2c96279bab5ccd6 | – | c2c96279bab5ccd6 | rc45 |
| keeper health | fe7615884a7448d4 | fe7615884a7448d4 | – | fe7615884a7448d4 | rc45 |
| lx06-db | 0d1f33dc853035ac | 0d1f33dc853035ac | – | 0d1f33dc853035ac | rc45 |
| wake template | f4c568967f8296c6 | f4c568967f8296c6 | – | f4c568967f8296c6 | rc45 |
| kws-supervisor | 51666d9ad36de8f9 | 51666d9ad36de8f9 | – | 51666d9ad36de8f9 | rc45 |
| wake cloud asr | 0e6cc90195914759 | 0e6cc90195914759 | – | 0e6cc90195914759 | rc45 |
| watch-ww.sh（framed 精简） | 391cb8ed1deccac2 | 6d37e09a6c5dbae8 | – | 6d37e09a6c5dbae8 | LibreVox（源自 rc45） |
| ww-record.sh（arecord） | 0f661849aa97c779 | 4cc2013205ce07cc | – | 88745d4c3013dcae | LibreVox（源自 rc45） |
| ww-train.sh | 5481f97218d00469 | 5481f97218d00469 | – | 5481f97218d00469 | rc45 |
| S62 lx06wakeword | 37c1a7164423f647 | 37c1a7164423f647 | – | a51f0310fb942d7b | rc45 |
| wake-stack.json | 0c69f7f3d5f2a621 | 0c69f7f3d5f2a621 | – | b153c6bd643880cc | rc45 |
| session-run（静态） | b4402c485c215a45 | b4402c485c215a45 | – | –（移植者没有） | rc45 |
| official-router（静态） | 98bdd5591b028bce | 98bdd5591b028bce | – | –（移植者没有） | rc45 |
| processed-mic-read（arecord 垫片） | 40c993e0ccd2dfa8 | f2a48be4caee7941 | – | –（移植者没有） | LibreVox（垫片） |
| script-settings | 2cde3f033f6a9bd4 | 2cde3f033f6a9bd4 | – | 2cde3f033f6a9bd4 | rc45 |
| init-launch.sh | ad34a53ed7c614ae | ad34a53ed7c614ae | – | ad34a53ed7c614ae | rc45 |
| ssh.sh | 4ac516932ab1b01b | 4ac516932ab1b01b | – | 4ac516932ab1b01b | rc45 |
| lx06-ssh-default.conf | 81c5f34a1703bb3e | 81c5f34a1703bb3e | – | 6e1a177c9a9a4616 | rc45 |
| common-auth（pam_unix） | 940b1d73b4d7d193 | 940b1d73b4d7d193 | 5cd676afe52a923f | b17bc1da0fec6471 | rc45 |
| dropbear | 8d35788f8761c649 | 8d35788f8761c649 | 5b45a3321244a1df | 8d35788f8761c649 | rc45 |
| boot（已打补丁） | bc6c425c9a17b270 | 397dcf8cc74de32b | ae2ee0ac1b41cdbc | 519885ede1d8c8f7 | OH2P 官方 + 作者 hook |
| wireless（已打补丁） | f0deae44ba0c79d9 | 4f47026ab972bfb4 | 972e152fb2d9cc5e | efb8afd55b430c16 | OH2P 官方 + 作者 hook |
| bin/ota（已禁用） | e18a7870ceb7132f | fd5ae41cf5522c26 | 7d4faa9b395b060e | e18a7870ceb7132f | OH2P 官方 + 作者禁用 |
| bin/flash.sh（已禁用） | 15b5d895819c8d84 | dfc836d7826c7deb | 1b084357ba349b38 | 15b5d895819c8d84 | OH2P 官方 + 作者禁用 |
| inittab | aa5a11ec3cec7942 | aa5a11ec3cec7942 | aa5a11ec3cec7942 | ed6e06d71332c0af | OH2P 官方（未改） |
| arecord | 7cf97e99851dca8e | 7cf97e99851dca8e | 7cf97e99851dca8e | 7cf97e99851dca8e | OH2P 官方（未改） |
| mipns-xiaomi | 6d10333a54bf16fe | 45d5f4d42da1b701 | 6d10333a54bf16fe | 6d10333a54bf16fe | OH2P 官方（未改） |

注：`bin/ota` 与 `bin/flash.sh` 的 clean 版与移植者版逐字节相同——说明移植者这两处用的也是作者的禁用做法，不是他自己写的。`mipns-xiaomi` clean 版与 OH2P 官方相同、与 rc45 不同——LX06 的官方引擎与 OH2P 的不是同一个二进制，我们保留了 OH2P 原厂的。

## 4. 移植者 rootfs 里到底装了什么（逐项 diff：移植者 vs 干净重拼）

移植者相对官方底包的改动共 94 个文件：74 个与 rc45 逐字节相同（干净），20 个是他自己的胶水。

**他自己的胶水（20 个），分类如下：**

| 文件 | 他改了什么 | 干净重拼怎么处理 |
|---|---|---|
| `usr/lib/lx06/wakeword/ww-daemon.sh` | 小智唤醒守护进程（rc45 里没有，是他加的） | **不放**（唤醒走作者引擎） |
| `usr/lib/lx06/wakeword/pinyin-hex.tsv` | 小智 KWS 拼音词表（rc45 里没有） | **不放** |
| `etc/init.d/lx06wakeword`（S62） | 改成跑小智 `ww-daemon.sh` | 用 rc45 原版（跑作者 `watch-ww.sh`） |
| `usr/lib/lx06/wakeword/ww-record.sh` | 音频源改 arecord（与我们的做法同思路，不同实现） | 我们自己按作者版重写了一份 arecord 版 |
| `usr/lib/lx06/wakeword/watch-ww.sh` | 用作者完整版（未精简、未强制 framed） | 用精简 + 强制 framed 版 |
| `usr/lib/lx06/wake-stack.json` | 改过（内容与 rc45 不同，疑似指向小智） | 用 rc45 原版 |
| `lx06-ssh-default.conf` | 改过（默认 SSH 配置与作者不同） | 用 rc45 原版 |
| `lx06-firmware-version` | 写了他自己的版本号 | 写 `1.0.0` |
| `lx06-ssh-seq` | 内容 `0`（与 rc45 无此文件） | 同样写 `0`（计数器初值） |
| `etc/init.d/wireless` | 只加了 `ota()` 的 `download_fail`/`exit 3`，没加 ssh-reset-hook | 两处都按作者做法加 |
| `etc/init.d/boot` | 作者 hook 的 OH2P 版（无 deep-wipe，正确） | 同款 hook，换 LibreVox 注释头 |
| `bin/ota`、`bin/flash.sh` | 作者禁用做法（与 clean 版逐字节相同） | 同款 |
| `etc/pam.d/common-auth` | 作者做法（去 `libmico-pam`、开 `pam_unix`），缺作者的注释头 | 用 rc45 原版（含注释头） |
| `etc/inittab` | 串口改成直进 root shell（`ash --login`，免登录） | **不带入**，保持官方原样 |
| `etc/init.d/wireless.orig` | 备份的是 OH2P 官方 wireless（正确） | 同样备份 OH2P 官方 wireless |
| `lx06-init.d/`（空目录） | 预置了一个空目录 | **不预置**（作者与官方都没有；不预置后 init-apps 烘焙不再重命名） |
| rc.d 的 K/S 链接 | 跟随上述 init.d 文件 | 跟随 clean 版的 init.d 文件 |

**他没放的东西（clean 版补上了）：**整个 `usr/lib/lx06/xiaoai/` 目录（12 个文件：`session-run`、`official-router`、`xiaoai-audio`、`xiaoai-ctl`、`lx06-listen-window` 等静态二进制 + 脚本）。他是把会话工具放在 `/data` 覆盖层里；clean 版直接放进固件，作者原版语音脚本（`XA=/usr/lib/lx06/xiaoai`）无需改动即可用。

**他放了但 clean 版没放的：**`ww-daemon.sh`、`pinyin-hex.tsv`（小智）、空 `lx06-init.d/` 目录。

## 5. 验证结果

- **固件镜像**：squashfs 4.0，xz，块 131072，34,369,536 B（32.77 MB）< 40 MB system0，余 7.57 MB；SHA256 `b3a1246fe3dc43cde648e0dbb17ab27bae9d100da960ee972cffd7cf71bbf492`。
- **文件清单**：与官方底包比对，新增 25 项、修改 18 项、删除 0 项，全部是预期内的作者叠加 + 适配；与移植者版比对，差异只在 §4 列出的项目。
- **关键文件**：Web88 页含 20 处 LibreVox；`lx06-firmware-version` 为 `1.0.0`；无 tap `.so`、无 `ww-daemon.sh`、无拼音表；`processed-mic-read` 是 arecord 垫片；`ww-record.sh` 含 `arecord -D Capture` 且 `sh -n` 通过。
- **SSH 烘焙实测**：在新镜像上追加 `/lx06-ssh.conf`，追加后镜像仍有效（magic 正常），文件已进镜像。安装器刷机时的烘焙步骤可走通。
- **init-apps 实测**：在新镜像上追加 `/lx06-init.d/99-test.sh`，结果为 `/lx06-init.d/99-test.sh`（不是 `_1`）。此前在移植者镜像上的限制已消除——原因是移植者镜像预置了空 `/lx06-init.d/`，干净重拼的底包没有。
- **安装器预检**：`oh2p-official` 与 `oh2p-official-ssh` 的 SHA256 均与 `SHA256SUMS.txt` 一致（手动核对，3 字段 LX04 格式）。
- **安装器**：`go vet` 通过；exe 内含 OH2P 包 ID 与 LibreVox 标题；jsdom 检查 4 张固件卡片通过。
- **注意**：工厂 `bin/ota` 本身通不过本机 `sh -n`（dash）——这是原厂脚本针对 busybox ash 的写法，不是补丁引入的；补丁前后报错位置相同（仅偏移 6 行），补丁本身只加了 `logger`+`return 1` 两行，已用 diff 核对“只加行、不删改行”。

## 6. 交付物

- **安装包**：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`，74 个文件，78,294,331 B，SHA256 `8c660d4d3033b0faebfbbbe587ea601a8137997b95904e262067fa9ace6150cc`，`testzip` 通过。
  - 含：`LX06Installer.exe` + `elevhelper.exe`（新编，OH2P 四包）、`oh2p-official/` + `oh2p-official-ssh/`（干净重拼固件）、`flash-tool/` + `tools/mksquashfs.exe` + `init-apps/README.txt`（与 LX06 包同款，型号无关）、`脚本/`（8 个作者原版语音脚本，`XA=/usr/lib/lx06/xiaoai`，未改动）、新写的 OH2P `README.txt`。
  - 不含：LX06 的 `DATA说明.md`、LX06 手册 PDF、移植者的 .NET 安装器与 Web88 页。
- **代码**：`~/workspace/ota/repo`，分支 `librevox-oh2p-installer`，commit `1a37502`（5 个文件：`app.go`、`flash.go`、`flash_bake.go`、`main.go`、`web/index.html`）。未 push。
- **重拼脚本与审计数据**：`~/workspace/ota/oh2p-installer/clean-rebuild/`（`build-clean-rootfs.py`、`porter-provenance.json`、`author-delta.txt`、`porter-delta.txt`、`clean-vs-official.txt`、`clean-vs-porter.txt`）。

## 7. 仍未在真机上验证（须 chong / 真机确认）

- exe 在 Windows 上实际运行、`/api/status` 列出 OH2P 四包、刷机全流程（identify → 烘焙 → 写 system0 → reset）。
- 新固件在真 OH2P 上启动：Web88 打开、SSH 登录、录唤醒词（arecord 路）、唤醒、豆包/小智真实对话。
- 云端 ASR 校准路径（`wake_cloud_asr` 等插件）在 OH2P 上的表现；`session-run` 作者二进制在 OH2P 上的长期稳定性。
- 串口 inittab 保持官方原样：串口登录仍需 root 密码（与 SSH 密码一致，来自烘焙的 `/lx06-ssh.conf`）。

## 8. 补丁 2026-11-28：补 7 个 DB-C 助手二进制 + Web88 唤醒词逻辑回 LX06

**问题（真机确认）**：chong 刷了 §6 的包、进了 Web88，所有语音脚本配置检查都返回代码 1、页面只显示“代码 1”不给输入框。根因：干净重拼时按移植者文件清单只叠了 74 个文件，移植者那份里就没有这 7 个 DB-C 助手二进制，脚本读配置都要调它们（`lx06-model-tool` 做 JSON 配置解析，所有脚本都调），缺了就返回 1。`script-settings show` 本身能跑、脚本进程也在，但 `--web-action load/bind` 一调 `lx06-model-tool` 就报 not found、返回 1。

**补的 7 个文件**（全部从 `~/workspace/ota/lx06rc45-rootfs` 逐字节复制，SHA256 与 rc45 一致，权限 0755）：

| 文件 | 大小 | SHA256 |
|---|---|---|
| `usr/bin/lx06-model-tool` | 67,004 | `67da70f9d6187ed46494e2aadd63cda7408f206a82d086922986d4ecbe39f291` |
| `usr/bin/lx06-model-audio` | 67,012 | `c2ce923bd5e92d237c83061d904cae6b93d0e5bcf8e686b6c7faa1cbe579e628` |
| `usr/bin/lx06-model-voice` | 67,044 | `ab9eb0dc292537f54baf3b8b00141beade168d9b081d5fcc79307b9ec5520d3a` |
| `usr/bin/lx06-dialogued` | 391,472 | `d3b33fa041938628357f7d224d1d53ff6d9846beabf6cdba6c329a82e2e2090a` |
| `usr/bin/lx06-dialog-light` | 398,576 | `d3756bcc74ffdd8acdb3d8b27c8656f96d97b5950ad3d7af029ac898c6d13899` |
| `usr/bin/lx06-model-asr` | 67,004 | `bd30252b7d1e570d735192418490af466eea862f06a2676c3422f4bd504884f7` |
| `usr/sbin/lx06-native-audio-supervisor` | 67,016 | `799a0bf93f584c36e8169dd1eeea2ef15aca74d18fdcef8c026efc5737863061` |

`usr/bin/lx06-model-http` 脚本有引用，但 rc45 里本身就没有，**故意不补**。

**Web88 页唤醒词逻辑回 LX06**（`librevox-oh2p-page.html`，SHA256 `ef03eea7f98325ad281e4954267a4ddbfd16da1170f04400fe8fc479558b9319`）：OH2P 页之前用的是移植者那套文字词逻辑（打字输入、无需录音），与固件用的作者引擎（录 3–5 条）不一致。改回 LX06 版：第四步“录制唤醒词 / 对着音箱清楚地说 3–5 遍”、状态“请录音 3–5 条”、默认链接“使用官方小爱”、状态“本地唤醒暂不可用 / 监听中”、提示“安静时说一遍，录 3–5 条”、启用须已录音的检查、反馈“已添加……”+ 自动展开该行。改完与 LX06 现网页（192.168.1.5:88）diff，只剩 5 处品牌/按钮差异：标题“LibreVox · OH2P”、登录提示含 OH2P、升级标题“OH2P 固件升级”、“设备型号 OH2P”行、“小智配置”按钮（:8888）及配套 JS。重启按钮文案同步回 LX06 的“重启小爱”。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，xz，块 131072，always-use-fragments），34,832,384 B（33.22 MB）< 40 MB system0；SHA256 `20262539dd71b484b5bed42a489b71f7644a41f1741cee386b61232d662e6191`；`SHA256SUMS.txt` 已同步更新。`oh2p-official`（非 SSH）未动。安装器 Go 源码未动（纯固件修复），exe 未重编。

**验证**：新镜像 unsquashfs 抽查——7 个二进制全在、SHA256 与 rc45 一致、权限 0755；Web88 页与修复后的页面文件逐字节一致；`lx06-model-http` 确认不在镜像内。新 ZIP 74 文件、`testzip` 通过，其余 72 个文件与上一版逐字节一致（只换了 `oh2p-official-ssh/root.squashfs` + `SHA256SUMS.txt`）。

**新安装包**：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`，78,758,371 B，SHA256 `b95e60068114f268e0468d9224a3b5ec988c0430c3ba63cdbf6a2762edc96f17`，MD5 `b6870f26e79b32ba022dd9bbc5eab436`。已替换上传到 Drive 同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip），Drive 端大小与 MD5 已核对一致。上一版 ZIP 备份在 `~/workspace/ota/LibreVox-1.0.0-OH2PInstaller-2026-11-28-1616.zip`（SHA256 `42609a2c58efd7cfe9f4b51cb700c0ce7adc54404011baf83c74cb45dec422f8`）。

**仍待真机验证**：重刷后脚本配置是否正常加载（不再代码 1）、小智配对、录唤醒词与真实对话。

## 9. 补丁 2026-11-28：OH2P 录音软件增益（arecord 桥）

**问题（真机确认）**：重刷修复版后脚本配置页正常（chong 17:55 确认），但 Web88 录唤醒词失败——“未检测到有效语音，请在提示音后说出唤醒词”，已录 0 条。根因：arecord 读的是没过 VPM 的裸麦，电平只有 ±1–8（噪声底），`wakeword_template capture` 的有效语音校验过不了。麦硬件是好的（官方小爱唤醒正常）；PDM Gain=0 是误导（调到 49 也只升到 ~26），VPM 不靠这个混音控制。

**修法（ALSA route 固定增益，30 倍）**：`etc/asound.conf` 末尾加 `pcm.micboost { type route; slave.pcm "Capture"; ttable.0.0 30.0 }`；`usr/lib/lx06/wakeword/ww-record.sh` 第 104 行与 `usr/lib/lx06/xiaoai/processed-mic-read` 的 `arecord -D Capture` 改为 `-D micboost`。三条录音/检测/会话路径（录音、watch-ww.sh 检测、语音客户端）都走 processed-mic-read/ww-record.sh，全部吃到增益。`build-clean-rootfs.py` 已同步更新（4c1、4i、step 5），下次重建不会丢。

**为什么不用 softvol**：softvol 控制初始值是 0dB（实测：min -10/max 40 时录出来与基线完全相同，peak 1375/RMS 229 不变）；min_dB 必须为负，固定 40dB 的 softvol 直接报错（`min_dB must be a negative value`）。ALSA_CONFIG_PATH 换配置也行不通（dsnoop 的 hw:0,3 报 Unknown slave PCM）；用 `HOME=/tmp` + `/tmp/.asoundrc` 才测通。route/ttable 是固定增益、无控制、最可靠。

**为什么是 30 倍不是 40 倍**：40dB（100x）实测在响亮提示音上削波 13.2%（peak 顶满 32768）；30x（+29.5dB）只削 0.1%，RMS 229 → 6882（正好 30 倍）。任务说的“约 40dB”是粗估，实测 30x 已够且更干净。

**真机验证（2026-11-28 18:2x，192.168.1.6，提示音 ww-prompt.mp3 作语音源，播放音量 -20dB 模拟人声）**：

| 测试 | 结果 |
|---|---|
| 响亮提示音，基线 Capture | peak 1375，RMS 229，capture RC=0（够响，能过） |
| 响亮提示音，micboost 30x | peak 32768，RMS 6882，削波 0.1% |
| 安静提示音（-20dB），基线 Capture | capture RC=3，无 wav——**复现 chong 的“未检测到有效语音”** |
| 安静提示音（-20dB），micboost 30x | capture RC=0，wav 80,044 B，quality RC=0——**通过** |

播放音量（mysoftvol）测试后已恢复 180,180。最终确认仍需 chong 在真机上录一个真实唤醒词。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，xz，块 131072，always-use-fragments），34,832,384 B（33.22 MB）< 40 MB system0；SHA256 `9c02f7975e580a73b60a0ba9835e8f271cab05d92ee8674d7eea4ee9abdd7551`；`SHA256SUMS.txt` 已同步更新。`oh2p-official`（非 SSH）未动。安装器 Go 源码未动（纯固件修复），exe 未重编。

**验证**：新镜像 unsquashfs 后与旧镜像 diff——只差 3 个文件（etc/asound.conf、ww-record.sh、processed-mic-read），inode 数同为 2195；7 个二进制全在；ww-record.sh 与 shim 的 `sh -n` 通过；新 ZIP 74 文件、`testzip` 通过，其余 72 个文件与上一版逐字节一致（只换了 `oh2p-official-ssh/root.squashfs` + `SHA256SUMS.txt`）。

**新安装包**：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`，78,758,681 B，SHA256 `0ea182b74ca7dc6ef87775a1d3eea09b06c5292414881cc47ba1a774dcfeecbf`。**尚未上传 Drive，等确认。**上一版 ZIP（17:09 修复版）备份在 `~/workspace/ota/LibreVox-1.0.0-OH2PInstaller-2026-11-28-1709.zip`（78,758,371 B，SHA256 `b95e60068114f268e0468d9224a3b5ec988c0430c3ba63cdbf6a2762edc96f17`，即 Drive 上当前那版）。

**仍待真机验证**：重刷后 chong 录一个真实唤醒词（3–5 条）→ 唤醒 → 小智/豆包真实对话。

## 10. 补丁 2026-11-28：webd 放宽型号（OTA 门）+ 安装器命名统一（最终交付）

**背景（chong 18:42 定选 A）**：OH2P.ota 包已打好并校验通过，但设备端 webd 的 `ota-verify.c` `ota_parse` 硬性要求 model=LX06，现有固件连 verify-only 都会拒掉。选 A：webd 放宽接受 OH2P，再烧录一次（最后一次），之后全走 OTA。B（把包型号改回 LX06）不选，有传错到真 LX06 变砖的隐患。同时最终 OH2P 安装包的全部文案/命名按最终交付标准改好（16:19 清单），避免双型号内容混淆。

**webd 放宽型号**：`kws/lx06-installer/hooks/upgrade/ota-verify.c` 第 83 行，`if (strcmp(eq, "LX06"))` → `if (strcmp(eq, "LX06") && strcmp(eq, "OH2P"))`，仅此一行，LX06 保留。核实 webd 唯一的型号门就是 `ota_parse`（`ota-policy.h` 的 `unsupported_model` 无任何文件 include，不生效）。交叉编译 ARM webd（gcc-arm-linux-gnueabihf 13.3.0，OpenSSL 1.0.2u 头 + 设备 libssl/libcrypto.so.1.0.0，sysroot 库从 stage rootfs 提取），产物 ARM 32-bit PIE，NEEDED 与 rc45 原版一致，最高 GLIBC 需求 2.22（设备 2.25 可用）。新 webd SHA256 `440b99cdb3af4c50a930c803f9c0107bdf93a7c340d1d4f62d043459ef9bad01`（464,800 B），旧 `502c3fdd…`（460,744 B）。`usr/lib/lx06/wake-stack.json` 的 webd SHA 已同步（旧条目本来就是错的，记的是 `af43e42b…`，与镜像里实际的 rc45 webd 对不上）。commit `d719842`（librevox-oh2p-installer）。

**型号检查验证（双向对照）**：同源码编的主机版校验器，新逻辑验 OH2P.ota（model=OH2P）通过 rc=0，旧逻辑拒绝 rc=1；用新 rootfs + OH2P 内核打测试包，新逻辑 rc=0、旧逻辑 rc=1。

**安装器命名统一**（commit `8b240e5`，librevox-oh2p-installer，5 文件 14 行）：启动日志 `LX06 一键刷机工具启动` → `LibreVox 一键刷机工具启动`；临时目录 `LX06Installer` → `LibreVoxInstaller`（main.go:51, :53）；flash_bake.go:112, :148 烘焙注释 → `LibreVoxInstaller`；webview_windows.go:110 → `LibreVoxInstaller.exe`；LX06 卡片名 `官方固件` / `官方固件 + SSH` → `LX06 官方固件` / `LX06 官方固件 + SSH`（Go 规格 + web 静态卡 + firmwareNames 映射，与 OH2P 卡对齐）；SSH 默认 pkgID `official-ssh` → `oh2p-official-ssh`（app.go:519）；sshModalPkg 初值 → `oh2p-official-ssh`，弹窗标题 fallback → `OH2P 官方固件 + SSH`。新 exe `LibreVoxInstaller.exe`（7,808,000 B，SHA256 `8c1d669c7a80ba9dea6e632d61f74f764d9a482e9de5e42bb61c912b2a7f6307`）。未动：`init_provision.go:92` 与 `ssh_provision.go:57` 的“LX06 一键刷机工具生成”（烘焙进设备文件的头注释，清单未列）；README/BUILD.md 等文档里的旧名（上游文档/历史发布说明）。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建，33,808,384 B（32.24 MB）< 40 MB，SHA256 `1301feeef760076d1e8ec539543d1fc7581d68a36d67a7cb7f941e0752283826`；`SHA256SUMS.txt` 已同步。比旧版小约 1MB（新版按 BUILD.md 用了 `-no-xattrs`，旧镜像存了 1 组 xattr；内容 diff 为零）。**注意**：mksquashfs 默认是追加模式，重打务必加 `-noappend`，否则新树以 `*_1` 后缀追加、镜像膨胀（首次重打曾出 4389 inode，已删了重打，最终 2195 inode / 233 fragments，与旧版结构一致）。

**新安装包**：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`，77,733,284 B，SHA256 `37b1c75a6a3c372211872d832c2b0fc7849ec3c186863baf8c2d3999a6a022f9`，MD5 `5d37e89d1b21cf16541ce034014e4d50`。74 文件，`testzip` 通过；除 5 处改动（LibreVoxInstaller.exe、新 root.squashfs、新 SHA256SUMS.txt、README.txt、SOURCE.txt）外其余文件与上一版逐字节一致。README.txt 的“运行 LX06Installer.exe”→“运行 LibreVoxInstaller.exe”；SOURCE.txt 补 micboost 与 webd OTA 说明。**尚未上传 Drive，等确认。**上一版 ZIP（18:27 增益版）备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-1827.zip`（78,758,681 B）。

**OH2P.ota 同步重打**：`LibreVox-1.0.0-OH2P.lx06ota` 用新 rootfs + OH2P 内核重打，40,103,936 B，SHA256 `548d814d80563394f8ca180561e13afbe30a453c1d4c7ce3c1426bfa1d64d241`，verify 通过（model=OH2P，rootfs SHA `1301feee…`）。旧版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-1038.lx06ota`（41,127,936 B，SHA256 `260fcd39…`）。

**验证**：jsdom 安装器页 14/14 全过（含新增 3 项命名断言：LX06 静态卡片标题带型号前缀、sshModalPkg 默认 oh2p-official-ssh、页面无 LX06Installer）；新 rootfs unsquashfs 核对 webd SHA `440b99cd…`、含 `OH2P` 字符串、wake-stack.json 已同步；micboost、7 个二进制、ww-record.sh 的 `-D micboost` 都在；8 个脚本 `sh -n` 通过。**仍待真机验证**：重刷后新 webd 是否正常启动、OTA verify-only 是否通过、录真实唤醒词→唤醒→对话。

## 11. 补丁 2026-11-28：mico_aivs_lab 控制-ASR 探针 + 唤醒链路完整核对

**问题（真机确认）**：录音本身已通（增益修复生效），但录后显示“缺少云端拼音”，asr=needs_rerecord。根因：录后跑的 `ww-enroll-asr.sh` 调 `wake_cloud_asr` 连 `/tmp/lx06-control-asr-probe.sock` 失败，sidecar 写 status=unavailable、无拼音。socket 不存在，因为 control-asr probe 从未加载。probe 的两个 .so（control-asr-bootstrap.so、control-asr-bridge.so）和 official-play-gate.so、native-audio-preflight 都已在固件里，但 `/etc/init.d/mico_aivs_lab` 还是官方原版，没有 LD_PRELOAD 它们。

**修法**：把 OH2P 的 `/etc/init.d/mico_aivs_lab` 改成 DB-C 那版的逻辑，照抄 rc45 的 LD_PRELOAD 判断，原样放进 `start_service`（保留其余官方内容，包括官方的 `stop_service` kill 逻辑，未照抄 DB-C 的 stop 注释版）：
```
if /usr/lib/lx06/native-audio-preflight --check >/dev/null 2>&1; then
    procd_set_param env LD_PRELOAD=/usr/lib/lx06/xiaoai/official-play-gate.so:/usr/lib/lx06/xiaoai/control-asr-bootstrap.so LX06_CONTROL_ASR_PROBE=1 LX06_NATIVE_CONFIG_LIFECYCLE=1
else
    procd_set_param env LD_PRELOAD=/usr/lib/lx06/xiaoai/official-play-gate.so:/usr/lib/lx06/xiaoai/control-asr-bridge.so LX06_CONTROL_ASR_PROBE=1
fi
```
`build-clean-rootfs.py` 已同步更新（4j），下次重建不会丢。**注意**：OH2P 上 preflight `--check` 注定失败（见下），所以走 `else` 的 bridge 路径——bridge 是 DB-C 设计的完整 preflight 失败兜底，探针照常加载，socket 应出现。真机上以 socket 是否出现为准。

**唤醒链路完整核对（对照 rc45 rootfs，2026-11-28）**：

| 检查项 | 结果 |
|---|---|
| mico_aivs_lab LD_PRELOAD | 漏件，已补（本节） |
| pns 的 tap LD_PRELOAD | 不适用。OH2P 无 libxaudio_engine.so，tap 不存在；pns 保持官方原样（无 tap preload），正确 |
| wakeword 目录 | 文件清单与 rc45 完全一致；ww-record.sh 与 watch-ww.sh 为 OH2P 适配版（arecord + micboost + 强制 framed） |
| xiaoai 目录 | 文件清单与 rc45 一致，仅缺 `processed-mic-tap.so`（LX06-only，刻意删除，正确） |
| 7 个二进制 | 全在（lx06-model-tool/audio/voice/asr、lx06-dialogued、lx06-dialog-light、lx06-native-audio-supervisor） |
| micboost | 在（asound.conf pcm.micboost + ww-record.sh 与 processed-mic-read 的 `-D micboost`） |
| DB-C init 服务 | **漏 4 个，已补**：lx06xiaoai（S54，官方引擎监督）、lx06-portwatch（S65，88/89 自愈）、lx06-watchdog（S70，88/89 系统看门狗）、lx06officialrouter（S84，官方 ASR 路由）。二进制/脚本早已在固件里（rc45 覆盖层），只是 init 脚本没拷过来、服务从未启动。4 个脚本与 rc45 逐字节一致，均为通用逻辑（无 LX06 硬件假设）；rc.d 软链 S54/S65/S70/S84 已建。`build-clean-rootfs.py` 已同步更新（4k + section 7） |
| lx06-native-audio（S84） | **未补，有原因**：supervisor 二进制在，但其 preflight 要求 LX06-only 的 processed-mic-tap.so（且 sha256 清单里也有它），OH2P 上 `--prepare` 注定失败、服务起不来；且 supervisor 是 LX06 原生音频栈的 TTS 生命周期管理，唤醒/录音/语音链路不依赖它。留待 tap 落地后再议 |
| preflight `--check` 在 OH2P 上 | 注定失败，三原因：processed-mic-tap.so 缺失（刻意）；`/etc/init.d/lx06-native-audio` 缺失（见上）；clean-rootfs 里 2091 个文件 gid=65534（nogroup）而非 0（重建过程带入，rc45 为 0；官方原 rootfs 是 root:root）。不影响 mico_aivs_lab（走 bridge 兜底），但若以后要走 bootstrap 路径，需先修 gid 与 tap |

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend`），33,808,384 B（与上一版同大小，内容已变），SHA256 `09e921ec6069e05347e404045cc4edee0d53fcece13507dd461b65980d72c7cc`；`SHA256SUMS.txt` 已同步。上一版 rootfs 备份为 `root.squashfs.2026-11-28-1052.bak`（SHA `1301feee…`）。

**新安装包**：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`，77,734,385 B，SHA256 `1aa92ee27c0acf7206f82e4b08a3582d0459a92e29316364239ac93100117594`，MD5 `82fe95e99c3e60e6781c37d8649050bd`。74 文件，`testzip` 通过；除 3 处改动（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补探针与 init 服务说明）外其余文件与上一版逐字节一致。SOURCE.txt 已补 mico_aivs_lab 探针与 4 个 init 服务说明。**尚未上传 Drive，等确认。**上一版 ZIP（webd+命名版）备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-1851.zip`（77,733,284 B）。OH2P.ota 已同步重打：`LibreVox-1.0.0-OH2P.lx06ota`，40,103,936 B，SHA256 `7a9d58e14a09bd685326fad093b98e9840abe22bcf3763ccd0b0f4de6516b1ae`，verify 通过（model=OH2P，rootfs SHA `09e921ec…`）。旧版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-1052.lx06ota`（SHA256 `548d814d…`）。

**验证**：新 rootfs unsquashfs 核对——mico_aivs_lab 含 2 行 LD_PRELOAD、4 个新 init 脚本与 4 条 rc.d 软链都在、webd SHA `440b99cd…`、micboost 在；5 个 init 脚本 `sh -n` 通过；jsdom、固件 <40MB、webd 接受 OH2P、7 个二进制、8 个脚本 `sh -n`、testzip 见正文最终报告。**仍待真机验证**：重刷后 `/tmp/lx06-control-asr-probe.sock` 是否出现、录唤醒词是否不再报“缺少云端拼音”、唤醒→对话端到端。

## 12. 全量接线核对 2026-11-28（chong 19:00 要求：不要等用户发现问题，把所有接线一次查全、一次补齐）

**背景**：已连续漏三类接线——7 个脚本依赖二进制、mico_aivs_lab 的 LD_PRELOAD、4 个 init 服务。之前的“8 点审计”只查文件在不在，没查接线通不通。本次按 7 个维度对照 DB-C rc45 rootfs（`~/workspace/ota/lx06rc45-rootfs/`）全量核对 clean-rootfs。LX06-only 的东西（processed-mic-tap.so、libxaudio_engine.so）本来就不该有，不误报。

### 12.1 核对结果总表

| 维度 | 结果 | 漏接 |
|---|---|---|
| 1. 文件级 diff（/usr/lib/lx06/） | 仅 5 处差异，全部是预期 OH2P 适配（wake-stack.json、watch-ww.sh、ww-record.sh、web/index.html、processed-mic-read）；唯一缺失 processed-mic-tap.so（LX06-only，正确） | 无 |
| 2. init 脚本 diff | 8 个 lx06 服务与 rc45 逐字节一致；mico_aivs_lab 有 LD_PRELOAD 但 stop_service 仍是官方旧 kill 逻辑 + 缺 2 行注释；pns 保留 `-r opus32`（见 12.3 刻意偏差） | **mico_aivs_lab stop_service 未同步** |
| 3. 服务清单（rc.d 软链） | 全部在且编号一致，唯一缺 S84lx06-native-audio（刻意，见 12.3）；OH2P 多一条 K05pns（官方原有，无害） | 无 |
| 4. 脚本引用检查（118 个 .sh/二进制） | 无缺失的 DB-C 引用（仅正则误报 `usr/bin/lx06`、`usr/sbin/lx06`）；mipns 变体（gmems/siot/aispeech/horizon）两个 rootfs 都没有，不需要 | 无 |
| 5. LD_PRELOAD 全量核对 | mico_aivs_lab 的 3 个 .so 都在；webd、lx06-model-tool、lx06-dialogued、control-asr-bridge.so、control-asr-bootstrap.so、official-play-gate.so、kws-supervisor 的 NEEDED 库全在；lx06-keeper、wakeword_template、session-run 静态链接；pns 无 LD_PRELOAD（正确，无 tap） | 无 |
| 6. socket/IPC 核对 | /tmp/lx06-control-asr-probe.sock 产生方 mico_aivs_lab+probe 已接（§11）；/tmp/lx06-ww-event 产生方 watch-ww.sh/kws-supervisor（S62）在；/tmp/lx06-official-router.state 产生方 lx06officialrouter（S84）在；/tmp/lx06-mic 是 LX06 tap 专属，OH2P 不适用（arecord 垫片替代） | 无 |
| 7. 配置核对 | wake-stack.json 68 条：7 条列出但缺失、14 条 SHA 过期（见 12.2） | **5 个文件漏拷 + 14 个 SHA 过期** |

### 12.2 完整漏接清单

| # | 缺什么 | 在哪 | 影响什么 | 漏件/漏接线 | 严重程度 |
|---|---|---|---|---|---|
| 1 | 2091 个文件 gid=65534（nogroup）而非 0 | clean-rootfs 全树（重建过程带入；rc45 与官方原 rootfs 全是 root:root） | native-audio-preflight 的 `safe_file` 要求 uid=0 **且** gid=0，gid 错则 preflight 所有权检查失败 | 漏接线（属性） | **高**——preflight 永远过不了 |
| 2 | mico_aivs_lab 权限 `-rwxrwxr-x` | `etc/init.d/mico_aivs_lab`（官方 OH2P 原版） | `safe_file` 要求恰好 `-rwxr-xr-x`（rc45），组可写则检查失败 | 漏接线（属性） | **高**——同上 |
| 3 | mico_aivs_lab stop_service 仍是官方旧 kill 逻辑 | `etc/init.d/mico_aivs_lab` stop_service | procd 停止实例后二次删除报 Not found；全局 ps/kill 可能误杀替换进程 | 漏接线 | 中——rc45 已改成“让 procd 自己管终止” |
| 4 | 5 个文件未拷 | `usr/include/lx06/dialog-light.h`、`usr/share/lx06/dialog-light-api.md`、`usr/share/lx06/official-command-router.md`、`usr/share/lx06/control-word-asr.md`、`usr/share/lx06/did-width-fix.json`（416 B，miio_helper DID 修复说明，session-run 字符串引用） | 文档/头文件/配置，非运行时关键；但 wake-stack.json 追踪它们，清单与实物不一致 | 漏件 | 低——不影响运行，但清单必须对得上 |
| 5 | wake-stack.json 14 个 SHA 过期 | `usr/lib/lx06/wake-stack.json` 的 files 段：6 个 OH2P 适配文件（watch-ww.sh、ww-record.sh、processed-mic-read、web/index.html、pns、mico_aivs_lab）+ 8 个官方底包文件（miio、rotate_stat_points、statpoints_daemon、easy_logcut、syslog-ng.conf、crontabs/root、upload_stat_points、show_led） | 清单 SHA 与实物不符（wake-stack.json 运行时不读，是构建期清单，但必须同步） | 漏接线（清单） | 低——构建期清单，不影响运行 |
| 6 | wake-stack.json 仍列 2 个 LX06-only 条目 | 同上：`usr/lib/lx06/xiaoai/processed-mic-tap.so`、`etc/init.d/lx06-native-audio` | 清单列出 OH2P 上永远不存在的文件，核对时总报缺失 | 漏接线（清单） | 低——清单噪声 |

**已确认无漏接**：7 个脚本依赖二进制全在；LD_PRELOAD 的 .so 与依赖库全在；所有 socket/IPC 的产生方都已接线；8 个 lx06 init 服务逐字节一致；rc.d 软链齐全（除刻意不加的 S84lx06-native-audio）。

### 12.3 刻意偏差（不是漏接，留档）

- **pns 保留 `-r opus32`**：rc45 删了它（voip 会话 fifo 须 pcm16 16k）。OH2P 上语音脚本走 arecord（ALSA），与 mipns 的编解码无关；官方 OH2P mipns 按 `-r opus32` 设计/测试过，删了可能改官方行为。保留。
- **lx06-native-audio（S84）不加**：supervisor 二进制在，但 preflight 要求 LX06-only 的 processed-mic-tap.so，OH2P 上 `--prepare` 注定失败、服务起不来；且它是 LX06 原生音频栈 TTS 生命周期管理，唤醒/录音/语音链路不依赖它。留待 tap 落地后再议。
- **native-audio.sha256 不动**：LX06 清单，缺 tap.so + lx06-native-audio（刻意），3 处不匹配全是 OH2P 官方版文件（mico_aivs_lab、/usr/bin/mico_aivs_lab、libaivs_sdk.so，预期）。
- **preflight `--check` 在 OH2P 上仍注定失败**（缺 tap.so + 缺 lx06-native-audio init）→ mico_aivs_lab 恒走 bridge.so 兜底（DB-C 设计的完整失败路径，探针照常加载）。gid 修好后，失败原因只剩 tap 相关的两项。

### 12.4 本次补齐（全部已做）

1. `chown -R 0:0 clean-rootfs`——2091 个文件 gid 65534 → 0，剩余 0 个。组可写文件 230 个与官方原版一致（同批文件，正常）。
2. `chmod 755 clean-rootfs/etc/init.d/mico_aivs_lab`（与 rc45 一致）。
3. 从 rc45 补拷 5 个文件（§12.2 #4），父目录 `usr/include/lx06/`、`usr/share/lx06/` 先 `mkdir -p`，拷后 `chown 0:0`。
4. mico_aivs_lab 同步到与 rc45 **逐字节一致**：stop_service 改成 procd 自管终止 + 补 2 行注释（interposer 说明、V43 说明），`sh -n` 通过，`diff` 无输出。
5. wake-stack.json 重生成：13 个 SHA 更新为实物值，删 2 个 LX06-only 条目，现 66 条，逐条校验全部存在且 SHA 一致。
6. `build-clean-rootfs.py` 已同步更新，下次重建不丢：4j 改为直接拷 rc45 的 mico_aivs_lab 原文件（不再打补丁）；新增 4l（5 文件拷贝 + 全树 chown 0:0）；新增第 8 节（最后一步重生成 wake-stack.json，必须在所有文件写完后做，因为第 5 节 ww-record.sh 与第 6 节补丁在 4l 之后还会改文件）。

### 12.5 新固件与新包

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend -comp xz -b 131072 -Xbcj arm -always-use-fragments -tailends -no-xattrs -no-exports`），33,816,576 B（32.25 MB）< 40 MB，SHA256 `e6c9a254fdcb5b063c2c05f498b1304b5dc3a6ca51440c1a3df05650970e2432`；`SHA256SUMS.txt` 已同步（`sha256sum -c` OK）。上一版 rootfs 备份为 `root.squashfs.2026-11-28-1055.bak`（SHA `09e921ec…`）。unsquashfs 验过：mico_aivs_lab 含 2 行 LD_PRELOAD、asound.conf 含 micboost、did-width-fix.json 在、rc.d 软链 S54/S55/S60/S62/S65/S70/S84 全在；squashfs 内 uid/gid 均为 root(0)，仅 1 组 id。

**新安装包**：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`，77,743,438 B，SHA256 `7136298295f956b4a900a75731fae784ca4d21b31b66222691789841d645846a`，MD5 `7e218259a65303de7bc4c41160d3f8f5`。74 文件，`testzip` 通过；与上一版逐内容比对，仅 2 处不同（新 root.squashfs、新 SHA256SUMS.txt），其余 72 个文件逐字节一致。**尚未上传 Drive，等确认。**上一版 ZIP 备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-1857.zip`（77,734,385 B，SHA256 `1aa92ee2…`）。

**OH2P.ota 同步重打**：`LibreVox-1.0.0-OH2P.lx06ota`，40,112,128 B，SHA256 `6be8ec0df807aeec8712b457a1a902f4c3765b8ebec2a41a8b7f9909e2735ebe`，MD5 `9c5dbdb0f31f22410b56efef9b847dd3`，verify 通过（model=OH2P，rootfs SHA `e6c9a254…`，rootfs 33,816,576 B，kernel SHA `82e66507…`）。旧版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-1857.lx06ota`（40,103,936 B，SHA256 `7a9d58e1…`）。

**验证**：jsdom 安装器页 14/14 全过；5 个 init 脚本 + 8 个语音脚本 `sh -n` 通过；固件 32.25 MB < 40 MB；新 rootfs unsquashfs 核对通过。**仍待真机验证**：重刷后新 webd 是否正常启动、OTA verify-only 是否通过、`/tmp/lx06-control-asr-probe.sock` 是否出现、录唤醒词是否不再报“缺少云端拼音”、唤醒→对话端到端。**LX06 冻结交付物未动。**

## 13. 补丁 2026-11-28：/bin/wakeup.sh 官方版漏接——官方唤醒绑定失效

**问题（真机确认）**：chong 在 Web88 把 doubao_watch.sh 绑到官方“小爱同学”（official_bind 已落下），喊“小爱同学”只有官方小爱应答，绑定脚本一次都没起来。`/tmp/lx06-official-wake` 从未出现。

**根因**：mipns-xiaomi 硬编码调 `/bin/wakeup.sh`（strings：`/bin/wakeup.sh wifi_disconnect`、`/bin/wakeup.sh bf_end` 等）。OH2P 固件里的 `/bin/wakeup.sh` 是官方版（MD5 `6099019c`），没有 OFFICIAL-GATE，不写 `/tmp/lx06-official-wake` 标记，webd 永远收不到拉起绑定脚本的信号。DB-C 版在 `/usr/lib/lx06/wakeup.sh`（MD5 `fb63067a`，OFFICIAL-GATE 第 138–170 行，第 167 行写标记），但 mipns 不调它。LX06 rc45 的 `/bin/wakeup.sh` 就是 DB-C 版（同 MD5 `fb63067a`），所以 DB-C 那边正常。干净重拼只把 DB-C 版拷到了 `/usr/lib/lx06/wakeup.sh`（porter-provenance.json 的 RC45-IDENTICAL 清单里从来没有 `bin/wakeup.sh` 这一行），漏了 /bin。

**修复**：`build-clean-rootfs.py` 新增 4m：拷 rc45 的 `bin/wakeup.sh` 到 clean-rootfs `/bin/wakeup.sh`，源 MD5 与目标 MD5 双断言（`fb63067a`），chmod 755，chown 0:0。

**重建时顺带发现并修好的同类漏接**（全是手工拷进 clean-rootfs、从未写进脚本，下次重建必丢——与 SHA256SUMS 2 字段 bug 同一类错误）：

1. **7 个 DB-C 助手二进制（§8 的修复）从未写进脚本**：从头重建后它们直接消失，第 8 节 wake-stack 重生成因文件缺失断言失败。新增 4n：7 文件全拷 + SHA256 断言（§8 的值）。
2. **放宽型号的 webd（§10，`440b99cd`）从未写进脚本**：从头重建会悄悄退回 rc45 原版 webd（`502c3fdd`），OTA 的 model=OH2P 门重新关上——而本次修复正是要靠 OTA 下发。新增 4o：二进制已 vendored 到 clean-rebuild/`lx06webd-oh2p-new`，SHA256 断言后拷入。
3. **processed-mic-read 少一行注释**（增益修复时手工加的）：4c1 补上，wake-stack SHA 才能逐字节复现。
4. **asound.conf 空白差异**（官方底包文件无尾换行，手工版多一空行、少尾换行）：4i 改成与已发版逐字节一致（功能相同，纯空白）。
5. **chown 漏了符号链接目录**：4l 的 walk 不进 symlink 目录，`./var`（→/tmp）留了 gid 65534，镜像里多一组 id。walk 补 lchown `_dirs`。

**验证**：从头重建 + mksquashfs，与上一版审计镜像 unsquashfs 后 `diff -r`——仅 `bin/wakeup.sh` 一个文件不同（其余文件逐字节一致，文件数同为 2210）。`/bin` 与 `/usr/lib/lx06` 两处 wakeup.sh MD5 均为 `fb63067a`；webd `440b99cd`；7 二进制 SHA 全对；镜像仅 1 组 id（root:root）。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend -comp xz -b 131072 -Xbcj arm -always-use-fragments -tailends -no-xattrs -no-exports`），33,816,576 B（32.25 MB）< 40 MB，SHA256 `bf385b11d70c18e455a34dee0eedacc3c5c32ca758c434b49c60fe668acb90da`；`SHA256SUMS.txt` 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过——注意 `sha256sum -c` 对 3 字段清单无意义，它会把 `"33816576 root.squashfs"` 当文件名报错，以 Go 模拟为准）。上一版 rootfs 备份为 `root.squashfs.2026-11-28-1930.bak`（SHA `e6c9a254…`）。

**新安装包**：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`，77,741,673 B，SHA256 `6ca5b0f86ad6c14baaee13b82122decf3faf98ae31c7916985edfc1d9390ab70`，MD5 `fb85b4a1e59426af48dc89dd93d41491`。74 文件，`testzip` 通过；与上一版逐内容比对，仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补一行说明），其余 71 个文件逐字节一致。上一版 ZIP 备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-1930.zip`（77,743,446 B，SHA256 `4496949c…`）。

**OH2P.ota 同步重打**：`LibreVox-1.0.0-OH2P.lx06ota`，40,112,128 B，SHA256 `ade3d035b1c14a8b1011e8725113f6d2626bbfcbc7e70ca0fc63f9fe4d08bb25`，MD5 `e993c2dd04fe48c65308c99160fa7b98`，verify 通过（model=OH2P，rootfs SHA `bf385b11…`，rootfs 33,816,576 B，kernel SHA `82e66507…`，payload SHA `bed20bc3…`）。旧版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-1930.lx06ota`（SHA256 `6be8ec0d…`）。

**Drive**：安装包已替换上传到同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（大小 77,741,673 + MD5 已核对一致）。OTA 此前从未上过 Drive——“OTA 和安装包传同一文件 id”无法执行（一个文件 id 只能装一个文件，传 OTA 会把安装包覆盖掉）；OTA 以新文件上传，id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（大小 40,112,128 + MD5 已核对一致）。

**仍待真机验证**：用户通过 Web88 OTA 升级后，喊“小爱同学”应拉起已绑定的脚本（`/tmp/lx06-official-wake` 应出现）。**LX06 冻结交付物未动。**

## 14. 全量调用链核对 2026-11-28（chong 19:59 要求：按实际调用链验，不只查文件在不在，对照 DB-C 源码/文件）

详见 `CALLCHAIN-AUDIT-2026-11-28.md`。方法：每条链从 DB-C 源码找调用方与调用路径（二进制硬编码路径用 `strings` 挖），
再到 OH2P rootfs 沿同一路径走一遍（调用方在不在、被调文件是不是 DB-C 版、权限/gid 对不对）。
全树 MD5 diff：rc45 2129 文件 vs OH2P 2088 文件；仅 rc45 有的 154 个全是 LX06 硬件，仅 OH2P 有的 113 个全是 OH2P 硬件；
348 个内容不同文件里除 5 处预期改动（wake-stack.json、watch-ww.sh、ww-record.sh、web/index.html、processed-mic-read）
+ webd（放宽版）+ pns（刻意）+ asound.conf（micboost）外全是官方底包硬件文件；gid 差异 0 个；wake-stack.json 66 条 0 缺失 0 SHA 不符。

### 14.1 漏接（1 项，高）

| # | 调用链 | 断点 | 严重程度 | 修复方向 |
|---|---|---|---|---|
| 1 | 官方唤醒绑定：VPM winner 回调 → bridge.dispatch_mdspeech_winner() → 写 `/tmp/lx06-official-bind-wake` → webd.lx06_bind_poll() 认领 → lx06_launch_script(id, "小爱同学", "official") | 写绑定事件的唯一生产代码只在 `processed-mic-tap.so`（LD_PRELOAD 进 mipns）；该 .so 是 LX06-only（包 libxaudio_engine.so，OH2P 没有），OH2P 上不存在、mipns 也无 LD_PRELOAD、无 bridge 字符串。`/bin/wakeup.sh` 只写 `/tmp/lx06-official-wake`（供 ww_official_priority 抑制本地分发），没有任何代码路径能由该 marker 单独拉起绑定脚本。webd 的 `lx06_launch_script(…, "official")` 唯一调用点在 `lx06_bind_poll()` 内，而该函数第一步就是认领绑定事件文件——文件不存在即返回。 | **高**——§13 的 wakeup.sh 修复是必要但不充分；OTA 装完喊“小爱同学”仍只会是官方应答，绑定脚本不会拉起 | 首选：把绑定事件发射接进 VPM tap（vpm-tap.c 已包 wakeup 回调 +0x18c）：回调里读 official_bind，若已绑定则写 `/tmp/lx06-official-bind-wake` 与 `/tmp/lx06-native-wake`（`official <serial> 1`），先调原回调、不阻塞、不吞回调。修好后进 build 脚本断言、走 OTA 下发、真机验三点（绑定事件出现并被认领、official-wake 出现、脚本拉起）。不推荐改 webd 绕过 bridge 仲裁。 |

### 14.2 已确认无问题的链（简表）

官方绑定标记一半（wakeup.sh fb63067a、webd 含两 marker+bind event 路径、official-router 一致）；
本地录音词唤醒（framed、arecord 垫片、template/supervisor 一致、模型校验门全在）；
录音（ww-record.sh:104 micboost、enroll-asr 链、两 helper 一致、asound.conf 对）；
脚本配置（script-settings 与 7 二进制一致；model-asr/dialog-light 两边都无运行时调用方，属闲置工具）；
mico_aivs_lab 探针（init 逐字节一致、3 个 .so 与 preflight 一致、safe_file 清单除刻意缺的 lx06-native-audio 外全对）；
OTA（源码接受 OH2P、webd 440b99cd）；Init 服务（5 个 lx06 init 一致、pns diff 全是刻意/正确、rc.d 全对）；
语音脚本（session-run 一致、ZIP 内 8 脚本、xz/doubao 含 OFFICIALWAKEUP 与 CLIENT_SHA）；
音频（两处 arecord 都用 -D micboost）；Router（official-router 与 listen-window 一致）；
Web88（webd NEEDED 全在、GLIBC 2.22 < 2.25、favicon 一致）；Keeper/watchdog（3 文件一致、JOB_FILE_CAP 262144、120s 双死重启）。

### 14.3 外观级观察（低，不影响运行）

- `etc/rc.local` 缺 DB-C 注释块（no-op `:`，功能相同）。
- `etc/asound.conf` mode 644 vs 664（不在 safe_file 清单）。
- `usr/lib/lx06/web/index.html` mode 755 vs 644。
- `bin/shut_led`：rc45 是 symlink，OH2P 是同内容实体文件。

**状态**：只核对、未改文件。#1 待 chong 定夺修复路径后再修。

## 15. 补丁 2026-11-28：VPM tap 接入（绑定事件发射 + 处理后音频）

**根因（§14 #1 的修复）**：webd 拉绑定脚本的唯一入口 `lx06_bind_poll()` 第一步就是认领 `/tmp/lx06-official-bind-wake`，文件不存在即返回；写该文件的唯一生产代码只在 LX06-only 的 `processed-mic-tap.so` 里。§13 的 wakeup.sh 修复只写 `/tmp/lx06-official-wake`，拉不起脚本。修复：把绑定事件发射接进 OH2P 自研的 VPM tap（`libvpm-tap.so`，LD_PRELOAD 包 `vpm_init`，换 wakeup/asr/voip 三路回调指针；见 `~/workspace/goals/oh2p-tap-vpm/`）。

**实现（vpm-tap.c，源码 SHA256 `7fa5a5d5078cdcb16602dfce41c851dc1689f793e99ec4313281255f69caac98`）**：
- wakeup 回调包装函数里，原回调先调（保持行为、不阻塞、不吞回调），然后读 `/data/wakeword/official_bind`；若为有效脚本名（复刻 `lx06_bind_name_ok`：非空、≤64、无前导点、仅 `[a-zA-Z0-9._-]`），则原子写（tmp+rename）绑定事件 `/tmp/lx06-official-bind-wake`（内容 `<id>\n`，与 `lx06_official_bind_signal_at` 一致）与 native-wake 标记 `/tmp/lx06-native-wake`（内容 `official <serial> 1\n`，serial 单调递增，与 `record_wake` 一致，供 `ww_official_priority()` 抑制本地分发）。
- 尊重官方开关：`/data/wakeword/official_xiaoai` 首字节为 `0` 时不发射（缺文件=开，与 `lx06_official_kws_enabled` 一致）。
- 安全：文件失败静默跳过；未绑定或开关关闭时什么都不写；环境变量 `LX06_VPM_TAP_BIND=0` 可关闭发射（默认开启）。
- 音频 tap 不变：默认只发 asr 路处理后音频到 `/tmp/lx06-mic`（LXA1），wakeup/voip 默认只挂钩不发布。

**编译产物**：`libvpm-tap.so` 13,616 B，SHA256 `89f52799325b65b94d93e0d06d21083e172ff71e93abff986d319ccef3e3b27e`。ELF32 ARM hard-float，NEEDED 仅 libdl.so.2 + libc.so.6，最高 GLIBC 2.4，26 个未定义符号对设备 libc-2.25/libdl-2.25 核对全在。编译零警告（补 `#include <fcntl.h>`，原代码未直接用 `open`）。

**进固件（build-clean-rootfs.py 4p，带断言）**：
- `libvpm-tap.so` vendored 到 `clean-rebuild/libvpm-tap.so`（SHA256 断言），拷入 `/usr/lib/lx06/xiaoai/libvpm-tap.so`。
- `/etc/init.d/pns` 的 `_start_mipns_xiaomi()` 内、`procd_open_instance` 后加 `procd_set_param env LD_PRELOAD=/usr/lib/lx06/xiaoai/libvpm-tap.so`（仅 mipns-xiaomi，不加其他进程；`sh -n` 通过，行数断言为 1）。沿用 LX06 在 pns 里加 processed-mic-tap.so 的做法。未动 processed-mic-tap.so（OH2P 没有，不加）。

**新固件**：`root.squashfs` 33,820,672 B（< 40 MB），SHA256 `78c1c744e1723caf78f5e6b64faff8816e1fd3fcde0ff1bdeaca2ebc01139820`。与上一版镜像 diff -r 仅 3 处：新增 `libvpm-tap.so`、pns 加 1 行 LD_PRELOAD、wake-stack.json 更新 pns 的 SHA。inode 2210→2211，fragments 233，ids 1。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,116,224 B，SHA256 `726cc362353bbaee521ac5ff6dfb67fc5e80346e041a673b5946093a82769d95`，MD5 `5895e77b5832d8f55e233620c106233d`，model=OH2P，rootfs SHA `78c1c744…`，kernel SHA `82e66507…`，verify 通过。旧版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（40,112,128 B，SHA256 `ade3d035…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,746,872 B，SHA256 `3f05d15fe4f78e7f88cbeeec69c5744495d47120e44fb563790e6bfd81bc6809`，MD5 `cc0cd41c3dd72cd3169e9aea3539cc0f`。74 文件，testzip 通过；与上一版逐内容比对仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补 tap 说明），其余 71 个逐字节一致。SHA256SUMS.txt 为 3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-1213.zip`（77,741,673 B，SHA256 `6ca5b0f8…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota）。

**待真机验证（chong 走 Web88 OTA 升级后）**：
1. 喊“小爱同学”：已绑定的 doubao 脚本应拉起；`/tmp/lx06-official-bind-wake` 应出现并被 webd 认领（升级后该文件只在唤醒瞬间存在，验的时候看日志/脚本是否启动）。
2. 喊“你好小智”：录音词唤醒应比 arecord 时灵敏（tap 喂的是 VPM 处理后音频）。
3. 官方唤醒不受影响：喊“小爱同学”时若未绑定脚本，仍是官方小爱应答；tap 不吞回调、不阻塞。

**回退**：若 tap 导致 mipns 异常（官方唤醒失灵、mipns 反复重启），走 Web88 OTA 回上一版：`LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（本地 `~/workspace/ota/`，SHA256 `ade3d035b1c14a8b1011e8725113f6d2626bbfcbc7e70ca0fc63f9fe4d08bb25`）。该版无 tap、/bin/wakeup.sh 仍是 DB-C 版。紧急时也可 SSH 进设备，在 pns 里临时去掉 LD_PRELOAD 行后重启 pns（`killall mipns-xiaomi`，procd 会按 init 脚本重起——但此法不持久，重启后若固件仍含该行会恢复；以 OTA 回退为准）。

## 16. 最终全量调用链核对 2026-11-28（tap 编进固件后，交付用户测试前最后一道关；chong 要求：重新对标 DB-C 源码/文件，所有调用链、文件、资源再验一遍）

报告全文：`CALLCHAIN-AUDIT-FINAL-2026-11-28.md`（本目录）。14 条链（上轮 12 条 + tap 新增 2 项）中 12 条通过，**2 项漏接**。tap 的绑定事件发射本身验证正确。

**#1processed-mic-read 仍是 arecord 垫片——tap 的处理后音频无人消费，录音词唤醒不会改善。** `clean-rootfs/usr/lib/lx06/xiaoai/processed-mic-read` 是 ASCII 文本垫片（`exec arecord -D micboost …`）；rc45 的同路径是 ELF 静态二进制（398,576 B，MD5 `42de680f649ea59ba1c28c2b2b166cc9`），订阅 `/tmp/lx06-mic`。tap 往 `/tmp/lx06-mic` 发处理后音频，但没有任何订阅者；wakeword_template 吃的仍是 arecord 裸音频。§15 验证项 2（喊“你好小智”应比 arecord 时灵敏）用这版固件测不出来。官方绑定不受影响（绑定事件走 wakeup 回调，与音频路径无关）。根因：tap 任务只写了“加 libvpm-tap.so + pns LD_PRELOAD”，没写“恢复真正的 processed-mic-read”——只接了生产方，没接消费方，与 wakeup.sh 同类错误。修复：把 rc45 的 processed-mic-read 二进制拷进 clean-rootfs 替换垫片，`build-clean-rootfs.py` 加 SHA256 断言，重打 OTA。风险：真正版在 `/tmp/lx06-mic` 上 bind 后 recvmsg 等包、无 fallback——若 tap 不发包（偏移量错），唤醒会彻底死掉，比现在更差。稳妥 rollout：先发当前版，用 `LX06_VPM_TAP_DEBUG=1` 看日志确认 tap 在发 asr 帧，再发第二版 OTA 换 processed-mic-read、验录音词；或一步到位直接换，靠 OTA 回退兜底。

**#2xiaoai-recovery 的 init 脚本 + S71 软链缺失——语音栈崩溃级联恢复不启动。** `/usr/lib/lx06/xiaoai-recovery.sh` 在（8,790 B，MD5 `c5b1658b…`，与 rc45 一致），但 `/etc/init.d/xiaoai-recovery` 与 `/etc/rc.d/S71xiaoai-recovery` 缺失，服务永不启动。该脚本不引用 LX06-only 路径，重启的 pns/mediaplayer/mibrain/voip/mico_aivs_lab 全在 OH2P 上，可直接跑。无它时语音栈崩溃无人级联重启（S70 只管 88+89 双死后整机 reboot）。tap 刚接进 mipns（新增崩溃风险点），缺这层恢复风险更大。修复：repo 的 `hooks/robust/xiaoai-recovery.init` 拷为 `/etc/init.d/xiaoai-recovery`，加 S71 软链，`build-clean-rootfs.py` 加 MD5 断言，随下次 OTA 下发。

**tap 集成验证（通过）**：.so 含两事件文件路径字符串；vpm_init 导出；NEEDED 仅 libdl.so.2 + libc.so.6；最高 GLIBC 2.4；绑定名校验与 webd 的 `lx06_bind_name_ok` 逐字一致；绑定事件 `<id>\n` 与 `lx06_official_bind_signal_at` 一致（tmp+rename）；native-wake 行 `official <serial> 1` 与 `record_wake` 一致；官方开关（缺文件=开、首字节 0 才关）一致；原回调先调、不阻塞、不吞；`LX06_VPM_TAP_BIND=0` 可关；pns 仅 `_start_mipns_xiaomi()` 内第 90 行 1 处 LD_PRELOAD；.so SHA `89f52799…` 与 vendored 一致；build 脚本 4p 断言全在。

**回归（通过）**：/bin/wakeup.sh 两处 `fb63067a`；7 二进制全对；webd `440b99cd…`（NEEDED 全在、GLIBC 2.22 < 2.25）；pns diff 仅预期项；wake-stack.json 66 条 0 缺失 0 SHA 不符（rc45 多出的 2 条是刻意排除的 lx06-native-audio 与 processed-mic-tap.so）；mico 探针、init 服务、语音脚本、音频、Router、Keeper/watchdog、唤醒引擎全对；gid 差异 0。

**全树 diff**：rc45 1,447 文件 vs OH2P 1,414 文件；仅 rc45 有 131 个全是 LX06 硬件（lx06/ 相关仅 lx06-native-audio、xiaoai-recovery、processed-mic-tap.so）；仅 OH2P 有 98 个全是 OH2P 硬件（lx06/ 相关仅 lx06-ssh-seq 与 libvpm-tap.so）；`/usr/lib/lx06/` 内除已知 6 处外无其他差异。

**交付结论**：官方绑定可以测；录音词唤醒改善不能测——须先补 #1。建议补 #1 与 #2（都进 build 脚本断言）重打 OTA 后再交用户一次测完；或分两步（先发当前版只验绑定与 tap 发包日志，确认后再发第二版 OTA 换 processed-mic-read、验录音词）。

## 17. 补丁 2026-11-28：§16 的 2 项漏接已修（processed-mic-read 真正版 + xiaoai-recovery），一次交用户测完

chong 定：直接换，不分两步（用户已明确要求“加回一起测试”），靠 OTA 回退兜底。

**#1 processed-mic-read 恢复真正版。** `build-clean-rootfs.py` 新增 4q（接在 4p 之后）：把 rc45 的 processed-mic-read 二进制（ELF 32-bit ARM，静态链接，无 dynamic section，398,576 B，MD5 `42de680f649ea59ba1c28c2b2b166cc9`，SHA256 `f2a48be4caee79413d566ebda7740beb0742029ec980c9c2d6a573ed92c1cbc9`）拷进 clean-rootfs 替换 4c 的 arecord 垫片，SHA256 双断言（源 + 拷后）。兼容性已核：watch-ww.sh 两边调 reader 的命令行逐字一致（`"$supervisor" "$reader" --name kws "$capture" -- "$tpl" "$detect" "$@"`）；真正版为 `--name kws --kws-framed` 绑 `/tmp/lx06-mic/kws.k3`，tap 的订阅者扫描认 `.k3` 后缀，生产/消费双方的 socket 名与 LXA1 magic（`0x3141584c`）一致；真正版自己 `mkdir /tmp/lx06-mic`。4c/4c1 的垫片代码保留在脚本里（4q 覆盖它），注释已注明被 4q 取代。

**#2 xiaoai-recovery init + S71。** `build-clean-rootfs.py` 新增 4r：repo 的 `hooks/robust/xiaoai-recovery.init`（与 rc45 `/etc/init.d/xiaoai-recovery` 逐字节一致，MD5 `039f97baffef9dfe985cab4b6e4ed9a8`，SHA256 `2878aad2d156ace7bee32c6e1c9b246d0ff73db765c81b78683ee84dddb0bae2`）拷为 clean-rootfs 的 `/etc/init.d/xiaoai-recovery`（755，root:root），加 `/etc/rc.d/S71xiaoai-recovery` 软链（→ `../init.d/xiaoai-recovery`，与 rc45 一致），SHA256 双断言 + 软链目标断言。

**验证**：从头重建 + mksquashfs，与上一版（tap 版）镜像 unsquashfs 后 `diff -rq --no-dereference`——**仅 4 处差异**：processed-mic-read 换成二进制、新增 xiaoai-recovery init、新增 S71 软链、wake-stack.json 更新 processed-mic-read 的 SHA（66 条，SHA 已同步为 `f2a48be4…`）。其余逐字节一致。processed-mic-read 是 ELF 静态二进制、无 NEEDED；xiaoai-recovery init 755、S71 目标对；回归全对（/bin/wakeup.sh 两处 `fb63067a`、7 二进制与 rc45 一致、webd `440b99cd…`、pns 第 90 行唯一 LD_PRELOAD、libvpm-tap.so `89f52799…`）。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend -comp xz -b 131072 -Xbcj arm -always-use-fragments -tailends -no-xattrs -no-exports`），34,009,088 B（32.43 MB）< 40 MB，SHA256 `c0cb19e74b94c6905d2f303a24cf5db09cef4ff0677bed6d6f8bb5ac9f179a34`；inode 2213（上一版 2211，+ init 文件 + S71 软链），仅 1 组 id（root:root）。`SHA256SUMS.txt` 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过）。上一版 rootfs 备份为 `root.squashfs.2026-11-28-2013.bak`（SHA `78c1c744…`）。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,304,640 B，SHA256 `3987fa05918d92d9f457dabbffddacaf400138b4dc3231b67ced49a572fc2624`，MD5 `f0bcf97eb03761129e1d0f6bc0f606f4`，model=OH2P，rootfs SHA `c0cb19e7…`，kernel SHA `82e66507…`，build 内 verify + 单独 verify 均通过。上一版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-2013.lx06ota`（40,116,224 B，SHA256 `726cc362…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,936,750 B，SHA256 `f3c3f3ebf360c86cc71b28219d131b5438b79cefa4c2c1e4ff33ea8510f3abf9`，MD5 `f41ebac3e447aba04b83d65ac57eae54`。74 文件，testzip 通过；与上一版逐内容比对仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补两项修复说明），其余 71 个逐字节一致。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-2013.zip`（77,746,872 B，SHA256 `3f05d15f…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip，77,936,750 B，MD5 `f41ebac3…`）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota，40,304,640 B，MD5 `f0bcf97e…`）。

**待真机验证（chong 走 Web88 OTA 升级后，一次测完）**：
1. 喊“小爱同学”：已绑定的 doubao 脚本应拉起（tap 绑定事件发射）；`/tmp/lx06-official-bind-wake` 只在唤醒瞬间存在，验的时候看脚本是否启动。
2. 喊“你好小智”：录音词唤醒应比 arecord 时灵敏（tap 喂 VPM 处理后音频 + 真正版 processed-mic-read 订阅）。
3. 官方唤醒不受影响：喊“小爱同学”时若未绑定脚本，仍是官方小爱应答；tap 不吞回调、不阻塞。

**回退（若 tap 导致唤醒彻底死掉）**：真正版 processed-mic-read 无 fallback——若 tap 不发包（回调偏移量错），匹配器收不到任何音频，唤醒会彻底死掉（比 arecord 的“脆弱但能用”更差）。一旦出现：走 Web88 OTA 回上一版 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（本地 `~/workspace/ota/`，SHA256 `ade3d035b1c14a8b1011e8725113f6d2626bbfcbc7e70ca0fc63f9fe4d08bb25`；Drive 上是被替换前的 OTA 版本，需从本地取）。该版无 tap、processed-mic-read 是 arecord 垫片、/bin/wakeup.sh 仍是 DB-C 版。注意：-2013 版（SHA `726cc362…`）也有 tap、同样会受影响，不要回退到它；要回就回 -1213 版。紧急时也可 SSH 进设备，在 pns 里临时去掉 LD_PRELOAD 行后重启 pns（`killall mipns-xiaomi`，procd 会按 init 脚本重起——但此法不持久，以 OTA 回退为准）。

## 18. 补丁 2026-11-28：webd board_id 门禁——OTA install 被 422 挡住（§17 版 OTA 升不上去）

**根因（已实锤）**：chong 20:27:57 在 Web88 上传 §17 版 OTA，webd 返回 422。webd-req.log 证实：verify 上传先通过（200），install 被 pregate 以 422 拒绝。chong Windows 上 `D:\Downloads\LibreVox-1.0.0-OH2P.lx06ota` 已核对：大小 40,304,640 B、MD5 `f0bcf97e…`，与 Drive 完全一致，文件没问题。设备真机读数：`/usr/bin/fw_env -g board_id` 返回 **7**（OH2P 的 board_id），boot_part=boot0。`webd.c` 第 6863 行（`ota_http_install_pregate`）只放行 board_id "3"/"5"/"6"/"10"（LX06 的值），OH2P 的 "7" 不在列 → 返回 422 `device_model_unsupported`。这是 §10 只放宽 `ota-verify.c` 包 model 检查时漏掉的第二道门：verify 只认包里的 model 字段，install 前的 pregate 还认设备的 board_id。

**修复**：`webd.c` 第 6863 行 allowlist 加 "7"（与 "3"/"5"/"6"/"10" 并列），仅此一行，commit `4c254a3`（librevox-oh2p-installer）。交叉重编 webd（gcc-arm-linux-gnueabihf 13.3.0，OpenSSL 1.0.2u 头 + 设备 libssl/libcrypto.so.1.0.0，TLS 前缀现存 `clean-rebuild/arm-openssl-1.0/`，头文件由 1.0.2u 源码 `Configure linux-armv4` 生成、`cp -rL` 跟随软链复制——注意 `include/openssl/` 里全是软链，直接 `cp -r` 会拷断链；sysroot 用 `clean-rebuild/build-arm-libs/`，LX06_FW_VERSION=1.0.0）。新 webd 464,800 B（与旧版同大小），SHA256 `63102fd6d07b6ff4f4fbb7fdaa1f0ec3946d44458318aa6e1aa8bb2c57f93483`，MD5 `a947d57bbff478d297ef0e291044c0a3`，ARM 32-bit PIE，NEEDED 与 rc45 一致（libssl/libcrypto.so.1.0.0、libc.so.6、libgcc_s.so.1、ld-linux-armhf.so.3），最高 GLIBC 2.22（设备 2.25）。"7" 已进二进制：rodata 里 `board_id_unavailable` 与 `device_model_unsupported` 之间出现 `\x007\x00`，旧版该处无 "7"。`build-clean-rootfs.py`：4o 的 `_WEBD_SHA` 更新为新 SHA；新增 4s 断言（装好的 webd 里 `device_model_unsupported` 前 64 字节内必须含 `\x007\x00`），以后重建丢了这个修复会在 4s 失败，不会悄悄发一个装不上的 OTA。

**验证**：从头重建 + mksquashfs，与上一版（§17）镜像 unsquashfs 后 `diff -rq --no-dereference`——**仅 2 处差异**：`/usr/sbin/lx06webd`（新版）与 `wake-stack.json`（仅 webd SHA `440b99cd…` → `63102fd6…`，66 条）。其余逐字节一致。回归全对：/bin/wakeup.sh `fb63067a`、7 二进制与 rc45 一致、libvpm-tap.so SHA256 `89f52799…`、processed-mic-read MD5 `42de680f…`、xiaoai-recovery init `039f97ba…` + S71 软链、pns 第 90 行唯一 LD_PRELOAD。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend -comp xz -b 131072 -Xbcj arm -tailends -no-xattrs -no-exports`），34,009,088 B（32.43 MB）< 40 MB，SHA256 `e67a784160a5c1a746d40913aea9ec9d869fba259d9bd0f92592b4585449cd02`。`SHA256SUMS.txt` 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过，oh2p-official-ssh 与 oh2p-official 两份清单都验过）。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,304,640 B，SHA256 `c8275db6736e574f720809be6aabcf88d906c84ed233486fe2f17337b236de95`，MD5 `3475896af82601050313008a818e3ea5`，model=OH2P，rootfs SHA `e67a7841…`，kernel SHA `82e66507…`，build 内 verify + 单独 verify 均通过。上一版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-2022.lx06ota`（40,304,640 B，SHA256 `3987fa05…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,936,990 B，SHA256 `12c312e5e98bebdc1b0b0d4b79499c5b93f35e6e59e27b79f1e4749359a0b0a4`，MD5 `27c32b3761e7f3a793bcefcdb74a5c34`。74 文件，testzip 通过；与上一版逐内容比对仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补 board_id 修复说明），其余 71 个逐字节一致。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-2022.zip`（77,936,750 B，SHA256 `f3c3f3eb…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip，77,936,990 B，MD5 `27c32b37…`）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota，40,304,640 B，MD5 `3475896a…`）。

**用户下一步（最后一次 USB 重刷）**：设备上现在的 webd 是 §10 的放宽版（只认包 model，不认 board_id "7"），所以 §17/§18 的 OTA 都装不上去——必须先用新安装包 USB 重刷一次，把带 board_id "7" 的新 webd 烧进去。重刷后：① Web88 里走 OTA 升 §18 的 OTA（或重刷后固件已是最新，直接测）；② 喊“小爱同学”验绑定脚本拉起；③ 喊“你好小智”验录音词灵敏度；④ 官方唤醒不受影响。此后 OTA 不再被 board_id 挡，全走 OTA，不用再烧录。

**回退**：若 tap 导致唤醒彻底死掉，走 Web88 OTA 回 -1213 版 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（SHA256 `ade3d035…`，无 tap；Drive 新文件 id `1_lMwh1KfnXZrd4fDzZs44Kr1wO7bYN6f`，大小+MD5 已核对，可直接从 Drive 下）。不要回 -2013/-2022 版（都有 tap、同样受影响）。

## 19. 补丁 2026-11-28：VPM tap asr 零帧——语音会话收不到一帧音频（NULL 回调修复）

**根因（已实锤）**：chong 用 §18 安装包重刷后，绑定脚本（xz_watch.sh）能拉起、会说开场白，但说完 3 秒就变哑巴。会话日志（`/data/lx06/logs/xiaozhi.watch.log`，三次会话 21:06:42 / 21:08:59 / 21:09:52 全是同一死法）：`session worker=… client=… reader=… wake=小爱同学` → `dialog-light: state=listening/thinking/speaking` → **`processed-mic: no real frames for 3s`，`packets=0`** → `session microphone reader exited; closing cloud/player` → `session closed result=13`。tap 已确认装进 mipns（`/proc/<pid>/maps` 里有 `libvpm-tap.so`，13,616 B），wakeup 回调正常工作（`/tmp/lx06-native-wake` serial 已到 3、7），但 asr 路一帧都没发。libvpm.so 字符串证实 VPM 会打 `s_vpm_asr_data_callback empty` 日志——asr 回调可以是空的；mipns 只设了 wakeup 回调（给 flexkws），asr 回调留空。而第一版 tap 的安装条件是 `if (slot && slot != wrap)`（NULL 槽位不动），asr 包装函数永远装不上，VPM 永远不调它。这是静态逆向时没法知道的：回调偏移/签名能从二进制反推，mipns 实际设了哪几个回调只能运行时看。

**修复**：`vpm-tap.c` 三路回调（wakeup +0x18c、asr +0x190、voip +0x194）的安装条件改为 `if (slot != wrap)`——**槽位为空也装包装函数**，原指针记为 NULL；包装函数里已有 `if (orig_*)` 保护，空原回调不会被调。包装函数的音频复制、发布、bind 发射逻辑一字未动。新 tap：13,616 B，SHA256 `1fadb5f0f2c29cc0f541db9b97da67c243acd20a7ec6f158751434656748a092`，MD5 `84a2cf182dce7e6098149c92265b4dc2`；源码 `vpm-tap.c` 26,011 B，SHA256 `c1b3daf5d1cb55ce21b4f45d62749e7331ae0d8a76abd2b0072f73195270190e`（旧 25,356 B / `7fa5a5d5…`）。交叉编译同一工具链/同一命令，ELF32 ARM hard-float，NEEDED 仅 libdl.so.2 + libc.so.6，最高 GLIBC 2.4，`vpm_init` 导出，未定义符号集合与旧版一致，零警告。`build-clean-rootfs.py` 4p 的 `_TAP_SHA` 已更新为新 SHA，断言文案改为 NULL-callback fix build；4p 注释补了 NULL 修复说明。`vpm-tap-说明-2026-11-28.md` 里过时的“NULL 槽位不动”一句已改，产出表哈希已同步。

**临时验证（已做，未走固件）**：新 .so 先经 bind-mount 上机验证加载——`spk-put.py` 传到 `/data/libvpm-tap-new.so`，`mount --bind` 盖到 `/usr/lib/lx06/xiaoai/libvpm-tap.so`，`/etc/init.d/pns restart` 后 mipns 新 PID 的 maps 里有新 tap，wakeup 回调正常（native-wake serial 继续涨）。asr 是否出音频尚未经用户实测确认——本次重打是把修复版固化进固件，等用户重刷后实测。

**验证**：从头重建 + mksquashfs，与上一版（§18）镜像 unsquashfs 后 `diff -rq --no-dereference`——**仅 1 处差异**：`/usr/lib/lx06/xiaoai/libvpm-tap.so`（新版）。其余逐字节一致，wake-stack.json 未变（tap 不在作者的 66 条文件清单里）。回归全对：webd MD5 `a947d57b…`（board_id 7 版，未动）、`/bin/wakeup.sh` 与 `/usr/lib/lx06/wakeup.sh` 均为 `fb63067a`、7 二进制与 rc45 一致（model-tool `ec47c9bd…`）、processed-mic-read MD5 `42de680f…`、xiaoai-recovery init `039f97ba…` + S71 软链、pns 第 90 行唯一 LD_PRELOAD。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend -comp xz -b 131072 -Xbcj arm -tailends -no-xattrs -no-exports`），34,009,088 B（32.43 MB）< 40 MB，SHA256 `472e18ab25469232905118b66787c96470c713af9eced96e7d19b46aa5357c6c`，仅 1 组 id（root:root）。`SHA256SUMS.txt` 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过，oh2p-official-ssh 与 oh2p-official 两份清单都验过）。上一版 rootfs 备份为 `root.squashfs.2026-11-28-2055.bak`（SHA `e67a7841…`）。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,304,640 B，SHA256 `89f91c8c59261d3b6b20cc9d43dd29264908956ccac0fd83836536f597065921`，MD5 `fa7cda79c7e026f04dce2701e644d7c3`，model=OH2P，rootfs SHA `472e18ab…`，kernel SHA `82e66507…`（未动），build 内 verify + 单独 verify 均通过。上一版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-2055.lx06ota`（40,304,640 B，SHA256 `c8275db6…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,937,202 B，SHA256 `d31572d24d68ac4ccfa1109ecce72541317ab672450524d55b09bf44089509b7`，MD5 `eb953612a9826c8f0302b431fd99110c`。74 文件，testzip 通过；与上一版逐内容比对仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补 NULL 回调修复说明），其余 71 个逐字节一致。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-2055.zip`（77,936,990 B，SHA256 `12c312e5…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip，77,937,202 B，MD5 `eb953612…`）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota，40,304,640 B，MD5 `fa7cda79…`）。

**用户下一步**：设备上现在是 §18 的 webd（已认 board_id 7），OTA 通道是通的，但设备里跑的 tap 还是旧版（bind-mount 的新版重启就丢）。两种上机办法：① 直接在 Web88 走 OTA 升新版 OTA（40,304,640 B），一次就把新 tap 烧进去，不用再 USB 刷；② 用新安装包 USB 重刷（也行，但没必要）。升完测两件事：① 喊“小爱同学”，等小智说完开场白后跟它说句话，看还哑不哑（asr 应有帧到，`processed-mic: no real frames` 不应再出现）；② 录音词唤醒（喊“你好小智”）灵敏度。

**回退**：若新 tap 导致 mipns 异常（官方小爱彻底不响应），先 `umount /usr/lib/lx06/xiaoai/libvpm-tap.so` 恢复旧版再重启 pns（仅当 bind-mount 还在时有效）；彻底回退走 Web88 OTA 回 -1213 版 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（SHA256 `ade3d035…`，无 tap；Drive id `1_lMwh1KfnXZrd4fDzZs44Kr1wO7bYN6f`）。不要回 -2013/-2022/-2055 版（都有旧 tap、同样 asr 零帧）。

## 20. 补丁 2026-11-28：tap asr 路走不通——processed-mic-read 换回 arecord 垫片

**结论（已实锤）**：§19 的 NULL 回调修复没有让 asr 出音频。chong 在 Web88 走 OTA 升了 §19 版（40,304,640 B）后，21:31 与 21:32 两次会话仍是 `processed-mic: no real frames for 3s`、`packets=0`，脚本说完开场白 3 秒就退（status 13）。新 tap 已确认装进 mipns（`/proc/<pid>/maps` 里有新 tap，MD5 `84a2cf18…`）、wakeup 回调正常（native-wake serial 继续递增），但 asr 路一帧都没发。**VPM 根本不调 asr 回调——槽位里装了包装函数也没用。** asr 回调不是 OH2P 上可用的音频源；这是 VPM 内部行为，静态逆向看不出来（mipns 是否、何时调 asr，只能运行时验证）。§19 报告里“装了包装函数 asr 音频就能流”的推断是错的，特此纠正。

**修复**：`usr/lib/lx06/xiaoai/processed-mic-read` 换回 arecord 垫片（`arecord -D micboost -f S16_LE -r 16000 -c 1 -t raw -q`，16k 单声道 raw PCM 到 stdout，338 B，SHA256 `a0501a169be53142f8566cf385f3fc7cfeffb9f2eff668654052d6992597cfda`）。垫片就是 `build-clean-rootfs.py` 4c/4c1 原来那版（v10 垫片 + micboost 替换 + 增益注释），与设备上 bind-mount 验证过的 `/data/pmr-shim.sh` 逐字节一致。`build-clean-rootfs.py` 改动：4q 改为断言垫片在位（不再把 rc45 真二进制拷回来——它是 tap 订阅者，tap 不供音频时它一帧都拿不到）；4p 注释补 §20 纠正（tap 音频发布是死代码）；文件头与 4c 旁的注释同步更新。`wake-stack.json` 由第 8 节自动重同步，processed-mic-read 一条改为 `a0501a16…`。

**tap 的定位从此改变**：tap（libvpm-tap.so 新版 `1fadb5f0…`，pns LD_PRELOAD 不动）只负责唤醒事件——wakeup 回调包装 + 官方绑定事件发射（`/tmp/lx06-official-bind-wake` + `/tmp/lx06-native-wake`）。会话音频与唤醒引擎音频都由 arecord 垫片提供。这是 OH2P 的长期架构，直到 VPM asr 有新发现为止；若将来有人证实 asr 回调在某条件下会触发，再回头评估是否恢复真二进制。`vpm-tap-说明-2026-11-28.md` 的“asr 音频”说法已过时（待同步修订）。

**临时验证（已做，走 bind-mount）**：垫片先经 `spk-put.py` 传到设备 `/data/pmr-shim.sh`，`mount --bind` 盖到 `/usr/lib/lx06/xiaoai/processed-mic-read`，不用重启服务（下次会话直接用新 reader）。chong 21:46–21:48 已验证多轮连续对话正常：talk log 里小智连续回答天气、日期等多轮，会话正常结束（`session closed result=0`，不再是 result=13）。**这就是垫片有效的直接证据。**

**其余两件用户反馈（同批定位，21:34）**：
- “系统崩溃”：是 OTA 升级后的正常重启（uptime 5 分钟）+ 一次非致命内核 BUG。pstore `console-ramoops-0` 里 95 秒处 `BUG: sleeping function called from invalid context at mm/slab.h:393`，wpa_supplicant 在 WiFi 认证时触发，SeekWave WiFi 驱动问题，与我们的改动无关；当前启动的 `/tmp/log/messages` 里没有这个 BUG，不复现。Web88 的“异常重启 / 内核崩溃”弹窗读的是 pstore 里的这条旧记录。
- “小爱抢话”：已排除 ubus mediaplayer 停 TTS 指令本身（脚本文件方式执行 rc=0，指令是通的）；把 5 个本地唤醒提示音（`/usr/share/sound-vendor/XiaoMi/wakeup_*.wav`）静音后抢话仍在，说明应答词不是这几个 wav。chong 22:00 定：抢话不失大雅，先用着，不再追。此项关闭，不再投入。

**验证**：从头重建 + mksquashfs，与上一版（§19）镜像 unsquashfs 后 `diff -rq --no-dereference`——**仅 2 处差异**：`/usr/lib/lx06/xiaoai/processed-mic-read`（垫片换回）与 `/usr/lib/lx06/wake-stack.json`（仅 processed-mic-read 一条 SHA 改为 `a0501a16…`）。其余逐字节一致，文件数同为 2213。回归全对：libvpm-tap.so 新版 SHA256 `1fadb5f0…`（MD5 `84a2cf18…`，未动）、webd MD5 `a947d57b…`（board_id 7 版，未动）、`/bin/wakeup.sh` 与 `/usr/lib/lx06/wakeup.sh` 均为 `fb63067a`、7 二进制与 rc45 一致（model-tool MD5 `ec47c9bd…`）、xiaoai-recovery init `039f97ba…` + S71 软链、pns 第 90 行唯一 LD_PRELOAD、asound.conf 含 micboost。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend -comp xz -b 131072 -Xbcj arm -always-use-fragments -tailends -no-xattrs -no-exports`），33,820,672 B（32.25 MB）< 40 MB，SHA256 `b5160760f2693326a10db8d9f66af73ac68c589c519d6c11a907a4c1a9c11fbe`，inode 2213、fragments 233、仅 1 组 id（root:root）。`SHA256SUMS.txt` 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过，oh2p-official-ssh 与 oh2p-official 两份清单都验过）。上一版 rootfs 备份为 `root.squashfs.2026-11-28-2125.bak`（SHA `472e18ab…`）。**注意**：本次 ZIP 重打时 `/tmp`（512 MB tmpfs）空间不够用了一次，改到 `~/workspace/.cache/zipbuild` 下操作才成；以后大 ZIP 别在 /tmp 里解。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,116,224 B，SHA256 `584f36456571572bddce46b95a9a7ca1ed1cbbc0bde5d17f1492d21c471ab8cb`，MD5 `22275bb73971533c9d0786a65f9b23b1`，model=OH2P，rootfs SHA `b5160760…`，kernel SHA `82e66507…`（未动），build 内 verify + 单独 verify 均通过。上一版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-2125.lx06ota`（40,304,640 B，SHA256 `89f91c8c…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,747,805 B，SHA256 `51f0e9b09983c331e04280718b362307ce9cdfe8cf80a601b8a10c431fc44c13`，MD5 `c0420abeb8e3a8cc2da0b8320a014a34`。74 文件，testzip 通过；与上一版逐内容比对仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补 §20 说明），其余 71 个逐字节一致。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-2125.zip`（77,937,202 B，SHA256 `d31572d2…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip，77,747,805 B，MD5 `c0420abe…`）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota，40,116,224 B，MD5 `22275bb7…`）。

**用户下一步**：设备上现在是 §19 的 webd（已认 board_id 7）+ bind-mount 的垫片，OTA 通道是通的。**直接在 Web88 走 OTA 升新版 OTA（40,116,224 B）就行，不用 USB 刷**——升完垫片就进固件了，重启也不丢。升完验一件事：喊“小爱同学”，跟小智多轮对话，确认还跟 bind-mount 时一样正常；顺带重启一次确认垫片仍在（重启后会话还能正常对话即证明）。

**回退**：若新 OTA 有问题，走 Web88 OTA 回 -1213 版 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（SHA256 `ade3d035…`，无 tap；Drive id `1_lMwh1KfnXZrd4fDzZs44Kr1wO7bYN6f`）。不要回 -2013/-2022/-2055 版（都有旧 tap 且是真二进制 reader，asr 零帧的老毛病）。

## 21. 补丁 2026-11-28：webd board_id 门禁漏 "8"——§20 OTA 从 boot1 安装被 422 挡住

**根因（已实锤）**：chong 22:10 在 Web88 走 OTA 升 §20 版（40,116,224 B），安装被 pregate 以 422 拒绝，Web88 前端记为 `install | connection_lost`（20:28 那次 422 也是这么记的——`connection_lost` 就是 422 的前端写法，不是真的断连）。设备当前 `fw_env -g board_id` 返回 **8**，`boot_part`=boot1；webd.log 启动缓存也是 `board_id=8 boot_part=boot1`。`webd.c` 第 6863 行 allowlist 只有 "3"/"5"/"6"/"7"/"10"，没有 "8" → 返回 422 `device_model_unsupported`。这是 §18 的同类问题复发：§18 只加了 "7"，因为当时（20:44）设备在 boot0，board_id 读出来是 7；§19 OTA 装完翻到 boot1，board_id 读出来变成 **8**——board_id 随 boot 槽位变化（boot0=7、boot1=8），原因未深究（可能是 U-Boot env 按槽位读不同字段，或 fw_env 的 fallback 逻辑）。§19 OTA 能成只是因为它是从 boot0 安装、pregate 认 7 就过了；§20 从 boot1 安装、pregate 认 8 就被挡。**教训：board_id 不是定值，allowlist 必须把两个槽位的值都放行。**

**修复**：`webd.c` 第 6863 行 allowlist 加 "8"（与 "3"/"5"/"6"/"7"/"10" 并列），仅此一行，commit `df0e9c3`（librevox-oh2p-installer）。交叉重编 webd（与 §18 同款：gcc-arm-linux-gnueabihf 13.3.0，OpenSSL 1.0.2u 头 + 设备 libssl/libcrypto.so.1.0.0，`scripts/build_webd_standalone.sh`，LX06_FW_VERSION=1.0.0）。新 webd 464,800 B（与 "7" 版同大小），SHA256 `92b3697d0115614fe0d31ccb60e69f025795b0c98469e824f1e34de629927ba1`，MD5 `38ae817481200c8bf55a8f453518ce12`，ARM 32-bit PIE，NEEDED 与 rc45/§18 一致（libssl/libcrypto.so.1.0.0、libc.so.6、libgcc_s.so.1、ld-linux-armhf.so.3），最高 GLIBC 2.22（设备 2.25）。"8" 已进二进制：rodata 里 `board_id_unavailable` 与 `device_model_unsupported` 之间出现 `\x008\x00`（"7" 仍在）；旧版（"7" 版，SHA256 `63102fd6…`）该处无 "8"。新 webd 存为 `clean-rebuild/lx06webd-oh2p-new8`（不覆盖现有的 `lx06webd-oh2p-new` "7" 版）。**注意**：逐字节 diff 与 "7" 版差得很大（.text 差约 157k 字节）——这是加了一个字符串常量后代码/数据地址移位、嵌入的相对地址全变的正常结果；可打印字符串集合逐项比对零差异（1,109 条 = 1,109 条），源码 diff 只有一行，功能除 allowlist 外一致。

**build-clean-rootfs.py**：4s 断言文案同步为 "7"/"8" 双值；新增 4t 断言（装好的 webd 里 `device_model_unsupported` 前 64 字节内必须含 `\x008\x00`），以后重建丢了 "8" 会在 4t 失败。4t 已对新 webd 验过（4s PASS、4t PASS），对旧 "7" 版 webd 验过（4s PASS、4t FAIL，符合预期）。**注意**：4o 的 `_WEBD_SHA` 仍指旧 "7" 版 webd（`63102fd6…`）——本次只交出新 webd 二进制供 bind-mount 上机，**没有**重打 OTA/安装包，也没有把新 webd 换进 4o 的 vendored 文件；下次重打 OTA 前，必须把 `lx06webd-oh2p-new8` 换进 4o（更新 `_WEBD_SHA` 为 `92b3697d…`），否则 4t 会拦住重建（这是断言的本意，不是 bug）。

**设备现状（未动）**：仍在 §19 固件（boot1，webd PID 2595，MD5 `a947d57b…` "7" 版）+ bind-mount 的垫片（/data/pmr-shim.sh），§20 OTA 还没装上。

**下一步（bind-mount 上机 + 重试 OTA）**：把新 webd 传到设备，`mount --bind` 盖到 `/usr/sbin/lx06webd`，重启 webd（或重启 pns/设备），确认新 webd 在跑（MD5 `38ae8174…`），再在 Web88 重试 §20 OTA 上传安装（同一份 40,116,224 B 的包，Drive 上已有，不用重新传）。升完验：喊“小爱同学”跟小智多轮对话（垫片进固件），顺带重启一次确认垫片仍在。**回退**：若新 webd 有问题，`umount /usr/sbin/lx06webd` 恢复 "7" 版再重启 webd（仅 bind-mount 还在时有效）；彻底回退走 Web88 OTA 回 -1213 版（Drive id `1_lMwh1KfnXZrd4fDzZs44Kr1wO7bYN6f`）。

## 22. 补丁 2026-11-28：board_id 变到 9——allowlist 彻底失败，删掉 board_id 门禁，走 USB 重刷

**根因（已实锤）**：§21 的新 webd（认 7/8）经 bind-mount 上机、重启 webd 后，chong 22:24 在 Web88 重试 §20 OTA，安装应答未收到、又卡住，音箱没有重启。设备读数：uptime 5 分钟（重启过），但仍在 §19 固件——processed-mic-read 是 398,576 B 真二进制（MD5 `42de680f…`），不是 §20 的垫片（338 B）；bind-mount 的垫片重启后丢了，脚本音频又断了。`fw_env -g board_id` + webd.log 双确认 board_id 现在是 **9**。变化链：7（boot0，20:44）→ 8（boot1，21:53）→ 9（boot1 重启后，22:24）。**board_id 在 OH2P 上不稳定，每次 OTA/重启都可能变，allowlist 永远追不上**（§18 加 7、§21 加 8、§22 又冒出 9）。allowlist 路线至此终结，不再加值。

**决定**：把 `ota_http_install_pregate` 里的 board_id allowlist 检查整个删掉。机型匹配已由 ota-verify.c 的包 model 检查（LX06||OH2P）保证，这道设备端门禁是多余的。`board_id` 的 fw_env 读取保留（仅作诊断，读失败仍走 503 `board_id_unavailable` 的原有路径），值本身不再作任何门禁。

**修复**：`webd.c` 删掉 `strcmp(board, "3") && … && strcmp(board, "10")` 的 422 拒绝块（commit `37b697f`，librevox-oh2p-installer），源码其余不动（`device_model_unsupported` 只剩两处注释里的提及，不进二进制）。交叉重编 webd（与 §18/§21 同款工具链：gcc-arm-linux-gnueabihf 13.3.0，OpenSSL 1.0.2u 头 + 设备 libssl/libcrypto.so.1.0.0，`scripts/build_webd_standalone.sh`，LX06_FW_VERSION=1.0.0）。新 webd 464,800 B，SHA256 `a4c2db9da3987198c79bd341446b3ca3be07b3a481b531d6813937e8fede390f`，MD5 `b978fd4b87747ea5684fc641b6133a21`，ARM 32-bit PIE，NEEDED 与 rc45/§18 一致（libssl/libcrypto.so.1.0.0、libc.so.6、libgcc_s.so.1、ld-linux-armhf.so.3），最高 GLIBC 2.22（设备 2.25），无 time64/__isoc23 未定义引用。**`device_model_unsupported` 在新二进制里出现 0 次**（旧版含该错误串）；其余错误串保留（`board_id_unavailable` 读失败诊断、`boot_slot_unavailable`、`boot_part_unavailable`）。长字符串（≥8 字符）比对：唯一有意义的差异就是删掉了 `{"ok":false,"error":"device_model_unsupported"}`，其余差异全是地址移位带来的机器码碎片（与 §21 同类现象）。新 webd 存为 `clean-rebuild/lx06webd-oh2p-noboardid`（旧 "7" 版 `lx06webd-oh2p-new` 与 "8" 版 `lx06webd-oh2p-new8` 保留未动）。

**build-clean-rootfs.py**：4o 的 vendored webd 换成新版（`lx06webd-oh2p-noboardid`，`_WEBD_SHA` 更新为 `a4c2db9d…`）；4s/4t 改写为**缺席断言**：装好的 webd 里必须**不含** `device_model_unsupported`，否则重建失败（旧的 "7"/"8" 在位断言已废止，§21 末尾“下次重打前把 new8 换进 4o”的待办由本次一并解决，不再是 new8）。py_compile 通过；4s 已对新 webd 验过（PASS）。

**验证**：从头重建 + mksquashfs，与 §20 镜像 unsquashfs 后 `diff -rq --no-dereference`——**仅 2 处差异**：`/usr/sbin/lx06webd`（新版）与 `/usr/lib/lx06/wake-stack.json`（仅 webd 一条 SHA 改为 `a4c2db9d…`，其余 65 条一致）。回归全对：processed-mic-read 垫片 338 B、SHA256 `a0501a16…`（未动）、libvpm-tap.so `1fadb5f0…`（未动）、`/bin/wakeup.sh` 与 `/usr/lib/lx06/wakeup.sh` 均为 `fb63067a`、7 二进制与 rc45 一致、xiaoai-recovery init + S71、pns 第 90 行唯一 LD_PRELOAD、asound.conf 含 micboost。SHA256SUMS.txt 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过，oh2p-official-ssh 与 oh2p-official 两份清单都验过）。

**新固件**：`oh2p-official-ssh/root.squashfs` 重建（mksquashfs 4.6.1，`-noappend -comp xz -b 131072 -Xbcj arm -always-use-fragments -tailends -no-xattrs -no-exports`），33,820,672 B（与 §20 同大小），SHA256 `d0e76ac7986a3a1b48f419f40eb4ebb641c6c37715efb51f6965f7ed11270b94`。上一版 rootfs 备份为 `root.squashfs.2026-11-28-2224.bak`（SHA `b5160760…`，§20 版）。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,116,224 B，SHA256 `9dd3beb7d1d2ce872a63e101ed3be0b96a62d9366f884f6d2d382812819972da`，MD5 `dd77131e838e8950d97b3066fe3669f8`，model=OH2P，rootfs SHA `d0e76ac7…`，kernel SHA `82e66507…`（未动），build 内 verify + 单独 verify 均通过。上一版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-2224.lx06ota`（40,116,224 B，SHA256 `584f3645…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,748,285 B，SHA256 `0c0d485a776445575d75517954ec90368bcf0ce22631fa65682a17bd4434de95`，MD5 `78289a3ba46e8a03781e35cd7280a1ba`。74 文件，testzip 通过；与上一版逐内容比对仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补 §22 说明），其余 71 个逐字节一致。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-2224.zip`（77,747,805 B，SHA256 `51f0e9b0…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip，77,748,285 B，MD5 `78289a3b…`）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota，40,116,224 B，MD5 `dd77131e…`）。

**用户下一步（USB 重刷，不走 OTA）**：设备上现在是 §19 的 webd（只认 board_id 7）+ 重启后已丢的 bind-mount，OTA 通道已被 board_id 9 堵死，**必须用新安装包 USB 重刷一次**（Drive 上同文件 id 的新包）。重刷后固件即含无门禁的新 webd + 垫片，此后 OTA 不再被 board_id 挡。重刷后验：① 喊“小爱同学”，跟小智多轮对话（垫片进固件）；② 重启一次，确认会话仍正常（垫片重启不丢）；③ 再走一次 Web88 OTA（新 OTA 同款）确认 OTA 通道已通。**回退**：若新包有问题，走 Web88 OTA 回 -1213 版 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（SHA256 `ade3d035…`，无 tap；Drive id `1_lMwh1KfnXZrd4fDzZs44Kr1wO7bYN6f`）。不要回 -2013/-2022/-2055 版（都有旧 tap 且是真二进制 reader，asr 零帧的老毛病）。

**教训**：board_id 在 OH2P 上不是设备常量，是随 boot 槽位/重启变化的量——任何按 board_id 值做门禁的设计在 OH2P 上都不成立。机型校验只应认 OTA 包的 model 字段，不应再认设备端 board_id。

## 23. 补丁 2026-11-28：Web88 删“小智配置”按钮（移植者遗留的死按钮）

**问题**：Web88 顶栏有个“小智配置”按钮，点开直达 `:8888`（小智客户端配置页）。OH2P 上根本没有这个页面——小智客户端不在 OH2P 上跑 :8888 配置页，按钮是死的。

**来源核实**：该按钮是移植别人的安装包时带进来的遗留，不是 DB-C 的东西。DB-C rc45 源包的 Web88 页（`~/workspace/ota/oh2p/rc45-page.html` 与 `lx06rc45-rootfs/usr/lib/lx06/web/index.html`）grep `xiaozhiConfigButton` / `8888` / `小智配置` 均为 **0 处**。移植者那版页（§8 曾记“与 LX06 现网页 diff 只剩 5 处品牌/按钮差异”，其中一处就是这个按钮）把它带了进来，干净重拼时沿用了移植者页的这处，一直没人删。

**删除位置**（`~/workspace/ota/oh2p/librevox-oh2p-page.html`，源文件已改好后重打，本节只重打不改页面）：
- 按钮 HTML（原 741–744 行）删除；
- 配套 JS IIFE（原 4019–4027 行，含 `/* OH2P：直达小智客户端配置页…8888…*/` 注释）删除。
删后文件里 `xiaozhiConfigButton`、`8888`、`小智配置` 均为 0 次；顶栏只剩四钮：修改密码 / 固件升级 / 重启小爱 / 退出登录。新页面 SHA256 `ce75fb26f08ef5b0aa6c8311a775edaf5f185edb9f73bdc821972fa4733c4933`。

**重打**：`build-clean-rootfs.py` 从头重建（第 105 行从源文件重拷页面，wake-stack.json 自动同步新 SHA；py_compile 与 4s 断言——webd 不含 `device_model_unsupported`——均通过），mksquashfs 4.6.1 `-noappend -comp xz -b 131072 -Xbcj arm -always-use-fragments -tailends -no-xattrs -no-exports` 重打 `stage/oh2p-official-ssh/root.squashfs`。其余文件、webd、tap、垫片均未动。

**验证**：新 root.squashfs unsquashfs 后与 §22 镜像 `diff -rq --no-dereference`——**仅 2 处差异**：`usr/lib/lx06/web/index.html`（新页面）与 `usr/lib/lx06/wake-stack.json`（仅 index.html 一条 SHA `ef03eea7…` → `ce75fb26…`，其余 65 条一致）。解开的新 index.html 里 `xiaozhiConfigButton` 与 `:8888` 出现 0 次，顶栏四钮齐全。回归全对：processed-mic-read 垫片 338 B、SHA256 `a0501a16…`；libvpm-tap.so `1fadb5f0…`；webd `a4c2db9d…`、不含 `device_model_unsupported`；`/bin/wakeup.sh` 与 `/usr/lib/lx06/wakeup.sh` 均为 `fb63067a`。`SHA256SUMS.txt` 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过，oh2p-official-ssh 与 oh2p-official 两份清单都验过）。上一版 rootfs 备份为 `root.squashfs.2026-11-28-2250.bak`（SHA `d0e76ac7…`，§22 版）。

**新固件**：`oh2p-official-ssh/root.squashfs`，33,820,672 B（与 §22 同大小）< 40 MB，SHA256 `c87a1a8bcf354aa3ee4d1420cd211ada3732aa65cf8b7c7935c2ab82b546e682`。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,116,224 B，SHA256 `f85cc43220e0dca983f25ebda94821487d11fe05ea616129b56b0a67e2661287`，MD5 `424e3307f17d47dd5ee23382c0c9a0f2`，model=OH2P，rootfs SHA `c87a1a8b…`，kernel SHA `82e66507…`（未动），build 内 verify + 单独 verify 均通过。上一版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-2250.lx06ota`（40,116,224 B，SHA256 `9dd3beb7…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,748,301 B，SHA256 `6f9a699877dc20deebebd635655cfb5573b937f27d406d214c4e6d0bdff5d54a`，MD5 `169a35046be406238f4a670e4a205f8b`。74 文件，`testzip` 通过；与上一版逐内容比对仅 3 处不同（新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补 §23 说明），其余 71 个逐字节一致。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-2250.zip`（77,748,285 B，SHA256 `0c0d485a…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip，77,748,301 B，MD5 `169a3504…`）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota，40,116,224 B，MD5 `424e3307…`）。

**用户下一步（与 §22 相同，USB 重刷）**：设备上仍是 §19 固件 + board_id 9 堵死的 OTA 通道，**必须用新安装包 USB 重刷一次**（Drive 上同文件 id 的新包）。重刷后 Web88 顶栏不再有“小智配置”按钮；其余验 §22 的三件事（多轮对话、重启后会话正常、再走一次 Web88 OTA 确认通道已通）。**回退**：同 §22，走 Web88 OTA 回 -1213 版 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（SHA256 `ade3d035…`，无 tap；Drive id `1_lMwh1KfnXZrd4fDzZs44Kr1wO7bYN6f`）。

## 24. 补丁 2026-11-28：OH2P 型号口径——安装器/固件/脚本全部按 OH2P（chong 22:51 拍板 exe 按型号命名）

**口径**：安装器 exe 按型号命名，OH2P 包用 `OH2PInstaller.exe`，原先的中性名 `LibreVoxInstaller.exe` 作废。OH2P 分支所有用户可见与内部文案一律用 OH2P，不再用 LibreVox 中性名，也不用 LX06。LX06 分支未动。

**源码**：`~/workspace/ota/repo` 分支 `librevox-oh2p-installer`，基底 37b697f → 新提交 8e37b55（10 文件，26 增 45 删；另附临时分支 `oh2p-modelname-wip`，已合入后删除——注：实际操作在 worktree `/tmp/oh2p-modelname-wt` 上做，因主树正被并行任务（LX06 口径 + 删按钮重打）占用、分支来回切换）：
- U4：`main.go:25` 窗口标题、`app.go:85` 启动日志、`web/index.html:6` title、品牌（brand-mark）、页脚戳（footerStamp + setFooterStamp）：`LibreVox 一键刷机工具` → `OH2P 一键刷机工具`；`main.go:51,53` 临时/缓存目录 → `OH2PInstaller`；`webview_windows.go:110` 退出提示 → `结束 OH2PInstaller.exe`。
- U8：安装器去掉休眠 LX06 卡片（`web/index.html` 两张静态卡 + `firmwareNames` 的 LX06 项 + `app.go:109-110` 的 LX06 规格），只留 OH2P 卡片；相关注释同步改 OH2P。
- I1/I2：`init_provision.go:92`、`ssh_provision.go:57` 烘焙注释 `LX06 一键刷机工具生成` → `OH2P 一键刷机工具生成`。
- I3：`log_recv.go` 防火墙规则名/自检页/`POST /log` 文案 `LX06 日志接收 87` → `OH2P 日志接收 87` 等 4 处。
- I4：`driver_payload_windows.go:37` 驱动解包前缀 `LX06-WC-` → `OH2P-WC-`。
- I12：`flash_bake.go:112,148` `# generated by LibreVoxInstaller` → `# generated by OH2PInstaller`。
- I13：`kws/lx06-installer/README.txt` 运行入口 → `OH2PInstaller.exe`（其余上游旧文案未动，该文件不在 ZIP 内）。
- U3：Go 构建 `-o OH2PInstaller.exe`（7,806,464 B，SHA256 `8828a5c5…`）；exe 内 `LibreVoxInstaller`/`LX06Installer` 0 次，`OH2P 一键刷机工具` 5 次、`OH2P 官方固件` 7 次。

**仓库外文件**：
- U1：`~/workspace/ota/oh2p/librevox-oh2p-page.html:731` 顶栏型号徽标 `LX06` → `OH2P`（只改这一行；按钮删除是 §23 的改动，未动）。
- I5/I6：`lx06-watchdog.sh:51` crash-log 头、`ssh-diag.sh:28` `LX06-DIAG` → OH2P。两文件是 rc45 覆盖层（RC45-IDENTICAL），共享树不能改（LX06 也用），故在 `build-clean-rootfs.py` 新增 4c2 步打补丁（带断言）；§8 wake-stack resync 自动同步新 SHA。
- I7/I8：`脚本/chatgpt_account.sh:425` 应用显示名、`grok_account.sh:387` User-Agent → OH2P。两包脚本同源（与 LX06 包逐字节相同），故不改共享源，OH2P 覆盖副本在 `~/workspace/ota/oh2p-installer/scripts-oh2p/`（8 个脚本，改 3 个：chatgpt/grok/deepseek——deepseek_account.sh:495 的 `LX06-XiaoAI-WebAdmin/DeepSeek-login-test` UA 同类改 OH2P，清单外顺手修）。共享 staging `~/workspace/ota/pkg-work2/脚本/` 已还原为 LX06 原版（与 rc45 逐字节一致），并核实并行 LX06 任务刚打的 LX06 包脚本无 OH2P 污染。
- I9 未修：`脚本/xz_watch.sh:5837`（及同款 5637）小智注册 payload `"board":{"type":"lx06"}` 保留。核实：脚本内无 board-type 取值逻辑/有效值列表；小智官方 ota.md（78/xiaozhi-esp32 docs/ota.md §2.2/§5）称 board 是“Stable board identity”，“Board identity is part of OTA compatibility”，User-Agent 是 board/version 的 fallback；但实际走的是托管端 `api.tenclass.net/xiaozhi/ota/`（闭源），无公开 allowlist，无法确认其认不认 `oh2p`，改坏会断小智绑定（6 位码 + token 两处调用都走同一 payload）。按任务口径：无法确认则不硬改。
- I11：`oh2p-official-ssh/SOURCE.txt` 的 LX06 提及是来源说明（Overlay rc45、no LX06 tap 等），属实，保留；另补 §24 说明一段。

**验证**：
- jsdom：LX06 原版安装器 copy-test 20/20（LX06 分支，未动）；OH2P 安装器 copy-test（新 `installer-copy-test-oh2p.cjs`，桩按真实后端补 `ssh/model/name/desc` 字段）20/20；OH2P fix-check（已按新口径更新，标题 OH2P、无 LX06 卡片定义、页脚戳 `OH2P · 1.0.0`）15/15；Web88 清单 27/27；Web88 自检 29/29（自检脚本 `web88-selftest-2026-11-28.js` 的“页面标题”断言原只认 `LibreVox WebAdmin`，OH2P 页意定标题是 `LibreVox · OH2P`，已放宽为两认，LX06 自检仍 29/29）。
- 新 root.squashfs unsquashfs 后与 §23 镜像 `diff -rq`——**仅 4 处差异**：`usr/lib/lx06/web/index.html`（徽标行）、`lx06-watchdog.sh`（1 行）、`ssh-diag.sh`（1 行）、`wake-stack.json`（仅 index.html + watchdog 两条 SHA）。回归全对：webd `a4c2db9d…`、不含 `device_model_unsupported`；`/bin/wakeup.sh` 与 `/usr/lib/lx06/wakeup.sh` 均为 `fb63067a`；processed-mic-read 垫片 338 B、SHA256 `a0501a16…`；libvpm-tap.so `1fadb5f0…`；asound.conf 含 micboost；S70/S71 齐全。`SHA256SUMS.txt` 已同步（3 字段 LX04 格式 CRLF，Go `preflightPackage` 解析模拟通过）。上一版 rootfs 备份为 `root.squashfs.2026-11-28-1500.bak`（SHA `c87a1a8b…`，§23 版）。

**新固件**：`oh2p-official-ssh/root.squashfs`，33,820,672 B（与 §23 同大小）< 40 MB，SHA256 `bbabe19185e8d62f5e37ca50bedabe73390e68bea305eb1942dae97c73d14114`。

**新 OTA**：`LibreVox-1.0.0-OH2P.lx06ota`，40,116,224 B，SHA256 `cf7a77c9f0b23d050051aa27083b9bfc2503b82ea100b7ed5b366f890ae8c1dc`，MD5 `e345ce2c71612a7f634b71bd8b09da5c`，model=OH2P，rootfs SHA `bbabe191…`，kernel SHA `82e66507…`（未动），build 内 verify + 单独 verify 均通过。上一版备份为 `LibreVox-1.0.0-OH2P-2026-11-28-2251.lx06ota`（40,116,224 B，SHA256 `f85cc432…`）。

**新安装包**：`LibreVox-1.0.0-OH2PInstaller.zip`，77,748,725 B，SHA256 `511f7442c33f9e881146eacfd5e921e0b292056d0540c357afbecf8bce802243`，MD5 `35bff0ed8ad641f6965d85046447c437`。74 文件，`testzip` 通过；与上一版逐内容比对仅 8 处不同（exe 改名 OH2PInstaller.exe、README、新 root.squashfs、新 SHA256SUMS.txt、SOURCE.txt 补 §24 说明、3 个脚本），其余 66 个文件逐字节一致。上一版备份为 `LibreVox-1.0.0-OH2PInstaller-2026-11-28-2251.zip`（77,748,301 B，SHA256 `6f9a6998…`）。

**Drive 核对（大小+MD5 均与本地一致）**：
- 安装包：同一文件 id `1t5bei5RIjZC_kAcb8JZt3pb6gMyXSSxR`（OH2P刷机包.zip，77,748,725 B，MD5 `35bff0ed…`）。
- OTA：同一文件 id `1Hua1ef-AWrMzZVd_UqZ3LfB9tXk20KbA`（LibreVox-1.0.0-OH2P.lx06ota，40,116,224 B，MD5 `e345ce2c…`）。

**用户下一步（与 §22/§23 相同，USB 重刷）**：设备上仍是 §19 固件 + board_id 9 堵死的 OTA 通道，**必须用新安装包 USB 重刷一次**（Drive 上同文件 id 的新包）。重刷后 Web88 顶栏型号徽标为 OH2P、无“小智配置”按钮、安装器为 OH2PInstaller.exe；其余验 §22 的三件事（多轮对话、重启后会话正常、再走一次 Web88 OTA 确认通道已通）。**回退**：同 §22，走 Web88 OTA 回 -1213 版 `LibreVox-1.0.0-OH2P-2026-11-28-1213.lx06ota`（SHA256 `ade3d035…`，无 tap；Drive id `1_lMwh1KfnXZrd4fDzZs44Kr1wO7bYN6f`）。

**LX06 侧同批修复（分支 `librevox-1.0.0`，commit `00540d1`，14 文件）：** 口径同上，LX06 包用 `LX06Installer.exe`。修：U2 型号行→`未自动识别 · 请按实际型号选包`；U4 窗口标题 `小爱音箱Pro LX06 一键刷机工具`→`LX06 一键刷机工具`（去混搭名），页面标题/副标同步；U5 卡片名→`LX06 官方固件` / `LX06 官方固件 + SSH`；U6 README 标题加 `（LX06）` 并加 `本包用于小米 AI 音箱 LX06，不要用于 OH2P。`；U7 固件目录 `official/`→`lx06-official/`、`official-ssh/`→`lx06-official-ssh/`（app.go 包 ID、页面引用、SHA256SUMS 同步）；U8 确认单型号、全文零 OH2P；I10 注释 `LX04-style`→`LX06-style`。jsdom 安装器 20/20、Web88 清单 27/27、自检 29/29；OTA 本次未动设备固件，与现版逐字节一致（SHA256 `953f88c0…`）。新安装包 `LibreVox-1.0.0-LX06Installer.zip`，94,567,606 B，SHA256 `f8a2a70d64cd8001bd6b2aab5880a75f75f2bc765739716ba5d63979f25fd21b`，MD5 `aa8b55ac73e0628d67b316601f9d141e`，80 文件（与 v3 比仅 exe + README 内容变、两固件目录改名）；Drive 覆盖 id `1BZdk2MPjDgUOFE3YQWqtphIYIo40gqHZ`（大小+MD5 已核对）；LX06 OTA 新建 Drive 文件 id `1KzxfuGksjo7B989J_7hIZ5isZOS9TYT-`（47,767,552 B，MD5 `ca2964e23d92df03314b9af79254ae0b`，与本地一致；原先 Drive 上无 LX06 OTA）。手册 `:60`、`:144` 的 `LX06Installer.exe` 与口径一致，未重出。
