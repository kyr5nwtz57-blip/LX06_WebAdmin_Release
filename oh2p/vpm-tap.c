/*
 * vpm-tap.c — OH2P VPM audio tap (LD_PRELOAD shim)
 *
 * Intercepts libvpm.so's vpm_init() config callbacks (wakeup / asr / voip)
 * and publishes the processed 16 kHz int16 audio as LXA1 datagrams to
 * /tmp/lx06-mic subscribers, reusing LX06's processed-mic-read protocol
 * (see processed-mic-tap.c / processed-mic-read.c).
 *
 * Interception point (verified by reverse engineering, see
 * libvpm-逆向笔记-2026-11-28.md):
 *   vpm_init(config*) takes a single config struct pointer. Callbacks live
 *   at +0x180 ctx, +0x18c wakeup_data_callback, +0x190 asr_data_callback,
 *   +0x194 voip_data_callback. Callback signature (from libvpm log format
 *   strings): cb(ctx, data, size, type_or_word).
 *   - wakeup: cb(ctx, data, size, local_word) — one whole wake-word segment.
 *   - asr:    cb(ctx, data, size, data_type) — continuous audio, head/middle/tail.
 *   - voip:   cb(ctx, data, size, data_type) — call audio.
 *
 * Audio: 16 kHz int16, frame base 10 ms = 160 samples = 320 bytes mono,
 * identical to LX06's LXA1 frame. The VPM pipeline already did AEC
 * (frkalman) + beamforming (IVA) + denoise + limiting, so the tapped audio
 * is the processed audio — the DB-C effect.
 *
 * Safety (the wrapper runs on VPM audio threads; a mistake here breaks the
 * official flexkws wake):
 *   - Read-only copy. Never modifies data/size, never swallows the original
 *     callback, never blocks (MSG_DONTWAIT, no allocation in the hot path).
 *   - One mutex guards the publish path (callbacks may fire on different
 *     VPM worker threads). The mutex is held only for memcpy + nonblocking
 *     sendto, i.e. microseconds.
 *   - Original callbacks are always invoked with the original arguments,
 *     errno preserved.
 *   - Re-init safe: if a config slot already holds our wrapper, it is left
 *     alone (no double-wrap). NULL slots are ALSO wrapped: mipns may not
 *     set an asr callback at all (only wakeup, for flexkws), and VPM only
 *     calls a callback when its pointer is non-NULL — so an unwrapped NULL
 *     asr slot means VPM never delivers asr audio. The wrappers call the
 *     original only `if (orig_*)`, so a NULL original is safe.
 *
 * Runtime tunables (env, read once at first vpm_init; do NOT hardcode the
 * unknowns — asr data_type values, bytes per callback, 2ch vs 1ch are
 * runtime facts, see the reverse-engineering notes §6):
 *   LX06_VPM_TAP_DEBUG=1   log to stderr (first calls + periodic summary).
 *   LX06_VPM_TAP_ASR=0     do not publish asr (default 1).
 *   LX06_VPM_TAP_ASR_CH=0  asr channel mode: 0=mono as-is (default),
 *                          1=stereo, take ch0; 2=stereo, take ch1.
 *   LX06_VPM_TAP_WAKEUP=1  publish wakeup segments too (default 0).
 *   LX06_VPM_TAP_VOIP=1    publish voip too (default 0).
 *   LX06_VPM_TAP_BIND=0    do not emit the official-bind event on a
 *                          wakeup (default 1). The bind event is what
 *                          makes webd launch the script bound to
 *                          「小爱同学」; without it the official wake
 *                          only gets the official assistant.
 *
 * Official-bind event (added 2026-11-28, see CALLCHAIN-AUDIT §14):
 *   webd launches the bound script only from lx06_bind_poll(), whose
 *   first step is rename("/tmp/lx06-official-bind-wake", ...) — the
 *   file must exist. On LX06 the only producer is processed-mic-tap.so
 *   (dispatch_mdspeech_winner, LX06-only, wraps libxaudio_engine.so).
 *   On OH2P nobody writes it, so the wakeup callback wrapper emits it
 *   here: after the original callback returns, read
 *   /data/wakeword/official_bind; if it names a valid script, write
 *   "<id>\n" to /tmp/lx06-official-bind-wake (atomic tmp+rename, same
 *   as lx06_official_bind_signal_at) and "official <serial> 1\n" to
 *   /tmp/lx06-native-wake (same as native-wake-bridge record_wake).
 *   The native-wake line makes webd's ww_official_priority() treat the
 *   wake as official (suppresses local dispatch for 8 s).
 *   Name validation replicates lx06_bind_name_ok (official-bind.h):
 *   non-empty, <=64, no leading '.', only [a-zA-Z0-9._-].
 *   The official switch (/data/wakeword/official_xiaoai) is respected:
 *   a leading '0' suppresses emission (missing file = on).
 *   All file failures are silently skipped; emission never blocks or
 *   swallows the original callback.
 *
 * Build (ARM 32-bit hard-float, glibc 2.25 target):
 *   arm-linux-gnueabihf-gcc -O2 -fPIC -shared -Wall -Wextra \
 *       -fno-stack-protector -o libvpm-tap.so vpm-tap.c \
 *       <clean-rootfs>/lib/libdl.so.2
 * Notes on the build flags:
 *   - -fno-stack-protector: the toolchain's default stack protector needs
 *     __stack_chk_guard, which is not in the device libc-2.25 dynamic
 *     symbols. Disabled; the shim is small and auditable.
 *   - Link the device's libdl.so.2 by path (not -ldl): the cross toolchain
 *     has libdl merged into libc, so -ldl records no NEEDED, but on the
 *     device's glibc 2.25 dlsym lives in libdl.so.2. Linking the device
 *     file records DT_NEEDED libdl.so.2 explicitly.
 *   - No libpthread: the publish lock is a GCC-atomic spinlock, so the
 *     .so depends only on libc.so.6 + libdl.so.2.
 *   - atoi/strtol are avoided (hand-rolled parse_small_int): the toolchain
 *     maps them to __isoc23_strtol@GLIBC_2.38, absent on glibc 2.25.
 *   - dlsym is pinned to GLIBC_2.4 via .symver (ARM), like LX06's tap.
 *
 * Wire-in (later, on the device — NOT part of this build):
 *   /etc/init.d/pns: LD_PRELOAD=/usr/lib/lx06/xiaoai/vpm-tap.so for
 *   mipns-xiaomi only, like LX06's processed-mic-tap.so.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/un.h>
#include <unistd.h>

#ifdef __arm__
__asm__(".symver dlsym,dlsym@GLIBC_2.4");
#endif

/* ------------------------------------------------------------------ */
/* config layout (vpm_init config struct, verified by disassembly)    */
/* ------------------------------------------------------------------ */
#define CFG_OFF_CTX     0x180
#define CFG_OFF_WAKEUP  0x18c
#define CFG_OFF_ASR     0x190
#define CFG_OFF_VOIP    0x194

