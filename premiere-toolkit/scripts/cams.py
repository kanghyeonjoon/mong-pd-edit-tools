"""Camera sources, sync offsets and Premiere-style Motion (scale %, position) for one episode.

편마다 새로 쓰는 파일입니다. 아래 값은 한 편(출연자 한 명, 카메라 두 대)의 설정을 형식 예시로 남긴 것입니다.
FILES: key -> (file name, offset, duration); master time T = the main camera's seconds, T = source seconds + offset
(the offsets come from sync.py). CAMS: the files of each camera mode; MIC: the main mic; LOOK and HEAD: where the
head lands in each framing (HEAD from frame_survey.py); GRADE: a preview-only colour lift per file.
"""
import os

EP = "기획안20"
FOOTAGE = "client/기획안 19"


def _volume_with(rel):
    import glob
    for v in sorted(glob.glob("/Volumes/*")):
        if os.path.isdir(os.path.join(v, rel)):
            return v
    return "/Volumes/Untitled"


DRIVE = _volume_with(FOOTAGE)
SRC = DRIVE + "/" + FOOTAGE

FILES = {
    "A451": ("A_0004C451A261216_15234236_CANON.MP4", 0.0, 1088.84),
    "S0760": ("1S7A0760_복구완료.mp4", 9.119, 1090.09),
}
# camera of each mode (a mode takes the first file that has footage at T): F = the Canon front (F2 pushed in, FW wider),
# WIDE = the 1S7A side profile (render_preview.SOLO_ORDER: F, WIDE, F, F2); PIP_F / PIP_W = a panel's window
CAMS = {"F": ["A451"], "F2": ["A451"], "FW": ["A451"], "WIDE": ["S0760"]}
MIC = ["A451"]   # main mic: dialogue audio and the speech detector

# where the head lands in the output (head x = centre of the hair top, hair top = its top edge, as fractions)
# Canon front (head x 0.63 / top 0.40 as shot): at 140 % the frame edge keeps her head right of 0.48, so the framings
# are F 140 centred, F2 170 pushed in, FW 115 (cannot centre her: right of centre with the table).
# 1S7A side: as shot (100 %, a scale under 100 would show black); in a panel window the paper goes on the left and the
# window shows her on the right, looking at the paper (render_preview.panel_side, memory show-side-shot-framing).
LOOK = {   # mode: (scale %, head x in the output, hair top in the output)
    "F": (140, 0.50, 0.19), "F2": (170, 0.50, 0.12), "FW": (115, 0.58, 0.33), "PIP_F": (185, 0.215, 0.17),
    "WIDE": (100, 0.50, 0.50), "PIP_W": (100, 0.78, 0.04),
}
HEAD = [   # (file, from T, to T, (head x, hair top)) in the source frame (frame_survey.py medians)
    ("A451", -1e9, 1e9, (0.641, 0.402)),    # analysis/frame_survey.log (2269 keyframes, 10-90 % x 0.633-0.649)
    ("S0760", -1e9, 1e9, (0.640, 0.056)),   # (2178 keyframes, 10-90 % x 0.619-0.656)
]

EDGE_R = {}


def _place(mode, head, key=None):
    sc, ox, oy = LOOK[mode]
    k = sc / 100
    hx, hy = head
    px = ox - (hx - 0.5) * k
    py = oy - (hy - 0.5) * k
    if not mode.startswith("PIP"):   # keep the frame covered: the scaled clip spans p +- k/2
        if key in EDGE_R:             # output x 1 shows source x (1 - px) / k + 0.5
            px = max(px, 1 - (EDGE_R[key] - 0.5) * k)
        px = min(max(px, 1 - k / 2), k / 2)
    elif mode == "PIP_W":             # the window is the right part of the frame: keep its right edge covered
        px = max(px, 1 - k / 2)
    else:                             # PIP_F: the window is the left part
        px = min(px, k / 2)
    py = min(max(py, 1 - k / 2), k / 2)   # the paper never covers the top or bottom
    return (sc, round(px, 4), round(py, 4))


def _head(key, T):
    for k, a, b, h in HEAD:
        if k == key and a <= T < b:
            return h
    raise KeyError((key, T))


MOTION = {m: _place(m, _head("S0760" if m in ("WIDE", "PIP_W") else "A451", 600.0)) for m in LOOK}  # fallback
MOTION_PRE = {}


def motion_at(mode, T):
    """Premiere Motion (scale %, x, y) of a camera mode at master time T, placed from the head in the file there."""
    try:
        key, _ = source_for(mode, T)
    except ValueError:
        return MOTION[mode]
    return _place(mode, _head(key, T), key)


# preview-only grade per file: (a, b) lifts the master curve at a to b; a dict {"r": (a, b), "g": ..., "b": ...}
# moves each channel (Premiere does it with Lumetri, build_premiere.LUMETRI)
GRADE = {
    # 1S7A side: bluer and darker than the Canon (white top 163/170/186 against the front's 177/171/171, frames T 300,
    # 600, 900, work/frames/grade); this lift makes the top 182/179/183 and the wall warm beige like the front's
    "S0760": {"r": (128, 149), "g": (128, 140), "b": (128, 128)},
}


def mic_sources():
    """[(key, offset, duration)] of the main mic files."""
    return [(k, FILES[k][1], FILES[k][2]) for k in MIC]


def mic_for(T):
    """(key, offset) of the main-mic file that has audio at master time T."""
    for k, off, dur in mic_sources():
        if 0 <= T - off <= dur:
            return k, off
    raise ValueError(f"no main-mic audio at T={T:.2f}")


def source_for(mode, T):
    """Return (file_key, source_seconds) for a camera mode at master time T."""
    base = mode[4:] if mode.startswith("PIP_") else mode
    base = "WIDE" if base == "W" else base
    for key in CAMS[base]:
        name, off, dur = FILES[key]
        s = T - off
        if 0 <= s <= dur:
            return key, s
    raise ValueError(f"{mode} has no footage at T={T:.2f}")


def motion_filter(mode, w=1920, h=1080, override=None):
    """ffmpeg filter chain (scale, pad, crop) that places the clip like Premiere Motion."""
    sc, px, py = override if override else MOTION[mode]
    sw = round(w * sc / 100 / 2) * 2
    sh = round(h * sc / 100 / 2) * 2
    ox = round(px * w - sw / 2)
    oy = round(py * h - sh / 2)
    lp, tp = max(0, ox), max(0, oy)
    cx, cy = lp - ox, tp - oy
    pw = max(lp + sw, cx + w)
    ph = max(tp + sh, cy + h)
    pw += pw % 2
    ph += ph % 2
    return f"scale={sw}:{sh},pad={pw}:{ph}:{lp}:{tp}:black,crop={w}:{h}:{cx}:{cy},setsar=1"


def grade_filter(key):
    """ffmpeg filter (with a leading comma) that grades a camera file, or '' if it stays as shot."""
    if key not in GRADE:
        return ""
    g = GRADE[key]
    if isinstance(g, dict):
        parts = [f"{c}='0/0 {a / 255:.3f}/{b / 255:.3f} 1/1'" for c, (a, b) in g.items()]
        return ",curves=" + ":".join(parts)
    a, b = g
    return f",curves=master='0/0 {a / 255:.3f}/{b / 255:.3f} 1/1'"


END_TAIL = (0.05, 0.12)
