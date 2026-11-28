#!/usr/bin/env python3
"""Clean rebuild of the OH2P enhanced rootfs from known sources.

Sources (provenance):
  BASE   : Xiaomi official OH2P 1.58.6 rootfs
           ~/workspace/ota/oh2p/rootfs-official  (SHA256 c33dfc21...)
  OVERLAY: DB-C LX06_WebAdmin_Release rc45
           ~/workspace/ota/lx06rc45-rootfs  (74 files byte-identical, verified)
  UI     : LibreVox OH2P Web88 page (ours)
           ~/workspace/ota/oh2p/librevox-oh2p-page.html
  ADAPT  : LibreVox OH2P adaptations (written here, documented):
           - ww-record.sh : arecord capture (replaces tap reader)
           - watch-ww.sh  : author engine, forced framed (slim)
           - processed-mic-read : arecord shim in 4c (the VPM tap asr
             callback never fires -- PROVENANCE §20 -- so the tap cannot
             supply session audio; the shim reads arecord -D micboost,
             16k mono raw PCM. The tap keeps only the wakeup/bind-event
             role; the rc45 tap-subscriber binary is NOT used.)
           - boot/wireless/ota/flash.sh : author disable/hook methods
           - pns tap: libvpm-tap.so (LD_PRELOAD for mipns-xiaomi only,
             wraps vpm_init callbacks; publishes VPM-processed audio
             to /tmp/lx06-mic and emits the official-bind event on
             wakeup -- the LX06 processed-mic-tap.so equivalent, since
             OH2P has libvpm, not libxaudio)
           - no Xiaozhi client, no ww-daemon, no pinyin table

Does NOT use the third-party porter's prebuilt rootfs as a source.
The porter's tree was used only as a MAP (which files to include) and
for cross-checking insertion points.
"""
import os, shutil, hashlib, json, subprocess, sys

HOME = os.path.expanduser('~')
WS = os.path.join(HOME, 'workspace')
OFF = os.path.join(WS, 'ota/oh2p/rootfs-official')          # OH2P official 1.58.6
RC45 = os.path.join(WS, 'ota/lx06rc45-rootfs')              # DB-C rc45
V10 = os.path.join(WS, 'ota/oh2p/v10')
PAGE = os.path.join(WS, 'ota/oh2p/librevox-oh2p-page.html')
OUT = os.path.join(WS, 'ota/oh2p-installer/clean-rebuild/clean-rootfs')
PROV = os.path.join(WS, 'ota/oh2p-installer/clean-rebuild/porter-provenance.json')

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(65536), b''):
            h.update(c)
    return h.hexdigest()

def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)

def read(p):
    with open(p, 'r', errors='surrogateescape') as f:
        return f.read()

def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', errors='surrogateescape') as f:
        f.write(s)

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return r

# ---------- 1. base ----------
if os.path.exists(OUT):
    shutil.rmtree(OUT)
print('copy base OH2P official 1.58.6 ...')
shutil.copytree(OFF, OUT, symlinks=True)
print('  base files:', sum(len(fs) for _, _, fs in os.walk(OUT)))

# ---------- 2. overlay the 74 RC45-IDENTICAL files ----------
rows = json.load(open(PROV))
rc45_files = [r['path'] for r in rows if r['prov'] == 'RC45-IDENTICAL']
print(f'overlay {len(rc45_files)} rc45-identical files ...')
for p in rc45_files:
    src = os.path.join(RC45, p)
    dst = os.path.join(OUT, p)
    if os.path.islink(src):
        if os.path.lexists(dst):
            os.remove(dst)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.symlink(os.readlink(src), dst)
    else:
        copy(src, dst)

# ---------- 3. xiaoai/ from rc45 (session tools), minus the LX06 tap ----------
print('overlay xiaoai/ from rc45 (minus processed-mic-tap.so) ...')
xdir = os.path.join(RC45, 'usr/lib/lx06/xiaoai')
n = 0
for f in sorted(os.listdir(xdir)):
    if f == 'processed-mic-tap.so':
        continue  # LX06-only (needs libxaudio_engine.so); OH2P has libvpm
    if f == 'processed-mic-read':
        continue  # installed in 4c (arecord shim; the rc45 tap-subscriber
                  # binary is NOT used -- tap asr never fires, PROVENANCE §20)
    copy(os.path.join(xdir, f), os.path.join(OUT, 'usr/lib/lx06/xiaoai', f))
    n += 1
print(f'  xiaoai files copied: {n}')

# ---------- 4. OH2P adaptations ----------
print('apply OH2P adaptations ...')
# 4a. LibreVox Web88 page
copy(PAGE, os.path.join(OUT, 'usr/lib/lx06/web/index.html'))
os.chmod(os.path.join(OUT, 'usr/lib/lx06/web/index.html'), 0o755)
# 4b. wake engine: author watch-ww, forced framed (slim)
copy(os.path.join(V10, 'watch-ww-rootfs.sh'),
     os.path.join(OUT, 'usr/lib/lx06/wakeword/watch-ww.sh'))
os.chmod(os.path.join(OUT, 'usr/lib/lx06/wakeword/watch-ww.sh'), 0o755)
# 4c. arecord mic shim (drop-in for the tap reader binary)
copy(os.path.join(V10, 'processed-mic-read'),
     os.path.join(OUT, 'usr/lib/lx06/xiaoai/processed-mic-read'))