typedef void (*vpm_cb_fn)(void *ctx, const void *data, int size, int type);
typedef int (*vpm_init_fn)(void *config);

#define TAPDIR "/tmp/lx06-mic"
#define FRAME_BYTES 320          /* 10 ms @ 16 kHz, mono int16 */
#define FRAME_SAMPLES 160
#define MAX_CLIENTS 8
#define TOTAL_CLIENTS (MAX_CLIENTS * 2)
#define MAX_PCM 4096

/* ------------------------------------------------------------------ */
/* runtime config (env, read once)                                    */
/* ------------------------------------------------------------------ */
static int cfg_debug;
static int cfg_pub_asr = 1;
static int cfg_pub_wakeup;
static int cfg_pub_voip;
static int cfg_asr_ch;           /* 0 mono, 1 stereo-ch0, 2 stereo-ch1 */
static int cfg_pub_bind = 1;     /* emit official-bind event on wakeup */
static int cfg_loaded;

/* Tiny integer parser (avoids atoi/strtol: the toolchain maps them to
 * __isoc23_strtol@GLIBC_2.38, which the device's glibc 2.25 lacks). */
static int parse_small_int(const char *s) {
    int v = 0, neg = 0;
    if (!s) return 0;
    if (*s == '-') { neg = 1; s++; }
    while (*s >= '0' && *s <= '9') { v = v * 10 + (*s - '0'); s++; }
    return neg ? -v : v;
}

