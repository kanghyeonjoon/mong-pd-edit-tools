"""Re-transcribe the whole live timeline as it plays now (read only): the A1 voice put at its timeline places
(pause_plan.analyse), cut into pieces of at most 20 s at pauses and transcribed one by one with word times
(레퍼런스 채널 retranscribe.py). Writes work/pause/live_words.json (timeline seconds) and its .sig (the A1 layout it was
made from; caption_sync.py uses the words only while the layout is the same).

Usage: asr-venv python listen_live.py
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pause_plan as pp  # noqa: E402

RETRANS = os.path.expanduser("~/.claude/skills/reference-edit/scripts/mac-premiere/retranscribe.py")
PROMPT = ("출연자B. 편마다 그 편에 나오는 이름, 숫자, 전문 용어를 쉼표로 이어 적어 "
          "받아쓰기를 돕습니다. 예시 용어 하나, 예시 용어 둘, 구독과 좋아요.")


def main():
    live = pp.read_live()
    pp.analyse(live)
    plan = os.path.join(pp.OUT, "retrans_plan.json")
    json.dump({"keep": [[0.0, live["end"] / pp.FPS]], "asr_prompt": PROMPT}, open(plan, "w", encoding="utf-8"),
              ensure_ascii=False)
    out = os.path.join(pp.OUT, "live_words.json")
    subprocess.run([sys.executable, RETRANS, pp.OUT, plan, out], check=True)
    open(out + ".sig", "w").write(hashlib.md5(json.dumps(live["a1"]).encode()).hexdigest())
    print(len(json.load(open(out, encoding="utf-8"))), "words; end", live["end"])


if __name__ == "__main__":
    main()
