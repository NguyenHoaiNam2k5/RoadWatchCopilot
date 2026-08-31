"""Sinh file âm thanh cho mục "cảnh báo giọng nói" của landing page.

Dùng đúng PiperSynthesizer mà web_demo chạy — không phải một lần gọi piper
chung chung — nên câu nghe được trên trang đi qua cùng đường validate và cùng
voice model với runtime. Chạy lại khi câu thoại đổi:

    edge_agent/.venv/bin/python training/landing_v2/tools/gen_voice.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "web_demo" / "backend"))

from roadwatch.tts import PiperSynthesizer  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "public" / "voice"

# slug phải khớp với ALERTS trong src/App.tsx — chỉ các câu THỰC SỰ ra loa
LINES = [
    ("fcw", "Cảnh báo va chạm"),
    ("vru", "Người đi bộ phía trước; giảm tốc độ."),
    ("cutin", "Ô tô nhập làn từ bên phải. Hãy chú ý."),
    ("cross", "Xe máy cắt ngang từ bên trái."),
    ("brake", "Ô tô phía trước đang giảm tốc. Hãy chú ý."),
    ("ldw", "Cảnh báo lệch làn bên trái."),
    ("speed", "Giới hạn 80 ki-lô-mét/giờ phía trước."),
]

# Hai dòng HUD ("biển cấm đi vào chưa rõ hướng", "nhiều biển tốc độ") cố tình
# KHÔNG có file: chúng không được phát ra loa. Sinh audio cho chúng sẽ mâu
# thuẫn với chính ranh giới mà trang tuyên bố.


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    synth = PiperSynthesizer()
    if not synth.available():
        raise SystemExit(f"Thiếu voice model: {synth.voice_path}")

    manifest = []
    for slug, text in LINES:
        audio = synth.synthesize(text)
        wav = OUT / f"{slug}.wav"
        wav.write_bytes(audio.wav)
        mp3 = OUT / f"{slug}.mp3"
        # 48 kbps mono là quá đủ cho giọng 22.05 kHz và giữ tổng payload nhỏ
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav),
             "-ac", "1", "-b:a", "48k", str(mp3)],
            check=True,
        )
        dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(mp3)],
            check=True, capture_output=True, text=True).stdout.strip())
        wav.unlink()
        manifest.append({
            "slug": slug,
            "text": text,
            "seconds": round(dur, 2),
            "bytes": mp3.stat().st_size,
            "synthesis_ms": round(audio.synthesis_ms, 1),
        })
        print(f"{slug:10s} {dur:5.2f}s  {mp3.stat().st_size / 1024:6.1f} KB  "
              f"tổng hợp {audio.synthesis_ms:6.1f} ms")

    meta = {
        "provider": synth.provider,
        "voice": synth.voice_path.name,
        "sample_rate": 22050,
        "encoded": "mp3 mono 48 kbps",
        "lines": manifest,
    }
    (OUT / "manifest.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total = sum(m["bytes"] for m in manifest)
    print(f"\ntổng {total / 1024:.1f} KB cho {len(manifest)} câu")


if __name__ == "__main__":
    main()
