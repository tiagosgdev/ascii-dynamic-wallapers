# Builds the lighthouse wallpaper's backdrop from the reference picture.
# The picture is an image drawn dimly with characters laid over it, so it is
# split back into those two layers: the ground (the image between the
# characters, kept sharp) and the ink (how much light each cell's character
# adds). The beam and the boat are lifted out of both, to be drawn live.
#   python3 tools/lighthouse-plate.py <reference.png> <output folder>
import sys, json, os
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
src, out = sys.argv[1], sys.argv[2]
W, H = 2000, 1125
im = Image.open(src).convert("RGB")
assert im.size == (W, H)
lum = np.asarray(im).astype(np.float32) @ np.array([.3, .55, .15], np.float32) / 255
arr = lambda a: Image.fromarray(a.astype(np.float32))

def gauss(a, sx, sy):
    def k(s):
        r = int(s * 3 + 1); x = np.arange(-r, r + 1); w = np.exp(-x * x / (2 * s * s)); return (w / w.sum()).astype(np.float32)
    kx, ky = k(sx), k(sy)
    p = np.pad(a, ((0, 0), (len(kx) // 2,) * 2), mode="edge")
    a = sum(w * p[:, i:i + a.shape[1]] for i, w in enumerate(kx))
    p = np.pad(a, ((len(ky) // 2,) * 2, (0, 0)), mode="edge")
    return sum(w * p[i:i + a.shape[0], :] for i, w in enumerate(ky))

# The ground: a character's strokes are thinner than anything in the image, so
# opening the picture (darkest of each neighbourhood, then brightest of those)
# takes the characters off and leaves the image's own edges where they were.
g8 = Image.fromarray((lum * 255 + .5).astype(np.uint8))
opened = lambda n: np.asarray(g8.filter(ImageFilter.MinFilter(n)).filter(ImageFilter.MaxFilter(n))).astype(np.float32) / 255
def region(points, feather):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    return gauss(np.asarray(m).astype(np.float32) / 255, feather, feather)
# The sky has no edges to keep, so it is opened wider there, which clears the heavier characters too.
fine = np.maximum(region([(0, 425), (240, 475), (296, 440), (306, 215), (432, 215), (444, 455), (520, 515), (700, 595), (960, 695), (1010, 800), (0, 800)], 5), (np.mgrid[0:H, 0:W][0] > 762) * 1.)
ground = gauss(opened(3), .7, .7) * fine + gauss(opened(5), 1.6, 1.6) * (1 - fine)
mean = gauss(lum, 2.4, 3.6)                              # what each cell averages to
ink = np.clip(mean - gauss(ground, 2.4, 3.6), 0, 1)      # the part of that its character supplies

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
def poly(points, feather):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    return gauss(np.asarray(m).astype(np.float32) / 255, feather, feather)

def fill(a, hole, steps=(8, 4, 2), iters=1500):
    """Smoothly fill a where hole is set, from what surrounds it."""
    res = None
    for s in steps:
        small = np.asarray(arr(a).resize((W // s, H // s), Image.BILINEAR))
        hs = np.asarray(arr(hole).resize((W // s, H // s), Image.BILINEAR)) > .02
        cur = small.copy()
        cur[hs] = np.asarray(arr(res).resize((W // s, H // s), Image.BILINEAR))[hs] if res is not None else small[~hs].mean()
        for _ in range(iters):
            p = np.pad(cur, 1, mode="edge")
            cur[hs] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[hs]
        res = cur
    return np.asarray(arr(res).resize((W, H), Image.BICUBIC))

# 1. The beam and the glow round the lamp come out of the sky, leaving the tower.
LAMP = (368, 246)
glow = poly([(150, 60), (560, 40), (1100, 130), (2000, 250), (2000, 640), (1500, 560), (900, 470), (520, 400), (400, 420), (230, 380), (140, 220)], 14)
tower = poly([(350, 228), (387, 228), (388, 266), (398, 270), (398, 286), (394, 291), (409, 465), (420, 470), (420, 522), (298, 522), (318, 465), (327, 291), (323, 286), (323, 270), (347, 266)], 1.6)
hole = np.clip(glow * (1 - tower), 0, 1)
before = {"ground": ground.copy(), "ink": ink.copy()}
ground = ground * (1 - hole) + fill(ground, glow > .5) * hole      # filled as if the tower weren't there, so no glow clings to it
ink = ink * (1 - hole) + fill(ink, glow > .5) * hole

# 2. The boat comes out: each row of sea, mist and sky is carried straight across.
bx0, bx1, by0, by1 = 1448, 1706, 596, 812
boat = poly([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], 6)
def across(a):
    left = a[by0:by1, bx0 - 26:bx0 - 6].mean(1, keepdims=True)
    right = a[by0:by1, bx1 + 6:bx1 + 26].mean(1, keepdims=True)
    t = np.linspace(0, 1, bx1 - bx0, dtype=np.float32)[None, :]
    filled = a.copy(); filled[by0:by1, bx0:bx1] = left * (1 - t) + right * t
    return a * (1 - boat) + gauss(filled, 3, 1.2) * boat
ground, ink = across(ground), across(ink)

# 3. Masks: where the sea is, and where the tower stands in front of the lamp's glow.
shore = [(0, 792), (250, 794), (430, 790), (560, 783), (680, 775), (830, 769), (1000, 766), (2000, 766)]
line = np.interp(np.arange(W), [p[0] for p in shore], [p[1] for p in shore]).astype(np.float32)
sea = np.clip((yy - line[None, :]) / 6, 0, 1)
land = np.clip(np.maximum(tower, np.clip((.05 - gauss(ground, 4, 4)) / .02, 0, 1) * (xx < 1000) * (yy > 430) * (1 - sea)), 0, 1)

def save(a, name, size=None, q=None):
    img = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(f"{out}/{name}", **({"quality": q} if q else {}))
save(ground ** .5, "ground.jpg", None, 88)        # square-rooted so the darks keep their steps
save(ink ** .5, "ink.jpg", (1000, 562), 88)
save(np.dstack([sea, land, np.zeros_like(sea)]), "mask.png", (1000, 562))
print({f: os.path.getsize(f"{out}/{f}") for f in ("ground.jpg", "ink.jpg", "mask.png")})

# For checking by eye, and for fitting the live beam to the one that was lifted out.
boost = lambda a: np.clip(a * 4, 0, 1) ** .6
save(boost(ground), "check_ground.png"); save(boost(ink), "check_ink.png")
save(boost(before["ground"][150:650, 150:750]), "check_tower_before.png"); save(boost(ground[150:650, 150:750]), "check_tower.png")
beam = (before["ground"] + before["ink"]) - (ground + ink)
save(np.clip(beam * 2.5, 0, 1) ** .6, "check_beam.png")
prof = []
for x in range(450, 1651, 150):
    col = gauss(beam, 6, 2)[:, x]
    peak = int(col.argmax()); half = np.where(col > col.max() / 2)[0]
    prof.append({"x": x, "y": peak, "peak": round(float(col.max()), 3), "width": int(half.max() - half.min())})
    print(prof[-1])
r = gauss(beam, 3, 3)
print("glow at lamp:", [(d, round(float(np.mean([r[LAMP[1] - d, LAMP[0]], r[LAMP[1], LAMP[0] - d]])), 3)) for d in (0, 20, 40, 70, 110, 160)])
json.dump({"lamp": LAMP, "horizon": 766, "beam": prof}, open(f"{out}/meta.json", "w"))
