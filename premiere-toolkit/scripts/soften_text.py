"""Blur the made-up handwriting the photo model drew on paper (fake Korean that reads as nonsense when paused).

Only the bright paper inside each box is blurred, so hands, pens and the background stay sharp; the edge of the
blurred part is feathered. The first run keeps the untouched picture as hfNN_orig.png and later runs start from it.
17편 did the same for hf06's market signs.

Usage: soften_text.py            (all boxes below)
"""
import os
import shutil

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BROLL = os.path.join(W, "work", "broll")
FEATHER = 10   # px; each box reaches about 2 x FEATHER past the writing

# file: [(box x0, y0, x1, y1 in pixels of the 2752x1536 picture), blur radius, warmest paper (red minus blue)]
# The warmth limit keeps fingers out of the blur where they lie on the page (hf13); hf08's box holds no skin and its
# paper is cream under lamp light, so it has no limit.
BOXES = {
    "hf07.png": [((2256, 215, 2430, 556), 5, 255)],    # a list on the fridge (inside the paper, magnets left sharp)
    "hf08.png": [((1500, 964, 1700, 1080), 4, 255)],   # the list she is writing, below the spiral rings
    "hf13.png": [((1165, 1170, 1470, 1295), 4, 28)],   # the left page the couple reads (spiral, fingers left alone)
}


def soften(path, boxes):
    orig = path.replace(".png", "_orig.png")
    if not os.path.exists(orig):
        shutil.copy2(path, orig)
    im = Image.open(orig).convert("RGB")
    for (x0, y0, x1, y1), radius, warm_max in boxes:
        part = im.crop((x0, y0, x1, y1))
        r, g, b = part.split()
        bright = part.convert("L").point(lambda v: 255 if v > 150 else 0)
        cool = ImageChops.subtract(r, b).point(lambda v: 255 if v < warm_max else 0)
        paper = ImageChops.multiply(bright, cool)
        # fill the dark strokes of the writing (thin) but not the pen or fingers (wide)
        paper = paper.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
        paper = paper.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(4))
        # fade out toward the box edges so no rectangle shows where the paper grain turns smooth
        edge = Image.new("L", part.size, 0)
        ImageDraw.Draw(edge).rectangle((FEATHER, FEATHER, part.width - FEATHER, part.height - FEATHER), fill=255)
        paper = ImageChops.multiply(paper, edge.filter(ImageFilter.GaussianBlur(FEATHER / 2)))
        blurred = part.filter(ImageFilter.GaussianBlur(radius))
        im.paste(Image.composite(blurred, part, paper), (x0, y0))
    im.save(path)


def main():
    for name, boxes in BOXES.items():
        soften(os.path.join(BROLL, name), boxes)
        print("softened", name)


if __name__ == "__main__":
    main()