static void load_config(void) {
    const char *v;
    if (cfg_loaded) return;
    cfg_loaded = 1;
    v = getenv("LX06_VPM_TAP_DEBUG");
    cfg_debug = v && v[0] == '1';
    v = getenv("LX06_VPM_TAP_ASR");
    if (v && v[0] == '0') cfg_pub_asr = 0;
    v = getenv("LX06_VPM_TAP_ASR_CH");
    if (v) cfg_asr_ch = parse_small_int(v);
    if (cfg_asr_ch < 0 || cfg_asr_ch > 2) cfg_asr_ch = 0;
    v = getenv("LX06_VPM_TAP_WAKEUP");
    cfg_pub_wakeup = v && v[0] == '1';
    v = getenv("LX06_VPM_TAP_VOIP");
    cfg_pub_voip = v && v[0] == '1';
    v = getenv("LX06_VPM_TAP_BIND");
    if (v && v[0] == '0') cfg_pub_bind = 0;
    if (cfg_debug)
        fprintf(stderr,
                "vpm-tap: config debug=1 asr=%d asr_ch=%d wakeup=%d voip=%d bind=%d\n",
                cfg_pub_asr, cfg_asr_ch, cfg_pub_wakeup, cfg_pub_voip,
                cfg_pub_bind);
}

/* ------------------------------------------------------------------ */
/* original callbacks (saved at vpm_init time)                        */
/* ------------------------------------------------------------------ */
static vpm_cb_fn orig_wakeup;
static vpm_cb_fn orig_asr;
static vpm_cb_fn orig_voip;

/* ------------------------------------------------------------------ */
/* debug counters (lock-free atomics; logging is rate-limited)        */
/* ------------------------------------------------------------------ */
static volatile unsigned long dbg_asr_frames;
static volatile unsigned long dbg_wakeup_calls;
static volatile unsigned long dbg_voip_calls;
static volatile unsigned long dbg_asr_bytes;
static volatile long dbg_asr_last_size = -1;
static volatile long dbg_asr_last_type = -1;

static void dbg_note(int which, int size, int type) {
    /* which: 0 asr, 1 wakeup, 2 voip. Log first 5 calls per source, then a
     * summary every 10000 asr frames. Cheap: no locks, no allocation. */
    unsigned long n;
    if (!cfg_debug) return;
    if (which == 0) {
        n = __sync_fetch_and_add(&dbg_asr_frames, 1);
        __sync_fetch_and_add(&dbg_asr_bytes, (unsigned long)size);
        if (n < 5 || n % 10000 == 0) {
            long ls = dbg_asr_last_size, lt = dbg_asr_last_type;
            dbg_asr_last_size = size; dbg_asr_last_type = type;
            fprintf(stderr,
                    "vpm-tap: asr #%lu size=%d type=%d (prev size=%ld type=%ld) total_bytes=%lu\n",
                    n, size, type, ls, lt, dbg_asr_bytes);
        }
    } else if (which == 1) {
        n = __sync_fetch_and_add(&dbg_wakeup_calls, 1);
        if (n < 5)
            fprintf(stderr, "vpm-tap: wakeup #%lu size=%d local_word=%d\n",
                    n, size, type);
    } else {
        n = __sync_fetch_and_add(&dbg_voip_calls, 1);
        if (n < 5)
            fprintf(stderr, "vpm-tap: voip #%lu size=%d data_type=%d\n",
                    n, size, type);
    }
}

/* ------------------------------------------------------------------ */
/* LXA1 publisher (adapted from LX06 processed-mic-tap.c)             */
/* ------------------------------------------------------------------ */
static unsigned sequence, scan_count;
static unsigned char generation[16];
static uint64_t kws_sequence;
static pid_t generation_pid;
static int generation_failed;

/* Publish-path lock. A spinlock (GCC atomics) instead of a pthread mutex:
 * the critical section is microseconds (memcpy + nonblocking sendto), the
 * callbacks fire at most every 10 ms, and it keeps the .so dependent only
 * on libc — on the device's glibc 2.25 pthread lives in libpthread.so.0,
 * which the cross toolchain would not record as NEEDED. */