os.chmod(os.path.join(OUT, 'usr/lib/lx06/xiaoai/processed-mic-read'), 0o755)
# 4c1. mic gain: raw PDM bypasses VPM gain, so the shim must use micboost
# (Capture + fixed 30x route gain, defined in etc/asound.conf below).
_p = os.path.join(OUT, 'usr/lib/lx06/xiaoai/processed-mic-read')
_s = read(_p)
assert 'arecord -D Capture' in _s, 'processed-mic-read: expected -D Capture'
_s = _s.replace('arecord -D Capture', 'arecord -D micboost', 1)
# Keep the one-line note the gain fix shipped with (comment only, but the
# wake-stack SHA tracks this file, so the rebuild must match byte-for-byte).
assert '# OH2P: Capture + fixed 30x gain' not in _s, 'processed-mic-read: note already present'
_s = _s.replace('exec arecord -D micboost',
                '# OH2P: Capture + fixed 30x gain (micboost). Raw PDM bypasses VPM gain.\nexec arecord -D micboost', 1)
write(_p, _s)
# 4c2. OH2P model naming in rc45-overlay scripts (2026-11-28): lx06-watchdog.sh
# and ssh-diag.sh come from the shared rc45 tree (RC45-IDENTICAL) and print
# LX06 in log headers. The shared tree must NOT be edited (LX06 builds use
# it too), so patch the OH2P copy here; section 8 resyncs wake-stack.json
# SHAs afterwards, so the watchdog SHA change is picked up automatically.
_p = os.path.join(OUT, 'usr/lib/lx06/lx06-watchdog.sh')
_s = read(_p)
assert _s.count('=== LX06 watchdog crash log ') == 1, 'lx06-watchdog.sh: expected LX06 crash-log header'
_s = _s.replace('=== LX06 watchdog crash log ', '=== OH2P watchdog crash log ', 1)
write(_p, _s)
_p = os.path.join(OUT, 'usr/lib/lx06/ssh-diag.sh')
_s = read(_p)
assert _s.count('=== LX06-DIAG ===') == 1, 'ssh-diag.sh: expected LX06-DIAG header'
_s = _s.replace('=== LX06-DIAG ===', '=== OH2P-DIAG ===', 1)
write(_p, _s)
print('  watchdog/ssh-diag log headers: LX06 -> OH2P')
# 4d. S62 runs the author engine (rc45 version, not the porter's Xiaozhi one)
copy(os.path.join(RC45, 'etc/init.d/lx06wakeword'),
     os.path.join(OUT, 'etc/init.d/lx06wakeword'))
# 4e. wake-stack + ssh default config from rc45
copy(os.path.join(RC45, 'usr/lib/lx06/wake-stack.json'),
     os.path.join(OUT, 'usr/lib/lx06/wake-stack.json'))
copy(os.path.join(RC45, 'lx06-ssh-default.conf'),
     os.path.join(OUT, 'lx06-ssh-default.conf'))
# 4f. LibreVox firmware version + ssh seq
write(os.path.join(OUT, 'lx06-firmware-version'), '1.0.0\n')
write(os.path.join(OUT, 'lx06-ssh-seq'), '0\n')
# 4g. wireless.orig = the OH2P factory wireless script (backup, as the author does)
copy(os.path.join(OFF, 'etc/init.d/wireless'),
     os.path.join(OUT, 'etc/init.d/wireless.orig'))
# 4h. ensure no Xiaozhi artefacts
for bad in ['usr/lib/lx06/wakeword/ww-daemon.sh',
            'usr/lib/lx06/wakeword/pinyin-hex.tsv']:
    p = os.path.join(OUT, bad)
    if os.path.exists(p):
        os.remove(p)
        print('  removed (should not exist):', bad)
# 4i. mic gain PCM (2026-11-28): raw PDM bypasses VPM gain, so arecord levels
# are ~30x too quiet for wakeword_template capture. route/ttable gives a
# fixed +29.5dB (30x) gain with no control to set (softvol defaults to 0dB;
# min_dB must be negative, so a fixed-gain softvol is impossible).
# Verified on-device: quiet-speech capture RC 3 -> 0, RMS 229 -> 6882,
# clipping 0.1% on loud prompt. 100x (40dB) clips 13.2% -- too hot.
_p = os.path.join(OUT, 'etc/asound.conf')
_s = read(_p)
assert 'pcm.micboost' not in _s, 'asound.conf: micboost already present'
# NOTE: the OH2P official base file ends WITHOUT a trailing newline, so the
# appended block opens with a blank line and ends without one -- this matches
# the shipped file byte-for-byte (the gain fix was written that way).
_s += '''

# OH2P LibreVox: fixed mic gain for the arecord path. Raw PDM audio bypasses
# VPM (no factory gain), so levels are ~30x too quiet for wakeword_template
# capture ("未检测到有效语音"). route/ttable gives a fixed +29.5dB (30x) gain
# with no control to set (softvol defaults to 0dB; min_dB must be negative,
# so a fixed-gain softvol is impossible). Verified on-device 2026-11-28:
# quiet-speech capture RC 3 -> 0, RMS 229 -> 6882, clipping 0.1% on loud prompt.
pcm.micboost {
    type route
    slave.pcm "Capture"
    ttable.0.0 30.0
}'''
write(_p, _s)
print('  asound.conf: micboost PCM appended')

