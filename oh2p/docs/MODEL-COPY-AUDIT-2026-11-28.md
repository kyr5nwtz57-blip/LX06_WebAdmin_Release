# 型号 / 文案全量核对报告 — LibreVox 1.0.0（LX06 + OH2P）

- 日期：2026-11-28
- 触发：chong 2026-11-28 22:45 亲口要求（§22 包 USB 重刷 + OTA 后健康检查通过，下一步查型号/文案）
- 核对对象：
  - LX06 包：`~/workspace/ota/LibreVox-1.0.0-LX06Installer.zip`（94,567,327 B，80 文件）+ `~/workspace/ota/LibreVox-1.0.0.lx06ota`（47,767,552 B）；源码 `~/workspace/ota/repo` 分支 `librevox-1.0.0` @ 8e93844
  - OH2P 包：`~/workspace/ota/LibreVox-1.0.0-OH2PInstaller.zip`（77,748,285 B，§22 版，74 文件）+ `~/workspace/ota/LibreVox-1.0.0-OH2P.lx06ota`（40,116,224 B）；源码同 repo 分支 `librevox-oh2p-installer` @ 37b697f；构建树 `~/workspace/ota/oh2p-installer/`
  - 手册：`~/workspace/goals/overseas-xiaomi-speaker-mod-gemini-gpt/files/librevox-manual-1.0.0/librevox-manual-1.0.0-final.html`（LX06 8 页手册源文件）
- 方法：只读核对，未改任何文件。分支内容用 `git show <分支>:` / `git grep <分支>` 读（未 checkout）；ZIP 用 Python zipfile 列名 + 抽小文件；OTA 读文件头；exe 用 strings/grep 扫。
- **结论先行：共 8 项用户可见问题（其中 3 项高严重）+ 13 项内部问题。最严重的是两处：① OH2P 的 Web88 页顶栏型号徽标写着 LX06（每次登录都看到）；② LX06 安装器的“已连接设备”栏硬编码“小米 AI 音箱 LX06”（就是 2026-11-28 16:06 那起前科的同类，LX06 分支上一直没改）。另有一处口径冲突需 chong 拍板（见 §4）：LX06 分支仍走“LX06Installer”型号名，OH2P 分支已走“LibreVoxInstaller”中性名，两边互不一致，无论按哪条口径都得改一边。**

---

## §1 用户可见问题（8 项，按严重度排序）

