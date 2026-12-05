#!/usr/bin/env python3
"""Draw the Cutest Puppy: a procedural PIL illustration.

A tiny cream puppy with an oversized head, one caramel eye patch, long
floppy chocolate ears (one flipped to show its pink lining) hugs a giant
strawberry under a soft halo. Everything is drawn from code at 3x size
and downscaled, so edges and fur stay smooth. No network, no assets.

Usage: python3 main.py [output_path]   (default: /output/entry.png)
"""

import io
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SIZE = 1024
SS = 3                      # supersampling factor
C = SIZE * SS               # working canvas edge
MAX_BYTES = 1024 * 1024     # 1 MiB


def s(v):
    """Scale a final-image coordinate to the working canvas."""
    return int(round(v * SS))


def box(cx, cy, rx, ry):
    return [s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)]


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def spline(points, closed=True, samples=16):
    """Catmull-Rom spline through points, returned in canvas coords."""
    pts = list(points)
    if closed:
        ext = [pts[-1]] + pts + [pts[0], pts[1]]
        spans = range(len(pts))
    else:
        ext = [pts[0]] + pts + [pts[-1]]
        spans = range(len(pts) - 1)
    out = []
    for i in spans:
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((s(x), s(y)))
    if not closed:
        out.append((s(pts[-1][0]), s(pts[-1][1])))
    return out


def shape_mask(points):
    mask = Image.new("L", (C, C), 0)
    ImageDraw.Draw(mask).polygon(spline(points), fill=255)
    return mask


def ellipse_mask(cx, cy, rx, ry):
    mask = Image.new("L", (C, C), 0)
    ImageDraw.Draw(mask).ellipse(box(cx, cy, rx, ry), fill=255)
    return mask


