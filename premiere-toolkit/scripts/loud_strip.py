"""10 ms loudness of the live voice (work/pause/audio16k.raw, timeline seconds) or of the main mic source
(audio/A396_16k.wav, master T) as a strip of characters, to place a cut on the sound. Read only.

Usage: loud_strip.py live|src|voice t0 t1 [t0 t1 ...]
  live: the edit as it plays (timeline seconds); src: the camera mic; voice: the Adobe Podcast voice (both master T)
  ' ' under -60 dB, '.' -60~-45, 'o' -45~-35, 'O' -35~-25, '#' over -25 (10 ms each, | every 0.1 s)
"""
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402


def main():
    kind, args = sys.argv[1], [float(a) for a in sys.argv[2:]]
    if kind == "live":
        x, base = np.fromfile(os.path.join(W, "work", "pause", "audio16k.raw"), dtype="<i2").astype(np.float32) / 32768, 0.0
    elif kind == "voice":
        import subprocess
        key = cams.MIC[0]   # 19편: the episode's main mic (was 12편's A396)
        src = os.path.join(W, "work", "audio48", key + "_enhanced.wav")
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src,
                              "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
        x, base = np.frombuffer(raw, np.int16).astype(np.float32) / 32768, cams.FILES[key][1]
    else:
        with wave.open(os.path.join(W, "audio", cams.MIC[0] + "_16k.wav"), "rb") as w:
            x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        base = cams.FILES[cams.MIC[0]][1]
    for t0, t1 in zip(args[::2], args[1::2]):
        t = t0
        while t < t1 - 1e-6:
            row = ""
            for k in range(100):
                q = t + k * 0.01
                if q >= t1:
                    break
                s = x[max(0, int((q - base) * 16000)):int((q - base + 0.01) * 16000)]
                db = 10 * np.log10(float((s ** 2).mean()) + 1e-10) if len(s) else -99
                row += ("|" if k % 10 == 0 else "") + (" " if db < -60 else "." if db < -45 else "o" if db < -35 else "O" if db < -25 else "#")
            m = int(t // 60)
            print(f"{kind} {m}:{t - 60 * m:05.2f} {row}")
            t += 1.0


if __name__ == "__main__":
    main()