| # | 位置 | 当前文案（原文） | 应改成 | 严重度 / 类别 |
|---|---|---|---|---|
| U1 | OH2P 包 — Web88 页面 `~/workspace/ota/oh2p/librevox-oh2p-page.html:731`（即发货固件 `usr/lib/lx06/web/index.html:731`，逐字节相同） | `<span class="device-chip"><i></i>LX06</span>`（管理页顶栏常驻型号徽标，无 JS 改写它） | `OH2P`（或按型号动态填） | **误导客户高 / 用户可见** |
| U2 | LX06 包 — 安装器界面 `kws/lx06-installer/web/index.html:191`（分支 `librevox-1.0.0`） | 已连接设备卡片：`型号 / 小米 AI 音箱 LX06`（硬编码写死，安装器并不检测型号） | 与 OH2P 分支一致：`未自动识别 · 请按实际型号选包` | **误导客户高 / 用户可见** |
| U3 | 两包 — 安装器 exe 文件名 | LX06 包：`LX06Installer.exe`；OH2P 包：`LibreVoxInstaller.exe`（两包 exe 名不同；ZIP 名分别是 `LibreVox-1.0.0-LX06Installer.zip` / `LibreVox-1.0.0-OH2PInstaller.zip`） | 两边统一（见 §4 口径抉择：要么都改 `LibreVoxInstaller.exe`，要么都按型号命名） | **误导客户高 / 用户可见**（双型号客户会看到两个不同名字的安装器；且手册写 `LX06Installer.exe`，改名后手册须同步） |
| U4 | LX06 包 — 安装器品牌与标题（分支 `librevox-1.0.0`） | `web/index.html:6` `<title>LibreVox LX06 安装工具</title>`；`:175` 品牌副标 `LX06 安装工具`；`main.go:25` 窗口标题 `小爱音箱Pro LX06 一键刷机工具`；`app.go:84` 启动日志 `LX06 一键刷机工具启动 v%s` | 与 OH2P 分支一致的中性名：`LibreVox 一键刷机工具` / `一键刷机工具` / `LibreVox 一键刷机工具启动 v%s`（见 §4） | **误导客户高 / 用户可见**（OH2P 分支对应位置已全是中性名：`main.go:25` `LibreVox 一键刷机工具`、`app.go:85` `LibreVox 一键刷机工具启动 v%s`、`web/index.html:6` `LibreVox 一键刷机工具`） |
| U5 | LX06 包 — 刷机包卡片名缺型号 | `app.go:105` `"官方固件"`、`app.go:106` `"官方固件 + SSH"`；`web/index.html:243` `<h2>官方固件 + SSH</h2>`、`:251` `<h2>官方固件</h2>`、`:332` `开始刷写 · 官方固件 + SSH`、`:357` `firmwareNames={official:'官方固件','official-ssh':'官方固件 + SSH'}` | `LX06 官方固件` / `LX06 官方固件 + SSH`（与 OH2P 分支的卡片名 `LX06 官方固件` / `OH2P 官方固件` 对齐） | 中 / 用户可见 |
| U6 | LX06 包 — `README.txt` 缺型号与防错警告 | 标题 `LibreVox 一键刷机包 1.0.0`（无型号）；正文只写 `完整解压后运行 LX06Installer.exe。`；无“本包用于 LX06，不要用于 OH2P”警告 | 标题加 `（LX06）`；加一句 `本包用于小米 AI 音箱 LX06，不要用于 OH2P。`（与 OH2P 版 README 对齐，后者有 `本包用于小米智能音箱 OH2P（超级小爱款），不要用于 LX06。`） | 中 / 用户可见 |
| U7 | LX06 包 — 固件目录名无型号前缀 | ZIP 内 `official/`、`official-ssh/`；`app.go:105–106` 包 ID `"official"` / `"official-ssh"` | `lx06-official` / `lx06-official-ssh`（与 OH2P 包的 `oh2p-official` / `oh2p-official-ssh` 对齐；目前两包解压后目录名若放一起会重名混淆） | 低 / 用户可见（解压目录） |
| U8 | 两包 — 安装器型号结构不一致 | LX06 安装器是单型号（全文无 OH2P，无 OH2P 卡片）；OH2P 安装器是双型号（LX06 + OH2P 四张卡片，缺失的包整张隐藏，`renderPackageMeta` + `app.go` 缺失包不进 `/api/status`） | 二选一并统一：要么 LX06 安装器也做成双型号（含休眠 OH2P 卡片），要么 OH2P 安装器也只留 OH2P 卡片 | 中 / 用户可见（架构级） |

### U1 补充（OH2P Web88 徽标）
- OH2P 页面其余型号处全部正确：`:8` `<title>LibreVox · OH2P</title>`、`:712` 登录提示 `设备型号 OH2P · 首次刷机默认密码 DB_COOPER · 仅局域网访问`、`:996` `OH2P 固件升级`、`:999` `设备型号 <b>OH2P</b>（小米智能音箱 Pro 2025）`。唯独 `:731` 的徽标漏改，与同页三处 OH2P 自相矛盾。
- 根因：OH2P 页面源文件 `~/workspace/ota/oh2p/librevox-oh2p-page.html` 本身就是从 LX06 页改的，改标题/登录提示/升级弹窗时漏了徽标这一处；`build-clean-rootfs.py:105` 原样拷该文件进固件，漏改一路带进发货固件。
- LX06 分支的同行（`kws/lx06-installer/hooks/webd/index.html:731`）也是 `<span class="device-chip"><i></i>LX06</span>`，在 LX06 包里是正确的，不用动。

### U2 补充（LX06 安装器硬编码型号）
- OH2P 分支的同位置（`web/index.html:191`）已是 `未自动识别 · 请按实际型号选包`（commit e83d702 的修复）。LX06 分支从未同步该修复，仍硬编码 `小米 AI 音箱 LX06`。
- 影响：LX06 安装器接上 OH2P 设备时，“已连接设备”栏仍会显示“小米 AI 音箱 LX06”，与 2026-11-28 16:06 截图事件完全同类。