# 4j. mico_aivs_lab (2026-11-28): wake-word enrollment needs the control-asr
# probe (ww-enroll-asr.sh -> wake_cloud_asr connects to
# /tmp/lx06-control-asr-probe.sock). The probe .so files are in the firmware
# but the official init never loads them, so the socket never exists and
# enrollment reports "缺少云端拼音" (asr=needs_rerecord). Take DB-C rc45's
# file verbatim (LD_PRELOAD bootstrap-or-bridge + procd-owned stop_service);
# the official OH2P version lacks the preload entirely.
# (On OH2P the preflight --check fails -- no LX06 tap -- so the bridge path
# is taken, which is the designed complete preflight-failure path.)
copy(os.path.join(RC45, 'etc/init.d/mico_aivs_lab'),
     os.path.join(OUT, 'etc/init.d/mico_aivs_lab'))
os.chmod(os.path.join(OUT, 'etc/init.d/mico_aivs_lab'), 0o755)
print('  mico_aivs_lab: rc45 version (control-asr probe LD_PRELOAD)')

# 4k. four DB-C init services missing from the clean rebuild (2026-11-28):
# the binaries/scripts were already in the firmware (rc45 overlay) but the
# init scripts that start them were never copied, so the services never ran.
# lx06xiaoai (S54, official-engine supervisor), lx06-portwatch (S65, 88/89
# self-heal), lx06-watchdog (S70, 88/89 system watchdog), lx06officialrouter
# (S84, official-ASR router). All byte-identical to rc45; all generic
# (no LX06-hardware assumptions). NOT added: lx06-native-audio (S84) --
# its preflight requires the LX06-only processed-mic-tap.so, so the
# supervisor cannot start on OH2P; the wake/voice chain does not need it.
for _name in ['lx06xiaoai', 'lx06-portwatch', 'lx06-watchdog', 'lx06officialrouter']:
    copy(os.path.join(RC45, 'etc/init.d', _name),
         os.path.join(OUT, 'etc/init.d', _name))
    os.chmod(os.path.join(OUT, 'etc/init.d', _name), 0o755)
print('  4 DB-C init services added (lx06xiaoai, lx06-portwatch, lx06-watchdog, lx06officialrouter)')

# 4l. full-wiring audit fixes (2026-11-28, chong: check ALL wiring at once):
# (a) 5 rc45 files that wake-stack.json tracks but the clean rebuild never
# copied (docs/header/config, not runtime-critical, but part of DB-C's
# tracked stack): dialog-light.h, 3 .md docs, did-width-fix.json.
# (b) ownership: the official-base copy came in with gid=65534 (nogroup)
# on 2091 files; rc45 and the official rootfs are root:root throughout.
# The native-audio-preflight safe_file check requires uid=0 AND gid=0,
# so fix ownership or the preflight can never pass. chown everything.
# (c) ownership: the official-base copy came in with gid=65534 (nogroup)
# on 2091 files; rc45 and the official rootfs are root:root throughout.
# The native-audio-preflight safe_file check requires uid=0 AND gid=0,
# so fix ownership or the preflight can never pass. chown everything.
# (wake-stack.json is resynced at the very end, after all file writes.)
# NOT copied on purpose: processed-mic-tap.so (LX06-only, needs
# libxaudio_engine.so), lx06-native-audio init (its preflight requires the
# tap, so the supervisor cannot start on OH2P).
for _p in ['usr/include/lx06/dialog-light.h',
           'usr/share/lx06/dialog-light-api.md',
           'usr/share/lx06/official-command-router.md',
           'usr/share/lx06/control-word-asr.md',
           'usr/share/lx06/did-width-fix.json']:
    copy(os.path.join(RC45, _p), os.path.join(OUT, _p))
print('  5 rc45 docs/config files added (dialog-light, router, control-word-asr, did-width-fix)')
for _dir, _dirs, _files in os.walk(OUT):
    for _f in _files:
        _fp = os.path.join(_dir, _f)
        try:
            os.lchown(_fp, 0, 0)
        except OSError:
            pass
    # os.walk (followlinks=False) never descends into symlinked dirs and
    # never lists them in _files, so their ownership was missed: ./var kept
    # gid=65534 and the squashfs carried a second id group. lchown them here.
    for _d in _dirs:
        try:
            os.lchown(os.path.join(_dir, _d), 0, 0)
        except OSError:
            pass
    try:
        os.lchown(_dir, 0, 0)
    except OSError:
        pass
print('  ownership fixed: all files/dirs root:root')

# 4m. /bin/wakeup.sh (2026-11-28): mipns-xiaomi hard-codes /bin/wakeup.sh
# (strings: "/bin/wakeup.sh wifi_disconnect", "/bin/wakeup.sh bf_end", ...).
# The official OH2P /bin/wakeup.sh (MD5 6099019c) has no OFFICIAL-GATE, so it
# never writes /tmp/lx06-official-wake and webd never launches a script bound
# to the official "小爱同学" wake word (official_bind set, marker never
# appears, official XiaoAi itself still answers). DB-C's wakeup.sh (rc45,
# MD5 fb63067a, OFFICIAL-GATE lines 138-170, writes the marker at line 167)
# is installed by the author at BOTH /usr/lib/lx06/wakeup.sh and
# /bin/wakeup.sh (same content, same MD5). The clean rebuild only overlaid
# the /usr/lib/lx06 path (porter-provenance.json RC45-IDENTICAL list, which
# never had a bin/wakeup.sh row), so /bin stayed official. Copy the DB-C
# file to /bin too; assert the source MD5 so a wrong upstream file fails
# loudly instead of silently shipping the official script again.
_WU_SRC = os.path.join(RC45, 'bin/wakeup.sh')
_WU_MD5 = 'fb63067ad12127292a50fa65147395ef'
assert hashlib.md5(open(_WU_SRC, 'rb').read()).hexdigest() == _WU_MD5, \
    'rc45 bin/wakeup.sh: unexpected MD5 (not the DB-C OFFICIAL-GATE version)'
