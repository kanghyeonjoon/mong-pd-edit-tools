"""Clean up the Higgsfield photos of an episode before they go into the edit.

Three kinds of fixes, always made from the untouched picture (kept as hfNN_orig.png on the first run):
  crop    the picture is two pictures glued together, or has a dark strip laid over its bottom: keep only the part
          above the seam, cut to 16:9 around the people and scale back to 2752x1536 (18편 hf12 had the same fault)
  soften  made-up writing the model drew (fake Korean on paper, a news ticker, an English brochure title) is blurred
          inside a box; on paper only the bright, cool page is blurred so hands and pens stay sharp
  erase   letters burned into the picture like a subtitle (20편 hf08) are painted out from the wood around them
  poly    a whole leaflet is blurred inside its outline, minus hands, mugs or phones in front of it; the blur only
          averages pixels inside the outline, so no skin or background bleeds into the paper

Usage: thumb-venv python scripts/fix_photos.py <episode folder>
"""
import os
import shutil
import sys

import cv2
import numpy as np

OUT_W, OUT_H = 2752, 1536
FEATHER = 10

# boxes are (x0, y0, x1, y1) in pixels of the 2752x1536 picture
FIXES = {   # one example of each kind; the real boxes are measured per episode after looking at the pictures
    "기획안20_편집": {
        "hf03.png": {"soften": [((780, 820, 1600, 1200), 5, 28),     # writing on a page held in both hands (fingers kept)
                                ((95, 845, 480, 1010), 6, None)]},  # a ticker on a screen: no paper, the whole box
        "hf08.png": {"erase": [(840, 1385, 1900, 1500)]},            # an English line burned in like a subtitle
        "hf10.png": {"crop": (1262, 0.50)},    # a second picture glued on below y 1267: keep the top, centred at x 0.50
        # a leaflet blurred inside its outline, minus the thumb in front of it
        "hf02.png": {"poly": [([(840, 910), (960, 980), (1340, 962), (1522, 1260), (1205, 1272), (1085, 1218)],
                               [[(1000, 1210), (1090, 1205), (1200, 1250), (1200, 1380), (1000, 1380)]],
                               6)]},
    },
}


def feather_mask(h, w):
    m = np.zeros((h, w), np.float32)
    m[FEATHER:h - FEATHER, FEATHER:w - FEATHER] = 1
    return cv2.GaussianBlur(m, (0, 0), FEATHER / 2)


def soften(im, box, radius, warm_max):
    x0, y0, x1, y1 = box
    part = im[y0:y1, x0:x1].astype(np.float32)
    if warm_max is None:          # not paper (a screen): blur the whole box
        mask = np.ones(part.shape[:2], np.float32)
    else:
        b, g, r = part[..., 0], part[..., 1], part[..., 2]
        gray = cv2.cvtColor(part.astype(np.uint8), cv2.COLOR_BGR2GRAY)
        paper = ((gray > 150) & ((r - b) < warm_max)).astype(np.uint8) * 255
        # fill the thin dark strokes of the writing, not the pen or fingers (wide)
        k7 = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        paper = cv2.morphologyEx(paper, cv2.MORPH_CLOSE, k7)
        paper = cv2.erode(paper, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))
        mask = cv2.GaussianBlur(paper.astype(np.float32) / 255, (0, 0), 4)
    mask *= feather_mask(*part.shape[:2])
    blurred = cv2.GaussianBlur(part, (0, 0), radius)
    out = part * (1 - mask[..., None]) + blurred * mask[..., None]
    im[y0:y1, x0:x1] = np.clip(out, 0, 255).astype(np.uint8)


def poly_blur(im, outline, holes, radius):
    h, w = im.shape[:2]
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [np.array(outline, np.int32)], 255)
    for hole in holes:
        cv2.fillPoly(m, [np.array(hole, np.int32)], 0)
    m = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))   # stay just inside the paper edge
    x, y, bw, bh = cv2.boundingRect(m)
    pad = int(radius * 4)
    x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(w, x + bw + pad), min(h, y + bh + pad)
    part = im[y0:y1, x0:x1].astype(np.float32)
    mk = m[y0:y1, x0:x1].astype(np.float32) / 255
    num = cv2.GaussianBlur(part * mk[..., None], (0, 0), radius)
    den = cv2.GaussianBlur(mk, (0, 0), radius)[..., None]
    blurred = num / np.maximum(den, 1e-3)
    soft = cv2.GaussianBlur(mk, (0, 0), 3)[..., None] * (mk[..., None] > 0)
    out = part * (1 - soft) + blurred * soft
    im[y0:y1, x0:x1] = np.clip(out, 0, 255).astype(np.uint8)


def erase(im, box):
    x0, y0, x1, y1 = box
    part = im[y0:y1, x0:x1]
    gray = cv2.cvtColor(part, cv2.COLOR_BGR2GRAY).astype(np.float32)
    local = cv2.medianBlur(gray.astype(np.uint8), 31).astype(np.float32)
    letters = (np.abs(gray - local) > 18).astype(np.uint8) * 255
    letters = cv2.dilate(letters, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    filled = cv2.inpaint(part, letters, 9, cv2.INPAINT_TELEA)
    # smooth what was painted so no letter shapes remain in the grain
    soft = cv2.GaussianBlur(filled, (0, 0), 3)
    m = cv2.GaussianBlur(letters.astype(np.float32) / 255, (0, 0), 5)[..., None]
    im[y0:y1, x0:x1] = np.clip(filled * (1 - m) + soft * m, 0, 255).astype(np.uint8)


def crop(im, y_cut, x_center):
    w = int(round(y_cut * OUT_W / OUT_H))
    x0 = int(round(x_center * im.shape[1] - w / 2))
    x0 = max(0, min(im.shape[1] - w, x0))
    return cv2.resize(im[:y_cut, x0:x0 + w], (OUT_W, OUT_H), interpolation=cv2.INTER_LANCZOS4)


def main():
    ep = sys.argv[1] if len(sys.argv) > 1 else os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ep = os.path.basename(os.path.normpath(ep))
    broll = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ep, "work", "broll")
    for name, fx in FIXES[ep].items():
        path = os.path.join(broll, name)
        orig = path.replace(".png", "_orig.png")
        if not os.path.exists(orig):
            shutil.copy2(path, orig)
        im = cv2.imread(orig)
        for outline, holes, radius in fx.get("poly", []):
            poly_blur(im, outline, holes, radius)
        for box, radius, warm in fx.get("soften", []):
            soften(im, box, radius, warm)
        for box in fx.get("erase", []):
            erase(im, box)
        if "crop" in fx:
            im = crop(im, *fx["crop"])
        assert im.shape[:2] == (OUT_H, OUT_W)
        cv2.imwrite(path, im)
        print(ep, name, ", ".join(fx))


if __name__ == "__main__":
    main()