### U4 补充（窗口标题里的“小爱音箱Pro LX06”）
- LX06 分支 `main.go:25` 窗口标题是 `小爱音箱Pro LX06 一键刷机工具`。手册对 LX06 的定名是“小米 AI 音箱 LX06（黑色圆柱款）”，而“Pro”是 OH2P 的线名（小米智能音箱 Pro 2025）。`小爱音箱Pro LX06` 是两个型号名的混搭，建议随 U4 一并改成中性名，顺带消除歧义。

---

## §2 内部问题（13 项，用户平时看不到，但 SSH / 日志 / 防火墙里会露馅）

| # | 位置 | 当前文案（原文） | 应改成 | 严重度 / 类别 |
|---|---|---|---|---|
| I1 | OH2P 包 — `kws/lx06-installer/init_provision.go:92`（分支 `librevox-oh2p-installer`，重点留白①） | `# LX06 一键刷机工具生成（#lx06-init-hook）——开机自启引导，请勿手工修改` | `# LibreVox 一键刷机工具生成（#lx06-init-hook）——开机自启引导，请勿手工修改` | 内部低 / 设备文件（半可见） |
| I2 | OH2P 包 — `kws/lx06-installer/ssh_provision.go:57`（分支 `librevox-oh2p-installer`，重点留白②） | `# LX06 一键刷机工具生成（#lx06-ssh-hook）——请勿手工修改` | `# LibreVox 一键刷机工具生成（#lx06-ssh-hook）——请勿手工修改` | 内部低 / 设备文件（半可见） |
| I3 | OH2P 包 — `kws/lx06-installer/log_recv.go:85,87,110,136`（分支 `librevox-oh2p-installer`） | 防火墙规则名 `name=LX06 日志接收 87`；`POST /log — LX06 设备日志接收端`；`LX06 日志接收端运行中（端口 87）。` | `LibreVox 日志接收 87` / `LibreVox 设备日志接收端` / `LibreVox 日志接收端运行中…` | 内部低 / 半可见（Windows 防火墙规则列表、http://本机:87/ 自检页） |
| I4 | 两包 — `kws/lx06-installer/driver_payload_windows.go:37`（两分支相同） | `os.MkdirTemp(system, "LX06-WC-")`（%TEMP% 下驱动解包临时目录名前缀） | `"LibreVox-WC-"` | 内部低 / 文件系统可见 |
| I5 | OH2P 包 — 固件 `clean-rootfs/usr/lib/lx06/lx06-watchdog.sh:51` | `echo "=== LX06 watchdog crash log … ==="`（写 crash 日志，Web88 日志页可看到） | `=== LibreVox watchdog crash log … ===`（或 OH2P） | 内部低 / 日志可见 |
| I6 | OH2P 包 — 固件 `clean-rootfs/usr/lib/lx06/ssh-diag.sh:28` | `echo "=== LX06-DIAG ==="`（诊断推送日志头） | `=== LibreVox-DIAG ===`（或 OH2P） | 内部低 / 日志可见 |
| I7 | 两包 — ZIP 内 `脚本/chatgpt_account.sh:425`（两包逐字节相同） | `put app 'LX06 XiaoAI WebAdmin'`（OAuth `agent_name_hint`，ChatGPT 授权页的应用显示名） | `'LibreVox XiaoAI WebAdmin'`（仅显示名；改前确认 OpenAI 侧无硬编码校验） | 内部低 / 半可见（第三方授权页） |
| I8 | 两包 — ZIP 内 `脚本/grok_account.sh:387`（两包逐字节相同） | User-Agent `LX06-XiaoAI-WebAdmin/experimental (Linux; armv7l)`（发给 xAI 的 HTTP 头） | `LibreVox-XiaoAI-WebAdmin/experimental (Linux; armv7l)`（改前确认 xAI 侧无校验；只进服务端日志，客户不可见） | 内部低 / 服务端 |
| I9 | 两包 — ZIP 内 `脚本/xz_watch.sh:5837`（两包逐字节相同） | 小智 OTA 注册 payload `"board":{"type":"lx06",…}` + `-H 'User-Agent: lx06/1.0.0'`（发给小智服务器的设备型号） | `"board":{"type":"oh2p",…}` 仅 OH2P 包；LX06 包保留（或两包统一由变量决定） | 内部低 / 服务端（OH2P 设备向小智自报 LX06，技术上不准确） |
| I10 | LX06 包 — `kws/lx06-installer/app.go:97` 注释（分支 `librevox-1.0.0`） | `// Firmware packages: official + official-ssh (LX04-style package dirs).`（出现第三个型号名 LX04） | `LX06-style` 或删掉型号词 | 内部低 / 源码注释 |
| I11 | OH2P 包 — ZIP 内 `oh2p-official-ssh/SOURCE.txt`（构建来源说明） | 全文多次出现 LX06（如 `Overlay: DB-C LX06_WebAdmin_Release rc45`、`no LX06 processed-mic tap`、`LX06-only` 等，属实情说明） | 可保留（来源说明文件，客户正常路径不会打开）；若追求“包内零 LX06”，可把型号词换成“上游” | 内部低 / 包内文档 |
| I12 | LX06 包 — `kws/lx06-installer/flash_bake.go:112,148`（分支 `librevox-1.0.0`） | `# generated by LX06Installer — read by /usr/lib/lx06/ssh.sh on first boot` / `# generated by LX06Installer — S70 watchdog reads before reboot`（写进设备端配置文件） | 若走中性口径则改 `LibreVoxInstaller`（OH2P 分支已改）；若走分立口径则保留 | 内部低 / 设备文件（见 §4） |
| I13 | 源码内 — `kws/lx06-installer/README.txt:1,3`（两分支均有，不在 ZIP 内） | `LX06 一键刷机包 V20261127.2-rc39` / `运行 LX06Installer.exe` | `LibreVox 一键刷机包 …` / `运行 LibreVoxInstaller.exe`（或按 §4 口径） | 内部低 / 仓库文档（本次不构成 shipped 问题；若构建脚本某天把它打进包即成误导） |