_WU_DST = os.path.join(OUT, 'bin/wakeup.sh')
copy(_WU_SRC, _WU_DST)
os.chmod(_WU_DST, 0o755)
os.lchown(_WU_DST, 0, 0)
assert hashlib.md5(open(_WU_DST, 'rb').read()).hexdigest() == _WU_MD5, \
    'clean-rootfs bin/wakeup.sh: MD5 mismatch after copy'
print('  /bin/wakeup.sh: DB-C version (OFFICIAL-GATE, writes /tmp/lx06-official-wake)')

# 4n. 7 DB-C helper binaries (2026-11-28, code-1 bug fix, PROVENANCE §8):
# lx06-model-tool (JSON config parsing, every script calls it), -audio,
# -voice, -asr, lx06-dialogued, lx06-dialog-light, lx06-native-audio-
# supervisor. The clean rebuild originally overlaid only the porter's 74-file
# map, which never had them, so every script config check returned code 1.
# They were hand-copied into clean-rootfs afterwards but NEVER written into
# this script, so the next from-scratch rebuild silently dropped them and
# section 8 (wake-stack resync) crashed on the missing files -- the same
# hand-fix-lost-on-rebuild failure as the SHA256SUMS 2-field bug. Copy them
# here with SHA256 assertions so a rebuild always reproduces the shipped
# rootfs. (lx06-model-http is NOT in this list: it does not exist even in
# rc45, by design -- the chatgpt/deepseek/grok scripts reference it but
# never call it on the happy path.)
_SEVEN = {
    'usr/bin/lx06-model-tool': '67da70f9d6187ed46494e2aadd63cda7408f206a82d086922986d4ecbe39f291',
    'usr/bin/lx06-model-audio': 'c2ce923bd5e92d237c83061d904cae6b93d0e5bcf8e686b6c7faa1cbe579e628',
    'usr/bin/lx06-model-voice': 'ab9eb0dc292537f54baf3b8b00141beade168d9b081d5fcc79307b9ec5520d3a',
    'usr/bin/lx06-dialogued': 'd3b33fa041938628357f7d224d1d53ff6d9846beabf6cdba6c329a82e2e2090a',
    'usr/bin/lx06-dialog-light': 'd3756bcc74ffdd8acdb3d8b27c8656f96d97b5950ad3d7af029ac898c6d13899',
    'usr/bin/lx06-model-asr': 'bd30252b7d1e570d735192418490af466eea862f06a2676c3422f4bd504884f7',
    'usr/sbin/lx06-native-audio-supervisor': '799a0bf93f584c36e8169dd1eeea2ef15aca74d18fdcef8c026efc5737863061',
}
for _rel, _want in _SEVEN.items():
    _src = os.path.join(RC45, _rel)
    assert sha(_src) == _want, f'rc45 {_rel}: SHA256 mismatch (not the DB-C binary)'
    _dst = os.path.join(OUT, _rel)
    copy(_src, _dst)
    os.chmod(_dst, 0o755)
    os.lchown(_dst, 0, 0)
    assert sha(_dst) == _want, f'clean-rootfs {_rel}: SHA256 mismatch after copy'
print('  7 DB-C helper binaries added (model-tool/audio/voice/asr, dialogued, dialog-light, native-audio-supervisor)')

# 4o. relaxed webd (2026-11-28, OTA model gate, PROVENANCE §10 + §18 + §22): the
# rc45 webd hard-requires model=LX06 in ota_parse, so an OH2P OTA package
# is rejected even for verify-only. The cross-compiled webd (ota-verify.c
# line 83: accept LX06 or OH2P, commit d719842; webd.c ota_http_install_
# pregate: board_id allowlist REMOVED, commit 37b697f -- OH2P board_id is
# unstable per boot slot/reboot: 7 on boot0, 8 on boot1, 9 after a reboot,
# so an allowlist can never keep up, §18 added 7, §21 added 8, §22 hit 9;
# the package model check already guarantees the match) is the ONLY change
# vs rc45's webd. It was hand-copied into clean-rootfs afterwards but NEVER
# written into this script, so the next from-scratch rebuild silently
# reverted to the rc45 webd -- and the OTA this task ships would then be
# un-installable (the exact delivery path the fix relies on). The binary is
# vendored next to this script (lx06webd-oh2p-noboardid, copied from the
# repo build artifact) with a SHA256 assertion, so a rebuild always ships
# the relaxed webd.
_WEBD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lx06webd-oh2p-noboardid')
_WEBD_SHA = 'a4c2db9da3987198c79bd341446b3ca3be07b3a481b531d6813937e8fede390f'
assert os.path.exists(_WEBD), 'lx06webd-oh2p-noboardid: vendored relaxed webd missing from clean-rebuild/'
assert sha(_WEBD) == _WEBD_SHA, 'lx06webd-oh2p-noboardid: SHA256 mismatch (not the relaxed-model webd)'
_WEBD_DST = os.path.join(OUT, 'usr/sbin/lx06webd')
copy(_WEBD, _WEBD_DST)
os.chmod(_WEBD_DST, 0o755)
os.lchown(_WEBD_DST, 0, 0)
assert sha(_WEBD_DST) == _WEBD_SHA, 'clean-rootfs usr/sbin/lx06webd: SHA256 mismatch after copy'
print('  usr/sbin/lx06webd: relaxed model check (accepts LX06 and OH2P)')

