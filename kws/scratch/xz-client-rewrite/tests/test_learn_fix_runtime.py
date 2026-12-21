"""Learn-fix whole chain: question TTS jitter, awaiting answer, judge, next.

Mock Xiaozhi server + real learn_watch.sh + fake aplay that paces playback
at realtime and records the downlink PCM for continuity analysis.
"""
import base64
import hashlib
import json
import math
import os
import queue
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_runtime_integration import OpusCodec, recv_client_frame, recv_exact, send_server_binary, send_server_text

ROOT = Path(__file__).resolve().parents[2]
BINARY = Path(os.environ.get("XZ_CLIENT_BINARY", ROOT / "xz-client-work/build/tests/xz_client_learn_fix"))


class Server:
    def __init__(self):
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(10)
        self.port = self.listener.getsockname()[1]
        self.frames = queue.Queue()
        self.conn = None

    def accept(self):
        self.conn, _ = self.listener.accept()
        self.conn.settimeout(15)
        request = bytearray()
        while not request.endswith(b"\r\n\r\n"):
            request.extend(recv_exact(self.conn, 1))
        key = next(line.split(b":", 1)[1].strip() for line in request.split(b"\r\n")
                   if line.lower().startswith(b"sec-websocket-key:"))
        accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
        self.conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                          b"Connection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        try:
            while True:
                opcode, data = recv_client_frame(self.conn)
                self.frames.put((opcode, data, time.monotonic()))
        except Exception:
            self.frames.put((None, b"", time.monotonic()))

    def wait_text(self, kind, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            opcode, data, _ = self.frames.get(timeout=max(0.1, deadline - time.monotonic()))
            if opcode == 1:
                msg = json.loads(data)
                if msg.get("type") == kind:
                    return msg
        raise AssertionError(f"no {kind} from client")

    def rpc(self, number, method, **params):
        send_server_text(self.conn, {"type": "mcp", "session_id": "learn-fix", "payload": {
            "jsonrpc": "2.0", "id": number, "method": method, "params": params}})
        result = self.wait_text("mcp")["payload"]
        assert result["id"] == number, result
        return result["result"]

    def drain(self, seconds):
        end = time.monotonic() + seconds
        got = []
        while time.monotonic() < end:
            try:
                got.append(self.frames.get(timeout=max(0.05, end - time.monotonic())))
            except queue.Empty:
                break
        return got


def tone_frame(rate=16000, samples=960, freq=440, amp=6000):
    return array("h", (int(amp * math.sin(2 * math.pi * freq * i / rate))
                       for i in range(samples))).tobytes()


def main():
    root = Path(tempfile.mkdtemp(prefix="learn-fix-"))
    shutil.copy(ROOT / "learn_watch.sh", root / "learn_watch.sh")
    (root / "learn_watch.sh").chmod(0o755)
    aplay = root / "aplay"
    aplay.write_text(
        "#!/usr/bin/env python3\n"
        "import sys, time\n"
        "out = open('reply.raw', 'wb')\n"
        "log = open('reply.log', 'w')\n"
        "start = time.monotonic()\n"
        "total = 0\n"
        "while True:\n"
        "    data = sys.stdin.buffer.read(1920)\n"
        "    if not data: break\n"
        "    out.write(data); out.flush()\n"
        "    total += len(data)\n"
        "    log.write('%.3f %d\\n' % (time.monotonic() - start, total)); log.flush()\n"
        "    time.sleep(len(data) / 48000.0)\n")
    aplay.chmod(0o755)
    os.mkfifo(root / "mic.fifo")

    mic_stop = threading.Event()
    mic_mode = {"speech": False}

    def mic_writer():
        fd = os.open(root / "mic.fifo", os.O_WRONLY)
        silence = bytes(1920)
        tone = tone_frame()
        while not mic_stop.is_set():
            os.write(fd, tone if mic_mode["speech"] else silence)
            time.sleep(0.06)
        os.close(fd)

    server = Server()
    env = {**os.environ,
           "XZ_WS_URL": f"ws://127.0.0.1:{server.port}/ws",
           "XZ_DEVICE_ID": "02:00:00:00:00:02", "XZ_CLIENT_ID": "learn-fix",
           "XZ_ACCESS_TOKEN": "public-test-token", "XZ_MIC_FIFO": "mic.fifo",
           "XZ_PLAYBACK": "1", "XZ_APLAY": str(aplay),
           "XZ_MCP_SCRIPTS": json.dumps([{"id": "row_learn", "fields": {"script": "learn_watch.sh"}}]),
           "XZ_WAKE_TEXT": "", "XZ_HOME": str(root),
           "XZ_WAKE_GREETINGS": json.dumps([{"id": "row_1", "fields": {"text": "你好"}}]),
           "XZ_TIMELINE_FILE": str(root / "timeline.log"),
           "XZ_TALK_LOG": str(root / "talk.log"),
           "XZ_LEARN_REARM_MS": "2000", "XZ_MIC_LIVE_MS": "1000",
           "XZ_IDLE_TIMEOUT_MS": "3000",
           "LEARN_STATE_DIR": str(root / "learn-state"),
           "LEARN_LANGUAGE_MODE": "yue_only"}
    proc = subprocess.Popen([str(BINARY)], cwd=root, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        server.accept()
        assert server.wait_text("hello")["features"]["mcp"] is True
        send_server_text(server.conn, {
            "type": "hello", "version": 1, "transport": "websocket", "session_id": "learn-fix",
            "audio_params": {"format": "opus", "sample_rate": 24000, "channels": 1, "frame_duration": 60}})
        assert server.wait_text("listen")["state"] == "start"
        threading.Thread(target=mic_writer, daemon=True).start()

        listed = server.rpc(1, "tools/list")["tools"]
        assert {t["name"] for t in listed} == {"self.learn.next", "self.learn.judge", "self.learn.progress"}
        desc = {t["name"]: t["description"] for t in listed}
        assert "等孩子答" in desc["self.learn.next"] and "不告别" in desc["self.learn.next"], desc

        # Quiet mic frames are gated by the first-voice guard, then speech opens it.
        time.sleep(1.2)
        mic_mode["speech"] = True
        time.sleep(0.8)
        mic_mode["speech"] = False
        send_server_text(server.conn, {"type": "stt", "text": "学粤语"})
        send_server_text(server.conn, {"type": "llm", "text": "好\"开始\"\n练习", "emotion": "happy"})

        out = server.rpc(2, "tools/call", name="self.learn.next", arguments={"query": "开始"})
        text = out["content"][0]["text"]
        assert not out["isError"] and text.startswith("say=跟我读："), text
        target = re.search(r"^target=(.+)$", text, re.M).group(1)
        item = re.search(r"^item_id=(.+)$", text, re.M).group(1)
        assert "等孩子答" in text and "不说走开" in text, text

        # Question TTS: 40 opus frames (2.4 s) with three 250 ms arrival gaps.
        codec = OpusCodec()
        packet = codec.encode_pcm(24000, [int(6000 * math.sin(2 * math.pi * 440 * i / 24000))
                                          for i in range(1440)])
        send_server_text(server.conn, {"type": "tts", "state": "start", "text": ""})
        send_server_text(server.conn, {"type": "tts", "state": "sentence_start",
                                       "text": f"跟我读：{target}。你说一遍。"})
        for i in range(40):
            send_server_binary(server.conn, packet)
            time.sleep(0.22 if i in (9, 19, 29) else 0.05)
        send_server_text(server.conn, {"type": "tts", "state": "stop", "text": ""})

        # Awaiting answer: idle timeout is 3 s, but learn rearm keeps it alive.
        frames = server.drain(4.5)
        listens = [json.loads(d) for op, d, _ in frames if op == 1 and json.loads(d).get("type") == "listen"]
        assert len(listens) >= 2, f"expected resume + rearm listen/start, got {listens}"
        assert proc.poll() is None, "client must not idle-exit while awaiting the answer"

        # Child answers; judge, then next question, then progress.
        mic_mode["speech"] = True
        time.sleep(0.6)
        mic_mode["speech"] = False
        send_server_text(server.conn, {"type": "stt", "text": target})
        out = server.rpc(3, "tools/call", name="self.learn.judge", arguments={"query": target})
        assert "verdict=correct" in out["content"][0]["text"], out
        out = server.rpc(4, "tools/call", name="self.learn.next", arguments={"query": "开始"})
        assert f"item_id={item}" not in out["content"][0]["text"], out
        out = server.rpc(5, "tools/call", name="self.learn.progress", arguments={"query": "进度"})
        assert "today_stars=" in out["content"][0]["text"], out

        send_server_text(server.conn, {"type": "goodbye"})
        assert proc.wait(8) == 0
    finally:
        mic_stop.set()
        if proc.poll() is None:
            proc.kill()

    timeline = (root / "timeline.log").read_text(encoding="utf-8", errors="replace")
    for needle in ('event=SERVER_TEXT kind=stt', 'text="学粤语"',
                   'event=SERVER_TEXT kind=llm', '\\"开始\\"', '\\n练习',
                   'event=SERVER_TEXT kind=tts', 'text="跟我读：',
                   'event=LEARN_AWAITING_ANSWER', 'event=LEARN_AWAIT_LISTEN_REARM',
                   'event=MIC_LIVE', 'event=TTS_RX_GAP', 'event=SESSION_SUMMARY'):
        assert needle in timeline, f"missing {needle}\n{timeline[-3000:]}"
    summary = [l for l in timeline.splitlines() if "SESSION_SUMMARY" in l][-1]
    fields = dict(kv.split("=", 1) for kv in summary.split("event=SESSION_SUMMARY ", 1)[1].split())
    assert int(fields["mic_read"]) > 50, summary
    assert int(fields["mic_gated"]) >= 10, summary
    assert int(fields["mic_frames"]) > 20, summary
    assert int(fields["tts_frames"]) == 40, summary
    assert int(fields["tts_max_gap_ms"]) >= 200, summary

    # Downlink recording analysis: duration, silence runs, first-byte delay.
    raw = (root / "reply.raw").read_bytes()
    samples = array("h"); samples.frombytes(raw[:len(raw) // 2 * 2])
    duration = len(samples) / 24000.0
    silent = sum(1 for v in samples if abs(v) < 50)
    longest = run = 0
    for v in samples:
        run = run + 1 if abs(v) < 50 else 0
        longest = max(longest, run)
    log = [line.split() for line in (root / "reply.log").read_text().splitlines()]
    print(f"downlink: bytes={len(raw)} duration={duration:.2f}s silent={silent/len(samples):.1%} "
          f"longest_silence={longest/24000*1000:.0f}ms chunks={len(log)}")
    print("summary:", summary)
    assert 2.2 <= duration <= 3.2, duration
    assert silent / len(samples) < 0.20, silent / len(samples)
    assert longest / 24000 < 0.35, longest / 24000
    exit_line = [l for l in timeline.splitlines() if "PLAYBACK_EXIT" in l]
    print("playback:", exit_line[-1] if exit_line else "none")
    print("LEARN_FIX_RUNTIME_OK", root)


if __name__ == "__main__":
    main()
