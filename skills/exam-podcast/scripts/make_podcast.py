#!/usr/bin/env python3
"""Turn a two-host script into one MP3 with Xiaomi MiMo TTS, without Open Notebook.

Script format: one line per utterance, "名字：内容". Lines starting with # are skipped.

Usage:
  python3 make_podcast.py 08.txt                      # -> 08.mp3 next to the script, 1.3x speed
  python3 make_podcast.py 08.txt -o 第八讲.mp3 --speed 1.0
  python3 make_podcast.py 08.txt --voices "阿晴=冰糖,大鹏=白桦"
  python3 make_podcast.py 08.txt --check              # validate only, no API calls

API key: read from the MIMO_API_KEY environment variable, otherwise from the
macOS Keychain item "mimo-api-key". It is never printed or written to disk.

Each line is cached in ~/.cache/exam-podcast/clips by (voice, style, text), so
after editing a script only the changed lines are synthesized again. Speed is
applied to the finished mix (pitch preserved), so changing it costs no API calls.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://api.xiaomimimo.com/v1/chat/completions"
MODEL = "mimo-v2.5-tts"
VOICES = {"阿晴": "冰糖", "大鹏": "白桦"}
STYLE = "中文知识播客里两个朋友在闲聊，口语化、自然、放松，语速适中，像在跟熟人聊天，不要播音腔，不要朗读腔。"
GAP_SWITCH = 0.25  # seconds of silence when the speaker changes
GAP_SAME = 0.12    # seconds of silence between two lines of the same speaker
RATE = 24000
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "exam-podcast" / "clips"
LINE_RE = re.compile(r"^\s*([^:：#]{1,20})\s*[:：]\s*(.+?)\s*$")


def parse(path, voices):
    lines = []
    for no, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = LINE_RE.match(raw)
        if not m:
            sys.exit(f"第 {no} 行格式不对（要写成「名字：内容」）：{raw[:40]}")
        name, text = m.group(1).strip(), m.group(2)
        if name not in voices:
            sys.exit(f"第 {no} 行的说话人「{name}」没有配置音色，可选：{'、'.join(voices)}（用 --voices 指定）")
        lines.append((name, text))
    if not lines:
        sys.exit("稿子里没有台词")
    return lines


def api_key():
    key = os.environ.get("MIMO_API_KEY", "").strip()
    if not key:
        try:
            key = subprocess.run(
                ["security", "find-generic-password", "-s", "mimo-api-key", "-w"],
                capture_output=True, text=True, check=True).stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            key = ""
    if not key:
        sys.exit("没找到 MiMo API Key：请设置环境变量 MIMO_API_KEY，或存进钥匙串（服务名 mimo-api-key）")
    return key


def synth(key, voice, text, style):
    messages = ([{"role": "user", "content": style}] if style else []) + [{"role": "assistant", "content": text}]
    body = json.dumps({"model": MODEL, "messages": messages,
                       "audio": {"format": "wav", "voice": voice}}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Content-Type": "application/json", "api-key": key, "Authorization": f"Bearer {key}"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
            return base64.b64decode(data["choices"][0]["message"]["audio"]["data"])
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if e.code in (400, 401, 403):
                sys.exit(f"MiMo 拒绝了请求（HTTP {e.code}）：{msg}")
            err = f"HTTP {e.code} {msg}"
        except Exception as e:  # network hiccups, DNS, malformed reply
            err = repr(e)
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"合成失败（已重试）：{text[:30]}… {err}")


def normalize(src, dst):
    """Convert any clip to 24 kHz mono 16-bit WAV so clips can be joined directly."""
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src),
                    "-ar", str(RATE), "-ac", "1", "-sample_fmt", "s16", str(dst)], check=True)


def main():
    ap = argparse.ArgumentParser(description="用 MiMo 语音把双人稿子做成一个 MP3")
    ap.add_argument("script")
    ap.add_argument("-o", "--output")
    ap.add_argument("--speed", type=float, default=1.3, help="成品倍速，默认 1.3，变速不变调")
    ap.add_argument("--voices", default=",".join(f"{k}={v}" for k, v in VOICES.items()),
                    help="说话人=音色，逗号分隔；音色可选 冰糖 茉莉 苏打 白桦 等")
    ap.add_argument("--style", default=STYLE, help="给配音的整体风格说明，传空字符串则不加")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--check", action="store_true", help="只检查稿子格式，不调接口")
    args = ap.parse_args()

    if not 0.5 <= args.speed <= 2.0:
        sys.exit("--speed 要在 0.5 到 2.0 之间")
    voices = dict(pair.split("=", 1) for pair in args.voices.replace("，", ",").split(",") if "=" in pair)
    lines = parse(args.script, voices)
    chars = sum(len(t) for _, t in lines)
    print(f"{len(lines)} 句，{chars} 字")
    if args.check:
        return

    out = Path(args.output) if args.output else Path(args.script).with_suffix(".mp3")
    cache = CACHE
    cache.mkdir(parents=True, exist_ok=True)
    key = api_key()

    def clip(item):
        name, text = item
        voice = voices[name]
        h = hashlib.sha1(f"{MODEL}|{voice}|{args.style}|{text}".encode()).hexdigest()[:16]
        path = cache / f"{h}.wav"
        if not path.exists():
            raw = cache / f"{h}.raw.wav"
            raw.write_bytes(synth(key, voice, text, args.style))
            normalize(raw, path)
            raw.unlink()
        return path

    done = 0
    paths = []
    with ThreadPoolExecutor(args.workers) as pool:
        for p in pool.map(clip, lines):
            paths.append(p)
            done += 1
            if done % 10 == 0 or done == len(lines):
                print(f"  {done}/{len(lines)}", flush=True)

    joined = cache / f"_joined_{os.getpid()}.wav"
    with wave.open(str(joined), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        prev = None
        for (name, _), p in zip(lines, paths):
            if prev is not None:
                gap = GAP_SAME if name == prev else GAP_SWITCH
                w.writeframes(b"\x00\x00" * int(RATE * gap))
            with wave.open(str(p), "rb") as r:
                w.writeframes(r.readframes(r.getnframes()))
            prev = name
    out.parent.mkdir(parents=True, exist_ok=True)
    tempo = ["-filter:a", f"atempo={args.speed}"] if args.speed != 1.0 else []
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(joined), *tempo,
                    "-codec:a", "libmp3lame", "-q:a", "3", str(out)], check=True)
    joined.unlink()
    secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout or 0)
    print(f"完成：{out}（{int(secs // 60)} 分 {int(secs % 60)} 秒）")


if __name__ == "__main__":
    main()