def fur_strokes(mask, palette, count, seed, angle=90.0, spread=42.0,
                length=(11, 27)):
    """Short curved strokes clipped later by the shape mask."""
    rng = random.Random(seed)
    bbox = mask.getbbox()
    px = mask.load()
    layer = Image.new("RGBA", (C, C), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x = rng.uniform(bbox[0], bbox[2]) / SS
        y = rng.uniform(bbox[1], bbox[3]) / SS
        if px[s(x), s(y)] < 200:
            continue
        a = math.radians(angle + rng.uniform(-spread, spread))
        ln = rng.uniform(*length)
        bend = rng.uniform(-4.5, 4.5)
        mx = x + math.cos(a) * ln * 0.5 - math.sin(a) * bend
        my = y + math.sin(a) * ln * 0.5 + math.cos(a) * bend
        ex = x + math.cos(a) * ln
        ey = y + math.sin(a) * ln
        colour = rng.choice(palette) + (rng.randint(26, 72),)
        d.line([(s(x), s(y)), (s(mx), s(my)), (s(ex), s(ey))],
               fill=colour, width=rng.choice([s(1), s(1), s(1.4)]),
               joint="curve")
    return layer


def paint(img, mask, base, dark, light, fur=None, fur_count=0, seed=1,
          fur_angle=90.0, fur_spread=42.0, fur_length=(11, 27)):
    """Fill a mask with soft top-light / bottom-shade volume plus fur."""
    bbox = mask.getbbox()
    if bbox is None:
        return
    layer = Image.new("RGBA", (C, C), base + (255,))
    pad = s(70)
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(C, bbox[2] + pad)
    y1 = min(C, bbox[3] + pad)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    shade = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.ellipse([bbox[0] + w * 0.02 - x0, bbox[1] - h * 0.18 - y0,
                bbox[0] + w * 0.78 - x0, bbox[1] + h * 0.52 - y0],
               fill=light + (86,))
    sd.ellipse([bbox[0] - w * 0.05 - x0, bbox[1] + h * 0.58 - y0,
                bbox[0] + w * 1.05 - x0, bbox[1] + h * 1.22 - y0],
               fill=dark + (92,))
    shade = shade.filter(ImageFilter.GaussianBlur(s(30)))
    layer.alpha_composite(shade, (x0, y0))
    if fur:
        layer.alpha_composite(fur_strokes(mask, fur, fur_count, seed,
                                          fur_angle, fur_spread, fur_length))
    layer.putalpha(mask)
    img.alpha_composite(layer)


def outline(img, points, colour=(101, 64, 38), alpha=165, width=4.5):
    d = ImageDraw.Draw(img, "RGBA")
    pts = spline(points)
    d.line(pts + [pts[0]], fill=colour + (alpha,), width=s(width),
           joint="curve")


def soft_ellipse(img, cx, cy, rx, ry, colour, alpha, blur=18):
    pad = s(blur * 2.2)
    w, h = s(rx * 2) + pad * 2, s(ry * 2) + pad * 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(
        [pad, pad, pad + s(rx * 2), pad + s(ry * 2)],
        fill=colour + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(s(blur)))
    img.alpha_composite(layer, (s(cx - rx) - pad, s(cy - ry) - pad))


def leaf_points(bx, by, angle_deg, length, width):
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    pts = []
    for side in (1, -1):
        steps = range(13) if side == 1 else range(12, -1, -1)
        for i in steps:
            t = i / 12
            w = math.sin(math.pi * t) * width * side
            pts.append((bx + ux * length * t + vx * w,
                        by + uy * length * t + vy * w))
    return pts


def draw_leaf(img, bx, by, angle, length, width, colour, vein):
    pts = leaf_points(bx, by, angle, length, width)
    mask = Image.new("L", (C, C), 0)
    ImageDraw.Draw(mask).polygon([(s(x), s(y)) for x, y in pts], fill=255)
    paint(img, mask, colour, lerp(colour, (20, 70, 35), 0.55),
          lerp(colour, (255, 255, 220), 0.35))
    d = ImageDraw.Draw(img, "RGBA")
    a = math.radians(angle)
    d.line([(s(bx), s(by)),
            (s(bx + math.cos(a) * length * 0.92),
             s(by + math.sin(a) * length * 0.92))],
           fill=vein + (150,), width=s(3))


def sparkle(img, cx, cy, r, colour, alpha=210):
    pts = []
    for i in range(8):
        ang = math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.26
        pts.append((s(cx + math.cos(ang) * rad),
                    s(cy - math.sin(ang) * rad)))
    ImageDraw.Draw(img, "RGBA").polygon(pts, fill=colour + (alpha,))


def flower(img, cx, cy, r, petal, centre):
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(5):
        a = -math.pi / 2 + i * 2 * math.pi / 5
        px_, py_ = cx + math.cos(a) * r, cy + math.sin(a) * r
        d.ellipse(box(px_, py_, r * 0.72, r * 0.72), fill=petal + (235,))
    d.ellipse(box(cx, cy, r * 0.55, r * 0.55), fill=centre + (255,))


def background(img):
    top, bottom = (154, 216, 199), (255, 240, 209)
    grad = Image.new("RGB", (1, 512))
    for y in range(512):
        grad.putpixel((0, y), lerp(top, bottom, y / 511))
    img.alpha_composite(grad.resize((C, C)).convert("RGBA"))
    # Halo behind the puppy, with a dotted ring.
    soft_ellipse(img, 512, 468, 398, 398, (255, 248, 226), 175, blur=42)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse(box(512, 468, 414, 414), outline=(255, 255, 255, 110),
              width=s(3))
    for i in range(36):
        a = i * 2 * math.pi / 36
        x, y = 512 + math.cos(a) * 438, 468 + math.sin(a) * 438
        if y < 905:
            d.ellipse(box(x, y, 5, 5), fill=(255, 255, 255, 130))
    # Distant hills and the grass the puppy sits on.
    soft_ellipse(img, 130, 1010, 430, 210, (126, 199, 168), 150, blur=30)
    soft_ellipse(img, 900, 1020, 450, 220, (110, 190, 158), 150, blur=30)
    paint(img, ellipse_mask(512, 985, 580, 205), (104, 186, 150),
          (62, 140, 108), (168, 224, 186))
    soft_ellipse(img, 512, 930, 335, 56, (52, 116, 92), 105, blur=24)
    # Scattered tiny flowers, kept clear of the puppy.
    rng = random.Random(20261207)
    petals = [(255, 255, 255), (255, 205, 220), (255, 232, 160),
              (214, 196, 255)]
    placed = 0
    while placed < 46:
        x, y = rng.uniform(28, 996), rng.uniform(790, 1005)
        if abs(x - 512) < 345 and y < 945:
            continue
        flower(img, x, y, rng.uniform(6, 11), rng.choice(petals),
               (255, 190, 80))
        placed += 1
    # Drifting petals and sparkles in the air.
    for _ in range(16):
        x, y = rng.uniform(40, 984), rng.uniform(50, 620)
        if abs(x - 512) < 330 and 130 < y < 730:
            continue
        pts = leaf_points(x, y, rng.uniform(0, 360), rng.uniform(16, 26),
                          rng.uniform(6, 9))
        ImageDraw.Draw(img, "RGBA").polygon(
            [(s(px_), s(py_)) for px_, py_ in pts],
            fill=rng.choice(petals) + (165,))
    for x, y, r in [(128, 150, 17), (884, 128, 21), (938, 330, 14),
                    (92, 392, 13), (806, 560, 12), (196, 600, 11)]:
        sparkle(img, x, y, r, (255, 244, 190))


def tail(img):
    d = ImageDraw.Draw(img, "RGBA")
    curve = spline([(648, 828), (756, 812), (820, 728), (806, 636),
                    (762, 590)], closed=False)
    d.line(curve, fill=(196, 128, 74, 255), width=s(52), joint="curve")
    d.line(curve, fill=(222, 158, 96, 255), width=s(36), joint="curve")
    # Fluffy cream tip: overlapping scallops.
    for cx, cy, r in [(762, 590, 40), (732, 612, 32), (788, 614, 31),
                      (760, 556, 30)]:
        paint(img, ellipse_mask(cx, cy, r, r), (255, 241, 214),
              (232, 198, 152), (255, 252, 240),
              fur=[(255, 255, 246), (238, 210, 168), (222, 186, 138)],
              fur_count=260, seed=int(cx), fur_length=(8, 18))
    # Wag motion arcs.
    for r in (58, 86):
        d.arc(box(782, 640, r, r), start=-58, end=38,
              fill=(120, 84, 52, 130), width=s(5))


def ears(img):
    cream_fur = [(255, 255, 246), (246, 224, 186), (232, 198, 152)]
    choc_fur = [(150, 96, 58), (112, 68, 40), (84, 50, 30), (176, 122, 78)]
    left = [(362, 208), (272, 228), (216, 358), (224, 558), (268, 700),
            (344, 736), (396, 662), (402, 430), (396, 278)]
    right = [(662, 208), (752, 228), (808, 358), (800, 540), (762, 664),
             (690, 700), (634, 630), (628, 430), (630, 278)]
    for pts, seed in ((left, 11), (right, 12)):
        paint(img, shape_mask(pts), (128, 80, 48), (78, 46, 27),
              (178, 124, 80), fur=choc_fur, fur_count=3200, seed=seed,
              fur_length=(14, 32))
    # Inner ears: soft tan on the left, flipped pink lining on the right.
    inner_left = [(330, 300), (282, 380), (286, 560), (322, 648),
                  (362, 600), (368, 420), (362, 330)]
    paint(img, shape_mask(inner_left), (214, 158, 116), (172, 112, 78),
          (240, 196, 154), fur=[(240, 200, 160), (196, 140, 98)],
          fur_count=900, seed=13, fur_length=(9, 20))
    flipped = [(762, 664), (690, 700), (648, 622), (694, 556), (772, 572),
               (792, 616)]
    paint(img, shape_mask(flipped), (238, 168, 164), (206, 118, 122),
          (255, 208, 198), fur=[(255, 216, 208), (222, 146, 148)],
          fur_count=700, seed=14, fur_length=(7, 15))
    outline(img, left)
    outline(img, right)
    outline(img, flipped, colour=(150, 84, 84), alpha=130, width=3.5)
    return cream_fur


def body_and_feet(img, cream_fur):
    body = [(388, 636), (636, 636), (702, 788), (676, 906), (348, 906),
            (322, 788)]
    paint(img, shape_mask(body), (250, 226, 188), (222, 184, 136),
          (255, 246, 226), fur=cream_fur, fur_count=2600, seed=21)
    outline(img, body)
    # Splayed feet with pink pads peeking out either side.
    for cx, seed in ((322, 22), (702, 23)):
        paint(img, ellipse_mask(cx, 908, 98, 50), (255, 241, 214),
              (232, 198, 152), (255, 252, 240), fur=cream_fur,
              fur_count=650, seed=seed, fur_length=(8, 18))
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse(box(cx, 908, 98, 50), outline=(101, 64, 38, 150),
                  width=s(4))
        d.ellipse(box(cx, 920, 34, 20), fill=(244, 160, 166, 235))
        for dx in (-46, 0, 46):
            d.ellipse(box(cx + dx, 884, 15, 12),
                      fill=(244, 160, 166, 225))


def head(img, cream_fur):
    pts = [(512, 162), (652, 184), (746, 286), (772, 430), (726, 592),
           (626, 686), (512, 712), (398, 686), (298, 592), (252, 430),
           (278, 286), (372, 184)]
    head_mask = shape_mask(pts)
    paint(img, head_mask, (255, 241, 214), (236, 202, 156),
          (255, 253, 244), fur=cream_fur, fur_count=7500, seed=31)
    # Caramel patch over the viewer's left eye, clipped to the head.
    patch = [(298, 302), (392, 238), (488, 274), (502, 402), (452, 522),
             (350, 542), (284, 448)]
    patch_mask = ImageChops.multiply(shape_mask(patch), head_mask)
    paint(img, patch_mask, (217, 154, 91), (178, 112, 60),
          (244, 194, 132),
          fur=[(244, 196, 138), (196, 130, 72), (232, 170, 104)],
          fur_count=2800, seed=32)
    # A matching caramel cap tuft between the ears.
    tuft = [(452, 196), (512, 146), (574, 196), (546, 232), (512, 206),
            (480, 232)]
    paint(img, shape_mask(tuft), (217, 154, 91), (178, 112, 60),
          (244, 194, 132),
          fur=[(244, 196, 138), (196, 130, 72)], fur_count=500, seed=33,
          fur_angle=-90, fur_length=(8, 18))
    outline(img, pts)
    # Muzzle, blush and freckles.
    paint(img, ellipse_mask(512, 592, 178, 126), (255, 251, 240),
          (240, 214, 178), (255, 255, 252),
          fur=[(255, 255, 252), (246, 228, 196)], fur_count=1100, seed=34,
          fur_length=(7, 15))
    soft_ellipse(img, 330, 568, 64, 37, (255, 150, 158), 118, blur=20)
    soft_ellipse(img, 694, 568, 64, 37, (255, 150, 158), 118, blur=20)
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(35)
    for side in (-1, 1):
        for _ in range(7):
            x = 512 + side * rng.uniform(88, 138)
            y = rng.uniform(566, 606)
            d.ellipse(box(x, y, 3.4, 2.6), fill=(160, 104, 66, 150))


def eye(img, cx, cy, side):
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse(box(cx, cy, 66, 84), fill=(58, 36, 23, 255))
    for i in range(11):                     # iris, warm rim to dark core
        t = i / 10
        rx, ry = 57 - 27 * t, 75 - 29 * t
        d.ellipse(box(cx, cy + 3, rx, ry),
                  fill=lerp((164, 104, 52), (62, 36, 20), t) + (255,))
    d.ellipse(box(cx, cy + 5, 27, 41), fill=(26, 16, 11, 255))
    # Glossy highlights: one big, one small, one sparkle.
    d.ellipse(box(cx - 21, cy - 33, 18, 18), fill=(255, 255, 255, 255))
    d.ellipse(box(cx + 23, cy + 30, 9, 9), fill=(255, 240, 220, 225))
    sparkle(img, cx + 26, cy - 44, 11, (255, 255, 255), alpha=235)
    # Upper lid line and three lash flicks at the outer corner.
    d.arc(box(cx, cy - 4, 68, 86), start=196, end=344,
          fill=(66, 40, 24, 255), width=s(10))
    for k in range(3):
        x0 = cx + side * (52 + k * 7)
        y0 = cy - 58 + k * 15
        d.line([(s(x0), s(y0)),
                (s(x0 + side * (20 - k * 3)), s(y0 - 13 + k * 5))],
               fill=(66, 40, 24, 255), width=s(6))
    d.arc(box(cx, cy + 6, 62, 80), start=24, end=156,
          fill=(190, 138, 92, 150), width=s(4))
    # Raised, hopeful brow.
    brow = spline([(cx - 52, cy - 112), (cx - 16, cy - 130),
                   (cx + 30, cy - 126), (cx + 56, cy - 106)],
                  closed=False)
    d.line(brow, fill=(146, 94, 54, 215), width=s(8), joint="curve")


def face(img):
    eye(img, 398, 426, -1)
    eye(img, 626, 426, 1)
    d = ImageDraw.Draw(img, "RGBA")
    # Nose: rounded, glossy, with two nostrils.
    nose = [(454, 536), (512, 517), (570, 536), (561, 586), (512, 611),
            (463, 586)]
    paint(img, shape_mask(nose), (92, 54, 50), (56, 32, 32),
          (150, 96, 90))
    outline(img, nose, colour=(52, 30, 30), alpha=170, width=3.5)
    soft_ellipse(img, 484, 544, 24, 11, (255, 255, 255), 205, blur=6)
    for dx in (-24, 24):
        d.ellipse(box(512 + dx, 578, 10, 7), fill=(40, 22, 22, 220))
    # Open happy mouth with tongue and one tiny tooth.
    d.line([(s(512), s(608)), (s(512), s(624))],
           fill=(120, 72, 52, 220), width=s(5))
    mouth = [(452, 616), (512, 642), (572, 616), (558, 682), (512, 704),
             (466, 682)]
    mouth_mask = shape_mask(mouth)
    paint(img, mouth_mask, (122, 58, 58), (84, 36, 40), (160, 86, 82))
    tongue_mask = ImageChops.multiply(ellipse_mask(512, 684, 40, 32),
                                      mouth_mask)
    paint(img, tongue_mask, (250, 150, 160), (226, 106, 124),
          (255, 196, 200))
    d.line([(s(512), s(664)), (s(512), s(696))],
           fill=(214, 96, 114, 200), width=s(4))
    tooth = [(486, 634), (510, 642), (508, 664), (488, 658)]
    d.polygon(spline(tooth), fill=(255, 255, 250, 255))
    outline(img, mouth, colour=(110, 58, 48), alpha=175, width=4)


def strawberry(img, cream_fur):
    # Arms reaching in from the body, behind the fruit.
    d = ImageDraw.Draw(img, "RGBA")
    for side in (-1, 1):
        arm = spline([(512 + side * 168, 742), (512 + side * 150, 792),
                       (512 + side * 128, 824)], closed=False)
        d.line(arm, fill=(246, 222, 182, 255), width=s(56), joint="curve")
    berry = [(396, 722), (512, 692), (628, 722), (646, 822), (586, 926),
             (512, 966), (438, 926), (378, 822)]
    paint(img, shape_mask(berry), (232, 74, 90), (178, 40, 62),
          (255, 138, 140))
    outline(img, berry, colour=(150, 38, 56), alpha=165, width=4.5)
    soft_ellipse(img, 452, 786, 34, 74, (255, 255, 255), 92, blur=20)
    # Seeds in staggered rows, following the berry's taper.
    for row, y in enumerate(range(752, 928, 34)):
        t = (y - 700) / 266
        half = 122 * (math.sin(math.pi * min(t * 0.85 + 0.15, 1.0)) ** 0.7)
        x = 512 - half + 26 + (21 if row % 2 else 0)
        while x < 512 + half - 18:
            d.ellipse(box(x, y + 3, 6, 9), fill=(190, 52, 66, 160))
            d.ellipse(box(x, y, 6, 9), fill=(255, 227, 179, 240))
            x += 43
    # Leafy crown and stem.
    for angle, length in ((-168, 92), (-128, 104), (-92, 96), (-54, 104),
                          (-14, 92)):
        draw_leaf(img, 512, 712, angle, length, 30, (79, 174, 106),
                  (46, 122, 70))
    stem = spline([(512, 706), (518, 668), (544, 642)], closed=False)
    d.line(stem, fill=(62, 146, 84, 255), width=s(13), joint="curve")
    # Tiny paws gripping either side of the berry.
    for cx, seed in ((382, 41), (642, 42)):
        paint(img, ellipse_mask(cx, 820, 57, 74), (255, 241, 214),
              (232, 198, 152), (255, 252, 240), fur=cream_fur,
              fur_count=700, seed=seed, fur_length=(8, 18))
        d.ellipse(box(cx, 820, 57, 74), outline=(101, 64, 38, 155),
                  width=s(4.5))
        for dx in (-30, 0, 30):             # toe separations
            toe = spline([(cx + dx, 764), (cx + dx, 792),
                          (cx + dx * 0.8, 812)], closed=False)
            d.line(toe, fill=(160, 112, 72, 190), width=s(4),
                   joint="curve")
        d.ellipse(box(cx, 848, 22, 16), fill=(244, 160, 166, 220))


def butterfly(img, cx, cy):
    d = ImageDraw.Draw(img, "RGBA")
    for side in (-1, 1):
        d.ellipse(box(cx + side * 26, cy - 14, 27, 19),
                  fill=(94, 200, 205, 235))
        d.ellipse(box(cx + side * 20, cy + 15, 20, 14),
                  fill=(170, 150, 240, 235))
        d.ellipse(box(cx + side * 30, cy - 16, 7, 7),
                  fill=(255, 255, 255, 220))
        ant = spline([(cx, cy - 16), (cx + side * 12, cy - 34),
                      (cx + side * 24, cy - 40)], closed=False)
        d.line(ant, fill=(70, 52, 84, 255), width=s(3.5), joint="curve")
        d.ellipse(box(cx + side * 25, cy - 41, 4.5, 4.5),
                  fill=(70, 52, 84, 255))
    d.ellipse(box(cx, cy, 8, 24), fill=(70, 52, 84, 255))
    d.ellipse(box(cx, cy - 24, 9, 9), fill=(70, 52, 84, 255))


def foreground(img):
    rng = random.Random(51)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(90):                     # grass blades along the base
        x = rng.uniform(16, 1008)
        if abs(x - 512) < 300:
            continue
        y = rng.uniform(952, 1018)
        lean = rng.uniform(-14, 14)
        blade = spline([(x, y), (x + lean * 0.4, y - 22),
                        (x + lean, y - rng.uniform(34, 54))], closed=False)
        d.line(blade, fill=rng.choice([(62, 146, 104), (84, 172, 124),
                                       (48, 128, 92)]) + (215,),
               width=s(4), joint="curve")
    for x, y, r, petal in [(96, 936, 15, (255, 255, 255)),
                           (928, 944, 16, (255, 205, 220)),
                           (168, 982, 12, (255, 232, 160)),
                           (856, 988, 12, (255, 255, 255))]:
        flower(img, x, y, r, petal, (255, 190, 80))
    # finishing touches
    for hx, hy, hr, alpha in [(196, 470, 17, 190), (836, 452, 14, 175),
                              (258, 330, 11, 150)]:
        heart = [(hx, hy + hr * 1.15), (hx - hr * 1.25, hy - hr * 0.1),
                 (hx - hr * 0.62, hy - hr * 0.95), (hx, hy - hr * 0.35),
                 (hx + hr * 0.62, hy - hr * 0.95),
                 (hx + hr * 1.25, hy - hr * 0.1)]
        d.polygon(spline(heart), fill=(255, 138, 158, alpha))
        d.ellipse(box(hx - hr * 0.45, hy - hr * 0.45, hr * 0.28,
                      hr * 0.18), fill=(255, 255, 255, 170))


def render():
    img = Image.new("RGBA", (C, C), (0, 0, 0, 0))
    background(img)
    tail(img)
    cream_fur = ears(img)
    body_and_feet(img, cream_fur)
    head(img, cream_fur)
    face(img)
    strawberry(img, cream_fur)
    butterfly(img, 812, 246)
    foreground(img)
    return img.resize((SIZE, SIZE), Image.LANCZOS).convert("RGB")


def save(img, path):
    """Write the PNG, staying under 1 MiB without touching the pixels
    unless the full-colour encode would exceed the limit."""
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    data = buf.getvalue()
    for colours in (256, 192, 128):
        if len(data) <= MAX_BYTES:
            break
        buf = io.BytesIO()
        img.quantize(colors=colours, method=Image.MEDIANCUT,
                     dither=Image.NONE).save(buf, "PNG", optimize=True)
        data = buf.getvalue()
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    save(render(), out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