# 4p. VPM tap (2026-11-28, CALLCHAIN-AUDIT §14): the official-bind event
# /tmp/lx06-official-bind-wake is written on LX06 only by
# processed-mic-tap.so (dispatch_mdspeech_winner, wraps libxaudio_engine.so,
# which OH2P does not have). webd's lx06_bind_poll() claims that file by
# rename as its FIRST step -- no file, no launch -- so the §13 wakeup.sh fix
# (which only writes /tmp/lx06-official-wake) is necessary but NOT
# sufficient: after OTA, shouting "小爱同学" still only gets the official
# assistant. The OH2P tap (libvpm-tap.so, LD_PRELOAD around vpm_init, see
# ~/workspace/goals/oh2p-tap-vpm/) wraps the VPM wakeup callback (+0x18c);
# after the original callback returns it reads /data/wakeword/official_bind
# and, if a valid script is bound, writes the bind event ("<id>\n", atomic
# tmp+rename, same as lx06_official_bind_signal_at) and the native-wake
# marker ("official <serial> 1\n", same as record_wake). The tap also
# publishes VPM-processed audio (AEC + beamforming + denoise) to
# /tmp/lx06-mic for the wake engine -- the recorded-word wake fix (arecord
# raw audio is too fragile for the CNN/DTW matcher).
# 2026-11-28 NULL-callback fix (PROVENANCE §19): mipns sets the wakeup
# callback but leaves the asr callback NULL, and the first tap build only
# installed a wrapper when the original slot was non-NULL -- so VPM never
# called asr_wrap and voice sessions got zero frames (\"processed-mic: no
# real frames for 3s\", packets=0). The tap now installs all three wrappers
# even when the original slot is NULL (orig recorded as NULL, wrapper
# guards the call with if (orig_*)); VPM calls a callback only when its
# pointer is non-NULL, so installing the wrapper is what makes asr audio
# flow at all. Source: ~/workspace/goals/oh2p-tap-vpm/vpm-tap.c (vendored
# copy next to this script).
# 2026-11-28 §20 CORRECTION: the NULL fix did NOT make asr flow. Sessions
# on the §19 firmware (21:31, 21:32) still showed packets=0 -- VPM simply
# never calls the asr callback, installed wrapper or not. The tap's audio
# publishing is therefore dead code on OH2P; the tap's live role is ONLY
# the wakeup callback wrap + bind-event emission. Session audio comes from
# the 4c arecord shim (processed-mic-read). Do not "fix" this by restoring
# the rc45 tap-subscriber binary (see 4q).
# Wire-in: same pattern as LX06's pns (procd_set_param env LD_PRELOAD=...),
# but ONLY inside _start_mipns_xiaomi() (mipns-xiaomi only -- the tap must
# never be loaded into any other process). The .so is vendored next to this
# script with a SHA256 assertion. NOT added: processed-mic-tap.so (LX06-only).
_TAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'libvpm-tap.so')
_TAP_SHA = '1fadb5f0f2c29cc0f541db9b97da67c243acd20a7ec6f158751434656748a092'
assert os.path.exists(_TAP), 'libvpm-tap.so: vendored tap missing from clean-rebuild/'
assert sha(_TAP) == _TAP_SHA, 'libvpm-tap.so: SHA256 mismatch (not the NULL-callback fix build)'
_TAP_DST = os.path.join(OUT, 'usr/lib/lx06/xiaoai/libvpm-tap.so')
copy(_TAP, _TAP_DST)
os.chmod(_TAP_DST, 0o755)
os.lchown(_TAP_DST, 0, 0)
assert sha(_TAP_DST) == _TAP_SHA, 'clean-rootfs libvpm-tap.so: SHA256 mismatch after copy'
_PNS = os.path.join(OUT, 'etc/init.d/pns')
_pns = read(_PNS)
_anchor = ("_start_mipns_xiaomi() {\n"
           "    local voip_status=$(/usr/bin/voip_helper -e query)\n"
           "    procd_open_instance\n")
assert _anchor in _pns, 'pns: _start_mipns_xiaomi anchor not found (official pns changed?)'
assert 'libvpm-tap.so' not in _pns, 'pns: libvpm-tap.so already wired (double patch?)'
_pns = _pns.replace(_anchor, _anchor +
    "    procd_set_param env LD_PRELOAD=/usr/lib/lx06/xiaoai/libvpm-tap.so\n", 1)
write(_PNS, _pns)
os.chmod(_PNS, 0o755)
os.lchown(_PNS, 0, 0)
_pns2 = read(_PNS)
assert 'procd_set_param env LD_PRELOAD=/usr/lib/lx06/xiaoai/libvpm-tap.so' in _pns2, \
    'pns: LD_PRELOAD line missing after patch'