static volatile int pub_spin;

static void spin_lock(volatile int *l) {
    while (__sync_lock_test_and_set(l, 1)) {
        /* Contended; the holder is in a microsecond critical section. */
        __asm__ __volatile__("" ::: "memory");
    }
}

static void spin_unlock(volatile int *l) {
    __sync_lock_release(l);
}

static struct subscriber {
    struct sockaddr_un address;
    int sender, active, seen, kws;   /* kws: 0 plain, 1 .k3, 2 kws.kt1 */
} clients[TOTAL_CLIENTS];
static int has_timestamped_stock;

static int kws_identity(void) {
    pid_t pid = getpid();
    static const unsigned char zero16[16];
    if (generation_pid != pid) {
        generation_pid = pid; generation_failed = 0; kws_sequence = 0;
        memset(generation, 0, sizeof(generation));
    }
    if (generation_failed) return 0;
    if (!memcmp(generation, zero16, 16)) {
#ifdef SYS_getrandom
        unsigned char candidate[16];
        ssize_t n = syscall(SYS_getrandom, candidate, sizeof(candidate), 1);
        if (n != (ssize_t)sizeof(candidate) ||
            !memcmp(candidate, zero16, 16)) return 0;
        memcpy(generation, candidate, sizeof(generation));
#else
        return 0;
#endif
    }
    return 1;
}

static void put_le(unsigned char *p, uint64_t v, unsigned n) {
    while (n--) { *p++ = (unsigned char)v; v >>= 8; }
}