### I1 / I2 补充（两处留白的可见性，重点核对结论）
- **两处都仍在，一字未改。** 且都会写进设备生成的文件里：
  - ① `init_provision.go:92`：`buildInitLauncher()` 生成文本，经 `init_provision.go:119` 由 SSH 写进设备 **`/data/lx06-init/launcher.sh`**（刷机后 SSH provisioning 步骤，非 squashfs 烘焙——`clean-rootfs/` 全树 grep `一键刷机工具生成` 为 0 处，佐证它不在镜像内，是刷机时现生成的）。
  - ② `ssh_provision.go:57`：`buildProbeScript()` 生成文本，经 `ssh_provision.go:187` 生成、`:140` 文件集由 SSH 写进设备 **`/data/lx06-ssh/probe.sh`**。
  - 已编好的 `LibreVoxInstaller.exe` 内 `LX06 一键刷机工具生成` 出现 2 次，正是这两处。
- **用户可见性：平时不可见。** 不在 Web88 页面、不在安装器日志/弹窗里；只有 SSH 进设备 `cat` 这两个文件时才看到。客户正常使用路径碰不到，但一次排障 SSH 就会露馅，且 OH2P 设备文件头写 LX06 与“同一产品、型号统一”相悖，建议顺手改成 LibreVox（纯注释行，零风险）。
- LX06 分支的同两处也是 `# LX06 一键刷机工具生成`，在 LX06 包里是正确的；只有 OH2P 分支需要改。

---

## §3 已核对无问题的位置（供备查）