assert _pns2.count('libvpm-tap.so') == 1, 'pns: LD_PRELOAD line present more than once'
r = sh(f'sh -n {_PNS}')
assert r.returncode == 0, f'pns syntax error after tap patch: {r.stderr}'
print('  libvpm-tap.so installed + pns LD_PRELOAD for mipns-xiaomi only (wakeup/bind event; audio publishing dead, §20)')

# 4q. processed-mic-read: KEEP the 4c arecord shim (2026-11-28,
# PROVENANCE §20). The §19 NULL-callback fix did NOT make VPM call the
# asr callback: the 21:31 and 21:32 sessions on the §19 firmware still
# showed "processed-mic: no real frames for 3s", packets=0. The VPM asr
# path is not a usable audio source on OH2P, so the real rc45 binary (a
# tap subscriber) would get no audio at all. The arecord shim (4c,
# micboost, 16k mono raw PCM) is the session audio source: multi-turn
# conversation verified live 2026-11-28 21:46-21:48 (session closed
# result=0). The tap keeps only the wakeup/bind-event role (4p). Do NOT
# restore the rc45 binary here; revisit only if a future VPM asr
# breakthrough proves the callback fires.
# (The old 4q restored the rc45 binary, SHA256
# f2a48be4caee79413d566ebda7740beb0742029ec980c9c2d6a573ed92c1cbc9 --
# superseded by §20.)
_pmr_dst = os.path.join(OUT, 'usr/lib/lx06/xiaoai/processed-mic-read')
_pmr = read(_pmr_dst)
assert 'arecord -D micboost' in _pmr, 'processed-mic-read: 4c shim missing (not the micboost shim)'
assert '# OH2P: Capture + fixed 30x gain' in _pmr, 'processed-mic-read: 4c1 gain note missing'
assert 'libvpm' not in _pmr and 'lx06-mic' not in _pmr, 'processed-mic-read: not the arecord shim'
assert os.access(_pmr_dst, os.X_OK), 'processed-mic-read: shim not executable'
print('  processed-mic-read: arecord shim kept (tap asr never fires, §20)')

# 4r. xiaoai-recovery init + S71 (2026-11-28, CALLCHAIN-AUDIT-FINAL §1 #2,
# MEDIUM). /usr/lib/lx06/xiaoai-recovery.sh is present (rc45-identical) but
# the init script and rc.d symlink were never installed, so the service
# never starts. The script only restarts services that exist on OH2P
# (pns/mediaplayer/mibrain/voip/mico_aivs_lab) -- no LX06-only paths --
# so it runs as-is. Source is the repo hook, byte-identical to rc45
# /etc/init.d/xiaoai-recovery.
_XR_SRC = os.path.join(WS, 'ota/repo/kws/lx06-installer/hooks/robust/xiaoai-recovery.init')
_XR_SHA = '2878aad2d156ace7bee32c6e1c9b246d0ff73db765c81b78683ee84dddb0bae2'
assert os.path.exists(_XR_SRC), 'xiaoai-recovery.init: repo hook missing'
assert sha(_XR_SRC) == _XR_SHA, 'xiaoai-recovery.init: SHA256 mismatch (not rc45-identical)'
_xr_dst = os.path.join(OUT, 'etc/init.d/xiaoai-recovery')
copy(_XR_SRC, _xr_dst)
os.chmod(_xr_dst, 0o755)
os.lchown(_xr_dst, 0, 0)
assert sha(_xr_dst) == _XR_SHA, 'clean-rootfs xiaoai-recovery: SHA256 mismatch after copy'
_s71 = os.path.join(OUT, 'etc/rc.d/S71xiaoai-recovery')
if os.path.lexists(_s71):
    os.remove(_s71)
os.symlink('../init.d/xiaoai-recovery', _s71)
assert os.path.islink(_s71) and os.readlink(_s71) == '../init.d/xiaoai-recovery', \
    'S71xiaoai-recovery: symlink wrong'
print('  xiaoai-recovery init + S71 installed')

# 4s. webd board_id gate REMOVED (2026-11-28, PROVENANCE §22). The relaxed
# webd (4o) fixed the package model check, but ota_http_install_pregate
# ALSO had a board_id allowlist gate (LX06 values 3/5/6/10, then OH2P 7,
# then 8). OH2P board_id is unstable -- 7 on boot0, 8 on boot1, 9 after a
# reboot -- so an allowlist can never keep up (§18 added 7, §21 added 8,
# §22 hit 9 and the §20 OTA was rejected again). Commit 37b697f removes
# the gate entirely; the package model check (ota-verify.c, LX06||OH2P)
# already guarantees the match. This assertion pins the removal in the
# INSTALLED binary, not just the vendored copy: the error string
# device_model_unsupported must be ABSENT from the binary. If a future
# webd rebuild reintroduces any board_id gate, the rebuild fails here
# instead of shipping an OTA that cannot install. (Replaces the old 4s/4t
# presence assertions for "7"/"8", which are now obsolete.)
_WEBD_BIN = os.path.join(OUT, 'usr/sbin/lx06webd')
_wb = open(_WEBD_BIN, 'rb').read()
assert b'device_model_unsupported' not in _wb, \
    'webd board_id check: device_model_unsupported present (board_id gate reintroduced?)'
print('  usr/sbin/lx06webd: no board_id gate (device_model_unsupported absent)')