static void rescan(void) {
    DIR *dir = opendir(TAPDIR);
    struct dirent *ent;
    int i;
    for (i = 0; i < TOTAL_CLIENTS; i++) clients[i].seen = 0;
    if (!dir) return;
    while ((ent = readdir(dir))) {
        size_t len = strlen(ent->d_name);
        int kws = len >= 4 && !strcmp(ent->d_name + len - 3, ".k3");
        if (!strcmp(ent->d_name, "kws.kt1")) kws = 2;
        if (!kws && (len < 6 || strcmp(ent->d_name + len - 5, ".sock"))) continue;
        if (len + sizeof(TAPDIR) + 1 >= sizeof(clients[0].address.sun_path)) continue;
        char path[sizeof(clients[0].address.sun_path)];
        int slot = -1;
        snprintf(path, sizeof(path), "%s/%s", TAPDIR, ent->d_name);
        for (i = 0; i < TOTAL_CLIENTS; i++)
            if (clients[i].active && !strcmp(clients[i].address.sun_path, path)) { slot = i; break; }
        if (slot >= 0) { clients[slot].seen = 1; continue; }
        int first = kws ? MAX_CLIENTS : 0;
        for (i = first; i < first + MAX_CLIENTS; i++)
            if (!clients[i].active) { slot = i; break; }
        if (slot < 0) continue;
        int fd = socket(AF_UNIX, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
        if (fd < 0) continue;
        clients[slot].sender = fd; clients[slot].active = clients[slot].seen = 1;
        clients[slot].kws = kws;
        struct sockaddr_un *address = &clients[slot].address;
        memset(address, 0, sizeof(*address));
        address->sun_family = AF_UNIX;
        snprintf(address->sun_path, sizeof(address->sun_path), "%s/%s", TAPDIR, ent->d_name);
    }
    closedir(dir);
    for (i = 0; i < TOTAL_CLIENTS; i++)
        if (clients[i].active && !clients[i].seen) {
            close(clients[i].sender); clients[i].active = 0;
        }
    has_timestamped_stock = 0;
    for (i = MAX_CLIENTS; i < TOTAL_CLIENTS; i++)
        if (clients[i].active && clients[i].kws == 2) has_timestamped_stock = 1;
}

/* Publish one complete 320-byte mono frame. Caller holds pub_spin. */
static void publish_frame(const unsigned char *pcm320) {
    struct { uint32_t magic, seq, rate, bytes; unsigned char pcm[MAX_PCM]; } packet;
    unsigned char k3[36 + FRAME_BYTES + 8];
    struct { long sec, nsec; } now;
    uint64_t stock_ms = 0;
    int has_kws = 0, k3_ok, i;

    if (!(scan_count++ % 16)) rescan();

    if (has_timestamped_stock && !syscall(SYS_clock_gettime, 1, &now))
        stock_ms = (uint64_t)now.sec * 1000 + (unsigned long)now.nsec / 1000000;

    packet.magic = 0x3141584c; /* LXA1, little endian */
    packet.seq = sequence++;
    packet.rate = 16000;
    packet.bytes = FRAME_BYTES;
    memcpy(packet.pcm, pcm320, packet.bytes);

    for (i = MAX_CLIENTS; i < TOTAL_CLIENTS; ++i)
        if (clients[i].active) { has_kws = 1; break; }
    k3_ok = has_kws && kws_identity();
    if (k3_ok) {
        memcpy(k3, "KWS3", 4); memcpy(k3 + 4, generation, 16);
        put_le(k3 + 20, kws_sequence, 8); put_le(k3 + 28, 16000, 4);
        put_le(k3 + 32, FRAME_BYTES, 4); memcpy(k3 + 36, pcm320, FRAME_BYTES);
        put_le(k3 + 356, stock_ms, 8);
        if (kws_sequence == UINT64_MAX) generation_failed = 1;
        else ++kws_sequence;
    }
    for (i = 0; i < TOTAL_CLIENTS; ++i) {
        const void *data;
        size_t size;
        if (!clients[i].active || (clients[i].kws && !k3_ok)) continue;
        data = &packet; size = 16 + packet.bytes;
        if (clients[i].kws) {
            int timed = clients[i].kws == 2;
            if (timed && !stock_ms) continue;
            memcpy(k3, timed ? "KWT1" : "KWS3", 4);
            data = k3; size = timed ? sizeof(k3) : 356;
        }
        (void)sendto(clients[i].sender, data, size, MSG_DONTWAIT | MSG_NOSIGNAL,
                     (struct sockaddr *)&clients[i].address, sizeof(clients[i].address));
    }
}

/* ------------------------------------------------------------------ */
/* frame staging: accumulate arbitrary chunks into 320-byte frames    */
/* ------------------------------------------------------------------ */
static unsigned char stage[FRAME_BYTES];
static size_t stage_used;

static void feed_mono(const int16_t *pcm, size_t samples) {
    /* Append mono int16 samples; emit complete frames. Caller holds pub_spin. */
    while (samples) {
        size_t room = (FRAME_BYTES - stage_used) / 2;
        size_t take = samples < room ? samples : room;
        memcpy(stage + stage_used, pcm, take * 2);
        stage_used += take * 2;
        pcm += take; samples -= take;
        if (stage_used == FRAME_BYTES) {
            publish_frame(stage);
            stage_used = 0;
        }
    }
}

static void feed_stereo(const int16_t *pcm, size_t samples, int channel) {
    /* Interleaved stereo int16; extract one channel, then stage as mono.
     * samples = total int16 values (2 per frame). Caller holds pub_spin. */
    size_t frames = samples / 2;
    size_t i;
    for (i = 0; i < frames; i++)
        feed_mono(pcm + i * 2 + channel, 1);
}

/* ------------------------------------------------------------------ */
/* official-bind event emission (wakeup callback)                     */
/* Replicates official-bind.h (lx06_bind_name_ok,                    */
/* lx06_official_bind_signal_at, lx06_official_kws_enabled) and     */
/* native-wake-bridge.c record_wake, but without the LX06-only       */
/* processed-mic-tap.so. Called from wakeup_wrap AFTER the original  */
/* callback returns. All failures are silent; nothing here may       */
/* block, delay, or swallow the original callback.                   */
/* ------------------------------------------------------------------ */
#define BIND_PATH "/data/wakeword/official_bind"
#define BIND_EVENT "/tmp/lx06-official-bind-wake"
#define BIND_SWITCH "/data/wakeword/official_xiaoai"
#define NATIVE_EVENT "/tmp/lx06-native-wake"

static volatile unsigned bind_serial;   /* ++ per emitted wake, like bridge */
static volatile int bind_spin;          /* serializes emission (tmp files) */
static volatile unsigned long dbg_bind_emitted;
static volatile unsigned long dbg_bind_skipped;

static int bind_name_ok(const char *s) {
    size_t n, i;
    if (!s) return 0;
    n = strlen(s);
    if (!n || n > 64 || s[0] == '.') return 0;
    for (i = 0; i < n; i++) {
        char c = s[i];
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
              (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-'))
            return 0;
    }
    return 1;
}

/* Missing file = on. Only a leading '0' turns the official keyword off. */
static int bind_official_enabled(void) {
    char c = '1';
    int fd = open(BIND_SWITCH, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 1;
    if (read(fd, &c, 1) < 0) c = '1';
    close(fd);
    return c != '0';
}

/* Read official_bind, trim trailing \n \r space, validate. 1 = valid id. */
static int bind_read_id(char *out, size_t cap) {
    char buf[80];
    ssize_t n;
    int fd;
    if (!out || cap < 2) return 0;
    out[0] = 0;
    fd = open(BIND_PATH, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return 0;
    n = read(fd, buf, sizeof(buf) - 1);
    close(fd);
    if (n < 0) return 0;
    while (n > 0 && (buf[n - 1] == '\n' || buf[n - 1] == '\r' || buf[n - 1] == ' ')) n--;
    buf[n] = 0;
    if (!buf[0]) return 0;
    if (!bind_name_ok(buf) || (size_t)n >= cap) return 0;
    memcpy(out, buf, (size_t)n + 1);
    return 1;
}

/* Atomic write: <path>.tmp then rename. Returns 0 on success. */
static int bind_write_atomic(const char *path, const char *data, size_t len) {
    char tmp[256];
    int fd, ok = 0;
    if (strlen(path) + 5 >= sizeof(tmp)) return -1;
    snprintf(tmp, sizeof(tmp), "%s.tmp", path);
    fd = open(tmp, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0644);
    if (fd < 0) return -1;
    if (len > 0 && write(fd, data, len) == (ssize_t)len) ok = 1;
    if (close(fd) != 0) ok = 0;
    if (!ok || rename(tmp, path) != 0) { unlink(tmp); return -1; }
    return 0;
}

static void emit_official_bind(void) {
    char id[65];
    char line[96];
    int n;
    unsigned serial;
    if (!cfg_pub_bind) return;
    if (!bind_official_enabled()) {
        __sync_fetch_and_add(&dbg_bind_skipped, 1);
        return;
    }
    if (!bind_read_id(id, sizeof(id))) {
        __sync_fetch_and_add(&dbg_bind_skipped, 1);
        return;
    }
    spin_lock(&bind_spin);
    /* Bind event: "<id>\n" — webd lx06_bind_poll() claims it by rename,
     * reads it, strips the trailing '\n', and compares with official_bind. */
    n = snprintf(line, sizeof(line), "%s\n", id);
    if (n > 0)
        (void)bind_write_atomic(BIND_EVENT, line, (size_t)n);
    /* Native-wake marker: "official <serial> 1\n" — webd
     * ww_official_priority() and the listen window treat a fresh
     * "official " line as an official wake (suppresses local dispatch). */
    serial = (unsigned)__sync_add_and_fetch(&bind_serial, 1);
    n = snprintf(line, sizeof(line), "official %u 1\n", serial);
    if (n > 0)
        (void)bind_write_atomic(NATIVE_EVENT, line, (size_t)n);
    spin_unlock(&bind_spin);
    __sync_fetch_and_add(&dbg_bind_emitted, 1);
    if (cfg_debug)
        fprintf(stderr, "vpm-tap: bind emitted id=%s serial=%u\n", id, serial);
}

/* ------------------------------------------------------------------ */
/* callback wrappers: copy first, then call the original              */
/* ------------------------------------------------------------------ */
static void asr_wrap(void *ctx, const void *data, int size, int data_type) {
    int saved_errno = errno;
    load_config();
    dbg_note(0, size, data_type);
    if (cfg_pub_asr && data && size > 0) {
        /* Copy under lock; never block, never modify data, never fail the
         * original path. Any publish error is silently dropped. */
        spin_lock(&pub_spin); {
            if (cfg_asr_ch == 0)
                feed_mono((const int16_t *)data, (size_t)size / 2);
            else
                feed_stereo((const int16_t *)data, (size_t)size / 2, cfg_asr_ch - 1);
            spin_unlock(&pub_spin);
        }
    }
    errno = saved_errno;
    if (orig_asr) orig_asr(ctx, data, size, data_type);
    errno = saved_errno;
}

static void wakeup_wrap(void *ctx, const void *data, int size, int local_word) {
    int saved_errno = errno;
    load_config();
    dbg_note(1, size, local_word);
    /* Wakeup is a whole segment, not a stream. Publish only if explicitly
     * enabled; otherwise just observe (log) and pass through. */
    if (cfg_pub_wakeup && data && size > 0) {
        spin_lock(&pub_spin); {
            feed_mono((const int16_t *)data, (size_t)size / 2);
            spin_unlock(&pub_spin);
        }
    }
    errno = saved_errno;
    if (orig_wakeup) orig_wakeup(ctx, data, size, local_word);
    errno = saved_errno;
    /* Official-bind event: after the original callback, so emission can
     * never delay or swallow the official wake handling. Silent on any
     * failure; unbound or switched-off wakes emit nothing. */
    emit_official_bind();
    errno = saved_errno;
}

static void voip_wrap(void *ctx, const void *data, int size, int data_type) {
    int saved_errno = errno;
    load_config();
    dbg_note(2, size, data_type);
    if (cfg_pub_voip && data && size > 0) {
        spin_lock(&pub_spin); {
            feed_mono((const int16_t *)data, (size_t)size / 2);
            spin_unlock(&pub_spin);
        }
    }
    errno = saved_errno;
    if (orig_voip) orig_voip(ctx, data, size, data_type);
    errno = saved_errno;
}

/* ------------------------------------------------------------------ */
/* vpm_init interposition                                             */
/* ------------------------------------------------------------------ */
int vpm_init(void *config) {
    static vpm_init_fn real_init;
    int saved_errno;
    void *slot;
    int rc;

    load_config();
    if (!real_init) {
        real_init = (vpm_init_fn)dlsym(RTLD_NEXT, "vpm_init");
        if (!real_init) {
            if (cfg_debug)
                fprintf(stderr, "vpm-tap: dlsym(RTLD_NEXT, vpm_init) failed\n");
            errno = ENOSYS;
            return -1;
        }
    }
    if (!config) return real_init(config);

    /* Swap the three data callbacks for our wrappers. Save the originals
     * (which may be NULL). A slot is wrapped even when it is NULL: VPM
     * only invokes a callback whose pointer is non-NULL, and mipns may
     * leave the asr slot NULL (it only needs wakeup for flexkws) — without
     * a wrapper installed, asr audio is never delivered at all. The
     * wrappers call the original only `if (orig_*)`, so NULL is safe.
     * Slots that already hold our wrappers are left alone (re-init). */
    slot = *(void **)((char *)config + CFG_OFF_WAKEUP);
    if (slot != (void *)wakeup_wrap) {
        orig_wakeup = (vpm_cb_fn)slot;
        *(void **)((char *)config + CFG_OFF_WAKEUP) = (void *)wakeup_wrap;
    }
    slot = *(void **)((char *)config + CFG_OFF_ASR);
    if (slot != (void *)asr_wrap) {
        orig_asr = (vpm_cb_fn)slot;
        *(void **)((char *)config + CFG_OFF_ASR) = (void *)asr_wrap;
    }
    slot = *(void **)((char *)config + CFG_OFF_VOIP);
    if (slot != (void *)voip_wrap) {
        orig_voip = (vpm_cb_fn)slot;
        *(void **)((char *)config + CFG_OFF_VOIP) = (void *)voip_wrap;
    }
    if (cfg_debug)
        fprintf(stderr,
                "vpm-tap: vpm_init wrapped (wakeup=%p asr=%p voip=%p)\n",
                (void *)orig_wakeup, (void *)orig_asr, (void *)orig_voip);

    saved_errno = errno;
    rc = real_init(config);
    errno = saved_errno;
    return rc;
}