| 位置 | 结论 |
|---|---|
| LX06 包 ZIP 文件名/目录名 | `OH2P` 0 处；含 `LX06` 的文件名仅 `LX06Installer.exe`（LX06 包内恰当）。其余顶层文件均为中性名。 |
| LX06 包安装器 UI（`web/index.html`） | `OH2P` 0 处；`LX06` 仅 4 处（标题、品牌副标、型号行、内部键 `lx06.pageZoom`），除 U2 的型号行外均恰当。 |
| OH2P 包安装器 UI（`web/index.html`） | 运行时无问题：LX06 卡片（`:243`、`:251`、`:373` `firmwareNames`）因本 ZIP 无 `official/`、`official-ssh/` 而整张隐藏（`renderPackageMeta` + `app.go` 缺失包不进 `/api/status`）；默认 `sshModalPkg='oh2p-official-ssh'`；标题/品牌中性；型号行 `:191` 为 `未自动识别 · 请按实际型号选包`。LX06 卡片是休眠的双型号设计，若误放 LX06 固件进包就会显示——属设计如此。 |
| OH2P 包 Web88 页面（除 U1 外） | 标题/登录提示/升级弹窗/型号行全部是 OH2P，正确。 |
| LX06 包 Web88 页面 | `OH2P` 0 处；用户可见的 `LX06` 仅 1 处：`:731` 型号徽标（LX06 包内恰当）。 |
| 8 个脚本（两包） | 两包 `脚本/` 8 个文件**逐字节相同**；`OH2P` 0 处；脚本内 `LX06` 均为技术必需（`# LX06-*` 元数据标签、`/data/lx06` 路径、`LX06_*` 变量名），无任何 `echo/printf` 提示语出现型号名（I7/I8/I9 除外，见 §2）。 |
| SHA256SUMS.txt | LX06：`official/` 与 `official-ssh/` 各一行 `… root.squashfs`，无 OH2P；OH2P：`oh2p-official-ssh` `d0e76ac7…`（33,820,672 B）、`oh2p-official` `c33dfc21…`（29,953,626 B），包名正确，无 LX06 混淆。 |
| OTA 文件头 | LX06：magic `LX06OTA1`，`model=LX06`，`version=1.0.0`，`kernel_size=6291456`，`rootfs_size=41472000`；OH2P：magic `LX06OTA1`，`model=OH2P`，`version=1.0.0`，`kernel_size=6291456`（`kernel_sha256=82e66507…` 与已导出 OH2P 内核一致），`rootfs_size=33820672`（`rootfs_sha256=d0e76ac7…` 与 SHA256SUMS 一致）。型号字段均正确。 |
| LX06 手册（`librevox-manual-1.0.0-final.html`） | `OH2P` 0 处；`LX06` 9 处（`:5` title、`:42` h1、`:44` 适用机型“小米 AI 音箱 LX06（黑色圆柱款）”、`:49` 清单“LX06 音箱”、`:60` `LX06Installer.exe`、`:77` 米家 App 找 LX06、`:78` 设备名 `LX06`、`:144` `LX06Installer.exe`），与 LX06 包现状一致。**注意**：若 U3 按中性口径改 exe 名，`:60` 与 `:144` 的 `LX06Installer.exe` 须同步改 `LibreVoxInstaller.exe`，否则手册成错。 |
| OH2P 包 ZIP 文件名/目录名 | 文件名 `grep -i lx06` 0 处；只有 `oh2p-official/`、`oh2p-official-ssh/`；ZIP 根 `README.txt` 的 `不要用于 LX06` 是正当的排除警告。 |
| OH2P 包 Go 源码（除 I1/I2/I3/I4 外） | 已中性：`app.go:85` 启动日志、`main.go:25` 窗口标题、`main.go:53` 临时目录 `%TEMP%\LibreVoxInstaller`、`app.go:519` 默认包 `oh2p-official-ssh`；exe 内 `LX06Installer` 0 次。 |
| OH2P 包固件内文案（除 U1/I5/I6 外） | `clean-rootfs/` 内含 LX06 的文件共 17 个，其余均为注释、内部变量或硬件判断：`wakeup.sh:211,227`（硬件型号多分支判断，含 LX06 是正确逻辑）、`xiaoai/{run,start,stop}.sh:2` 注释、`wakeword/*.sh` 的 `LX06_WW_*` 变量与注释、`wake-stack.json:7` 的 `"opt_in": "LX06_DIALOG_LIGHTS=1"`（环境变量名）。`/usr/lib/lx06/` 路径本身是上游命名空间，全树通用。 |