# ---------- 5. ww-record.sh : author file, audio source -> arecord ----------
print('generate ww-record.sh (arecord adaptation) ...')
src = read(os.path.join(RC45, 'usr/lib/lx06/wakeword/ww-record.sh'))
# header: audio path note
src = src.replace('#AUDIO-PATH: native-vpm',
                  '#AUDIO-PATH: arecord (OH2P LibreVox adaptation of DB-C rc45)')
# reader check -> arecord check
src = src.replace('[ -x "$reader" ] || fail "连续录音组件缺失"',
                  '[ -x /usr/bin/arecord ] || fail "录音组件缺失"')
old_block_start = '# Open both ends of a private pipe before readiness. Reader drains real frames'
old_block_end = 'printf \'%s record: window pid=%s\\n\' "$(cut -d \' \' -f 1 /proc/uptime)" "$$" >&6 || :'
i = src.index(old_block_start)
j = src.index(old_block_end) + len(old_block_end)
new_block = '''beep=$base/ww-ready.wav
[ -s "$beep" ] || fail "录音提示音缺失"
# OH2P: no processed-mic tap (LX06 libxaudio only). Capture starts AFTER the
# beep finishes, so the cue tone is never in the enrollment sample.
/usr/bin/aplay -q -D default "$beep" >/dev/null 2>&1 6>&- &
tone_pid=$!
touch /tmp/ww-cue-start
wait "$tone_pid" || fail "录音提示音播放失败"
tone_pid=
mkfifo "$work/audio" || fail "录音管道创建失败"
"$tpl" capture "$work/capture.wav" 8 < "$work/audio" 2>&6 6>&- &
cap_pid=$!
# OH2P 适配：官方 mipns 走 libvpm，没有 LX06 的 processed-mic 数据报，
# 这里直接用 ALSA 的 micboost PCM（Capture + 固定 30 倍增益，16k 单声道）。
arecord -D micboost -f S16_LE -r 16000 -c 1 -t raw -q > "$work/audio" 2>&6 6>&- &
mic_pid=$!
touch /tmp/ww-window-open
printf '%s record: window pid=%s\\n' "$(cut -d ' ' -f 1 /proc/uptime)" "$$" >&6 || :'''
src = src[:i] + new_block + src[j:]
ww = os.path.join(OUT, 'usr/lib/lx06/wakeword/ww-record.sh')
write(ww, src)
os.chmod(ww, 0o755)
r = sh(f'sh -n {ww}')
assert r.returncode == 0, f'ww-record.sh syntax error: {r.stderr}'
print('  ww-record.sh syntax OK')

# ---------- 6. patches to OH2P official files (author methods) ----------
print('patch OH2P official files (author methods) ...')
# 6a. bin/ota : neuter download_upgrade + upgrade (author rc45 method)
# Anchor on a leading newline so we match the standalone function, not
# verify_upgrade()/check_and_upgrade()/slient_check_and_upgrade().
p = os.path.join(OUT, 'bin/ota')
s = read(p)
s = s.replace('\ndownload_upgrade() {\n',
              '\ndownload_upgrade() {\n    logger -t ota -p 3 "download upgrade failed"\n    return 1\n\n', 1)
s = s.replace('\nupgrade() {\n',
              '\nupgrade() {\n    logger -t ota -p 3 "no upgrade"\n    return 1\n\n', 1)
assert s.count('download upgrade failed') == 1, 'ota download_upgrade neuter missing'
assert s.count('"no upgrade"') == 1, 'ota upgrade neuter missing'
write(p, s)
# 6b. bin/flash.sh : neuter upgrade_param_check (author rc45 method)
p = os.path.join(OUT, 'bin/flash.sh')
s = read(p)
s = s.replace('\nupgrade_param_check() {\n',
              '\nupgrade_param_check() {\n\tklogger "no upgrade"\n\treturn 1\n\n', 1)
assert s.count('klogger "no upgrade"') == 1
write(p, s)
# 6c. etc/init.d/boot : author oneclick hook (minus LX06 deep-wipe)
p = os.path.join(OUT, 'etc/init.d/boot')
s = read(p)
hook = '''    # LibreVox boot hook (DB-C lx06-oneclick-hook, minus LX06 deep-wipe):
    # seed /data/init.sh and start SSH/Web88 when a config is present.
    if [ ! -e /data/init.sh ] && [ ! -L /data/init.sh ] && [ -f /lx06-init.sh ]; then
      cp /lx06-init.sh /data/init.sh 2>/dev/null && chmod 755 /data/init.sh 2>/dev/null
    fi
    if [ -f /lx06-ssh.conf ] || [ -f /lx06-ssh-default.conf ]; then
      export SSH_AT_BOOT=1
      sh /usr/lib/lx06/ssh.sh
    fi
    [ -f /usr/lib/lx06/log-seed.sh ] && sh /usr/lib/lx06/log-seed.sh
    ( sleep 75; sh /usr/lib/lx06/ssh-diag.sh boot >/dev/null 2>&1 & )

'''
anchor = '    sound_vendor_prepare\n\n}'
assert anchor in s, 'boot anchor not found'
s = s.replace(anchor, '    sound_vendor_prepare\n\n' + hook + '}', 1)
write(p, s)
# 6d. etc/init.d/wireless : ssh-reset-hook + ota download_fail (author rc45)
p = os.path.join(OUT, 'etc/init.d/wireless')
s = read(p)
# ssh-reset-hook at top of config_clean_nosound()
a1 = 'config_clean_nosound()\n{\n'
assert a1 in s
s = s.replace(a1, a1 + '''    # lx06-ssh-reset-hook: 清旧配网数据 → 回退默认 SSH 配置（配网中 SSH 立刻可用）
    touch /data/lx06-ssh-reset 2>/dev/null
    [ -f /usr/lib/lx06/ssh.sh ] && sh /usr/lib/lx06/ssh.sh >/dev/null 2>&1

''', 1)
# ota() download_fail guard (after identity=$4, before trylock)
a2 = '    identity=$4\n\n    trylock "ota"'
assert a2 in s
s = s.replace(a2, '    identity=$4\n\n    echo "download_fail"\n    exit 3;\n\n    trylock "ota"', 1)
write(p, s)
# 6e. etc/pam.d/common-auth : author's version (OH2P official == LX06 official)
copy(os.path.join(RC45, 'etc/pam.d/common-auth'),
     os.path.join(OUT, 'etc/pam.d/common-auth'))
