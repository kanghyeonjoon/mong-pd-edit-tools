"""Survey every camera file of the episode from its keyframes (read only): where the head is, how bright the wall
is, where the red cup on the desk is, and whether the other speaker leans into the frame's right edge.

Usage: frame_survey.py [KEY ...]      (default: every key in cams.FILES) -> analysis/frame_survey.json

Per keyframe (about one a second, decoded at 480x270):
  head  (x, top): centre x of the top of the biggest dark (hair) blob and its top edge, as fractions of the frame,
        the same measure cams.HEAD keeps (17편: 1S7A0750 0.575 / 0.289, Canon C441 0.408 / 0.123)
  wall  mean luma (0-255) of a plain wall patch beside the head (cams.GRADE matches files on it)
  cup   (x0, x1, y0, y1) of the biggest red blob (the logo cup), or None
  edge  share of dark pixels in the right 8 % strip above the desk (the other speaker leaning in; cams.EDGE_R)
Prints a summary per file: medians and the spread of head and wall, the cup's range, and the times the edge is dark.
"""
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW, FH = 480, 270
# search boxes (x0, x1, y0, y1) as fractions: hair, wall patch; the 1S7A is the woman's one-shot, the Canon the man's
# 19편: the 1S7A is her side profile (hair x 0.53-0.80 from the frame top), the Canon her wide front (hair x 0.56-0.70,
# top 0.40); the wall left of her in both
BOX = {"S": {"hair": (0.40, 0.90, 0.00, 0.75), "wall": (0.05, 0.35, 0.05, 0.40)},
       "A": {"hair": (0.45, 0.80, 0.25, 0.75), "wall": (0.05, 0.40, 0.05, 0.35)}}


def frames(path, each):
    """Call each(RGB uint8 FHxFWx3) for every keyframe as it is decoded; return the keyframes' pts in seconds.
    stderr (showinfo) goes to a file: read from a pipe after stdout it filled up and stalled ffmpeg (12-13)."""
    import tempfile
    with tempfile.TemporaryFile() as errf:
        cmd = ["ffmpeg", "-v", "info", "-skip_frame", "nokey", "-i", path, "-an", "-vf",
               f"scale={FW}:{FH},showinfo", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf)
        n = FW * FH * 3
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            each(np.frombuffer(buf, np.uint8).reshape(FH, FW, 3))
        p.wait()
        errf.seek(0)
        err = errf.read().decode("utf-8", "replace")
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", err)]


def crop(a, box):
    x0, x1, y0, y1 = box
    return a[int(y0 * FH):int(y1 * FH), int(x0 * FW):int(x1 * FW)]


def measure(img, kind):
    rgb = img.astype(np.int16)
    y = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])
    out = {"wall": round(float(crop(y, BOX[kind]["wall"]).mean()), 1)}
    # hair: the biggest dark blob inside the box
    x0, x1, y0, y1 = BOX[kind]["hair"]
    sub = (crop(y, BOX[kind]["hair"]) < 60).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(sub, 8)
    out["head"] = None
    if n > 1:
        i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        if st[i, cv2.CC_STAT_AREA] > 150:
            top, hgt = st[i, cv2.CC_STAT_TOP], st[i, cv2.CC_STAT_HEIGHT]
            band = lab[top:top + max(3, int(hgt * 0.3))] == i
            xs = np.nonzero(band)[1]
            out["head"] = (round((x0 * FW + xs.mean()) / FW, 4), round((y0 * FH + top) / FH, 4))
    # red cup
    red = ((rgb[..., 0] > 110) & (rgb[..., 0] - rgb[..., 1] > 50) & (rgb[..., 0] - rgb[..., 2] > 40)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(red, 8)
    out["cup"] = None
    if n > 1:
        i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        if st[i, cv2.CC_STAT_AREA] > 40:
            l, t, w, h = (int(v) for v in st[i, :4])
            out["cup"] = (round(l / FW, 4), round((l + w) / FW, 4), round(t / FH, 4), round((t + h) / FH, 4))
    if kind == "S":
        out["edge"] = round(float((crop(y, (0.92, 1.0, 0.0, 0.62)) < 70).mean()), 3)
    return out


def main():
    keys = sys.argv[1:] or list(cams.FILES)
    path = os.path.join(W, "analysis", "frame_survey.json")
    res = json.load(open(path)) if os.path.exists(path) else {}
    for key in keys:
        name, off, dur = cams.FILES[key]
        kind = "S" if key.startswith("S") else "A"
        rows = []
        pts = frames(os.path.join(cams.SRC, name), lambda img: rows.append(measure(img, kind)))
        if len(pts) < len(rows):
            raise SystemExit(f"{key}: {len(rows)} keyframes but {len(pts)} times")
        for m, t in zip(rows, pts):
            m.update(t=round(t, 3), T=round(t + off, 3))
        res[key] = rows
        heads = np.array([r["head"] for r in rows if r["head"]])
        walls = np.array([r["wall"] for r in rows])
        cups = np.array([r["cup"] for r in rows if r["cup"]])
        print(f"{key}: {len(rows)} keyframes over {dur:.0f} s")
        if len(heads):
            print(f"  head x {np.median(heads[:, 0]):.3f} (10-90 % {np.percentile(heads[:, 0], 10):.3f}-"
                  f"{np.percentile(heads[:, 0], 90):.3f}), top {np.median(heads[:, 1]):.3f}")
        print(f"  wall {np.median(walls):.1f} (10-90 % {np.percentile(walls, 10):.1f}-{np.percentile(walls, 90):.1f})")
        if len(cups):
            print(f"  cup x0 {np.median(cups[:, 0]):.3f} ({cups[:, 0].min():.3f}-{cups[:, 0].max():.3f}), "
                  f"x1 {np.median(cups[:, 1]):.3f}, y0 {np.median(cups[:, 2]):.3f}, seen in {len(cups)}/{len(rows)}")
        if kind == "S":
            dark = [r["T"] for r in rows if r["edge"] > 0.04]
            print(f"  right edge dark at {len(dark)} keyframes: {dark[:12]}{' ...' if len(dark) > 12 else ''}")
    json.dump(res, open(path, "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