### 技术必需 / 正当区分（可保留，不算问题）
- 安装器 LX06 卡片 + `firmwareNames` + `app.go:109-110` 卡片定义（双型号共用一个安装器；OH2P 包内休眠）。
- ZIP 根 `README.txt` 的 `不要用于 LX06` 排除警告（OH2P 包）。
- `.lx06ota` 扩展名、`LX06OTA1` 魔数、`X-LX06-Upgrade/Receipt/Wipe` 请求头、`lx06-upgrade-errors` 本地存储键（两型号通用 OTA 格式名，非型号指称；改名会断兼容）。
- `LX06_*` 环境变量 / 协议 token、`LX06-RELEASE` 头注释、`# LX06-*` 标签、`/data/lx06`、`/usr/lib/lx06/`、`/tmp/lx06-*`、`/data/lx06-*` 路径与 `lx06-*` 内部文件名（上游命名空间；改名即断链）。
- `wakeup.sh` 硬件型号判断中的 `"LX06"`（多型号分支逻辑）。
- 源码注释里的 LX06（如 `app.go:34,120` 的 `versionRe` 格式说明、`flash_bake.go`、`log_recv.go:3-9`、`ssh_client.go:3`）及 `_test.go` 里的旧路径/注释。
- LX06 包的 `LX06Installer.exe` / `LX06 一键刷机工具启动` / `LX06Installer` 临时目录（**仅当走分立口径时**；若走中性口径则见 §4）。

---

## §4 需 chong 拍板的口径冲突（本次核对发现，非新增问题）

MEMORY 记载 2026-11-28 chong 曾定“单一安装器走中性名”（exe → `LibreVoxInstaller.exe`、临时目录 → 中性、启动日志 `LX06 一键刷机工具启动` → 中性）；本次任务口径是“LX06 包只说 LX06，OH2P 包只说 OH2P”。两条口径冲突，现状是两边各走了一半：

| 位置 | LX06 分支现状 | OH2P 分支现状 |
|---|---|---|
| exe 文件名 | `LX06Installer.exe` | `LibreVoxInstaller.exe` |
| 窗口标题 `main.go:25` | `小爱音箱Pro LX06 一键刷机工具` | `LibreVox 一键刷机工具` |
| 启动日志 | `LX06 一键刷机工具启动 v%s` | `LibreVox 一键刷机工具启动 v%s` |
| 临时/缓存目录 `main.go:51,53` | `LX06Installer` | `LibreVoxInstaller` |
| 退出提示 `webview_windows.go:110` | `结束 LX06Installer.exe` | `结束 LibreVoxInstaller.exe` |
| 烘焙文件注释 `flash_bake.go:112,148` | `# generated by LX06Installer` | `# generated by LibreVoxInstaller` |
| 安装器标题/品牌 `web/index.html:6,175` | `LibreVox LX06 安装工具` / `LX06 安装工具` | `LibreVox 一键刷机工具` / `一键刷机工具` |
| 固件目录名 | `official/` / `official-ssh/` | `oh2p-official/` / `oh2p-official-ssh/` |
| 卡片名 | `官方固件`（无型号前缀） | `LX06 官方固件` / `OH2P 官方固件` |

**两个方案（请 chong 选一个）：**
- **A. 单一中性安装器**（与 MEMORY 的既定方向一致）：LX06 分支也改中性名（exe、标题、启动日志、临时目录、烘焙注释、卡片名加 `LX06 官方固件` 前缀以区分型号、固件目录改 `lx06-official`），手册 `:60`、`:144` 的 `LX06Installer.exe` 同步改。改完两包除固件内容与型号行外完全一致。
- **B. 双包分立、各说各型号**：OH2P 分支改回型号名（exe 改回 `LX06Installer.exe` 不现实——OH2P 包里叫 LX06Installer 更误导；实际是 OH2P 分支保持中性、LX06 分支保持 LX06 名，两包永远长得不一样）。与“双型号绝不能出现不同体验”相悖，**不推荐**。

**建议：选 A。** 本次清单里 U3、U4、U5、U7、I12 的根子都是这条口径没统一；U1、U2、U6、U8、I1–I11 与口径无关，选哪边都要修。

---

## §5 修完后的复核建议

1. 重打两包后，对照本报告逐项复核：Web88 徽标（OH2P 页 `:731`）、安装器型号行（LX06 分支 `:191`）、exe 名、卡片名、README 警告。
2. 另加一条回归断言进构建流程：OH2P 发货固件的 Web88 页 `device-chip` 必须含 `OH2P` 且不含 `LX06`；LX06 安装器 `web/index.html` 的型号行不得硬编码型号。
3. 若选 A，LX06 手册须同步重出（`:60`、`:144` 两处 exe 名），并重打 LX06 包。