# 6f. etc/inittab : KEEP OH2P official (do NOT take the porter's serial root shell)
# (no change)
# NOTE: the factory scripts (ota/flash.sh/boot/wireless) target busybox ash;
# dash's `sh -n` rejects the factory ota itself (pre-existing, line ~398),
# so it is not a valid gate here. Verify by diff instead: the patched file
# must differ from the factory original ONLY by the intended added lines.
import difflib
def diff_added_only(orig_path, new_path, expect_substrs):
    a = read(orig_path).splitlines(keepends=True)
    b = read(new_path).splitlines(keepends=True)
    added, removed = [], []
    for line in difflib.unified_diff(a, b, lineterm=''):
        if line.startswith('+') and not line.startswith('+++'):
            added.append(line[1:])
        elif line.startswith('-') and not line.startswith('---'):
            removed.append(line[1:])
    assert not removed, f'{new_path}: unexpected removed lines: {removed[:3]}'
    for e in expect_substrs:
        assert any(e in ln for ln in added), f'{new_path}: missing expected line: {e}'
    return added
diff_added_only(os.path.join(OFF, 'bin/ota'), os.path.join(OUT, 'bin/ota'),
                ['download upgrade failed', '"no upgrade"'])
diff_added_only(os.path.join(OFF, 'bin/flash.sh'), os.path.join(OUT, 'bin/flash.sh'),
                ['klogger "no upgrade"'])
diff_added_only(os.path.join(OFF, 'etc/init.d/boot'), os.path.join(OUT, 'etc/init.d/boot'),
                ['LibreVox boot hook', 'sh /usr/lib/lx06/ssh.sh'])
diff_added_only(os.path.join(OFF, 'etc/init.d/wireless'), os.path.join(OUT, 'etc/init.d/wireless'),
                ['lx06-ssh-reset-hook', 'download_fail'])
print('  patched files verified: only intended lines added, nothing removed')
# sh -n only for the scripts we authored from scratch (author-derived, dash-clean)
for p in ['usr/lib/lx06/wakeword/ww-record.sh']:
    r = sh(f'sh -n {os.path.join(OUT, p)}')
    assert r.returncode == 0, f'{p} syntax error: {r.stderr}'
print('  authored scripts syntax OK')

# ---------- 7. rc.d symlinks for the author services ----------
print('create rc.d symlinks ...')
links = {
    'S54lx06xiaoai': '../init.d/lx06xiaoai',
    'S55lx06-keeper': '../init.d/lx06-keeper',
    'S60lx06-user': '../init.d/lx06-user',
    'S62lx06wakeword': '../init.d/lx06wakeword',
    'S65lx06-portwatch': '../init.d/lx06-portwatch',
    'S65lx06webd': '../init.d/lx06webd',
    'S70lx06-watchdog': '../init.d/lx06-watchdog',
    'S84lx06officialrouter': '../init.d/lx06officialrouter',
}
for name, tgt in links.items():
    p = os.path.join(OUT, 'etc/rc.d', name)
    if os.path.lexists(p):
        os.remove(p)
    os.symlink(tgt, p)
    print(f'  {name} -> {tgt}')

# ---------- 8. resync wake-stack.json (LAST: after all file writes) ----------
# Regenerate the files SHAs to match the actual OH2P files and drop the
# 2 LX06-only entries (processed-mic-tap.so, lx06-native-audio) that can
# never exist on OH2P. Must run last: section 5 (ww-record.sh) and
# section 6 (ota/flash.sh/boot/wireless patches) modify files after 4l.
print('resync wake-stack.json ...')
_ws = os.path.join(OUT, 'usr/lib/lx06/wake-stack.json')
_wsd = json.load(open(_ws))
for _k in ['usr/lib/lx06/xiaoai/processed-mic-tap.so', 'etc/init.d/lx06-native-audio']:
    _wsd['files'].pop(_k, None)
for _path in list(_wsd['files'].keys()):
    _fp = os.path.join(OUT, _path)
    assert os.path.exists(_fp), f'wake-stack.json: {_path} missing from rootfs'
    _wsd['files'][_path] = sha(_fp)
with open(_ws, 'w') as _f:
    json.dump(_wsd, _f, indent=2, ensure_ascii=False)
print(f"  wake-stack.json resynced ({len(_wsd['files'])} files)")

print('DONE. clean rootfs at:', OUT)
print('  files:', sum(len(fs) for _, _, fs in os.walk(OUT)))
