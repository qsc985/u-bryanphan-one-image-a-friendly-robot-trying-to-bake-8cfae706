#!/usr/bin/env python3
"""A tiny earnest kitchen robot, dusted in flour, proudly presenting a
hilariously lopsided loaf of sourdough. Pure-stdlib rasterizer: shapes are
drawn at 2x into an RGB buffer, box-downscaled for anti-aliasing, and encoded
as PNG with zlib+struct. No Pillow, no fonts, no network.
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
W = H = 1024 * SS      # internal canvas
buf = bytearray(W * H * 3)

OUTLINE = (74, 47, 34)


def _span(y, x0, x1, col, alpha):
    """Fill horizontal span [x0, x1] on row y (internal coords)."""
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[i:i + n * 3] = bytes(col) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = col
        for k in range(i, i + n * 3, 3):
            buf[k] = int(buf[k] * ia + r * a)
            buf[k + 1] = int(buf[k + 1] * ia + g * a)
            buf[k + 2] = int(buf[k + 2] * ia + b * a)


def rect(x, y, w, h, col, alpha=255):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
    for yy in range(y0, y1 + 1):
        _span(yy, x0, x1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if rot == 0.0:
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            _span(yy, int(cx - dx), int(cx + dx), col, alpha)
    else:
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.hypot(rx, ry)
        for yy in range(int(cy - ext), int(cy + ext) + 1):
            # solve span of rotated ellipse on this row via sampling ends
            xs = []
            for xx in range(int(cx - ext), int(cx + ext) + 1, 2):
                dx, dy = xx - cx, yy - cy
                u = dx * cr + dy * sr
                v = -dx * sr + dy * cr
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1:
                    xs.append(xx)
            if xs:
                _span(yy, min(xs), max(xs) + 1, col, alpha)


def circle(cx, cy, r, col, alpha=255):
    ellipse(cx, cy, r, r, col, alpha)


def rrect(x, y, w, h, r, col, alpha=255):
    rect(x + r, y, w - 2 * r, h, col, alpha)
    rect(x, y + r, w, h - 2 * r, col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, alpha)


def poly(pts, col, alpha=255):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i]), int(xs[i + 1]), col, alpha)


def line(x0, y0, x1, y1, w, col, alpha=255):
    """Thick round-capped line."""
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS / 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, w, col, alpha=255):
    """Thick elliptical arc; angles in radians, 0 = +x, positive = down."""
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) * SS / 2))
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        circle(cx + rx * math.cos(t), cy + ry * math.sin(t), w / 2, col, alpha)


def outlined_ellipse(cx, cy, rx, ry, col, ow=5, rot=0.0):
    ellipse(cx, cy, rx + ow, ry + ow, OUTLINE, rot=rot)
    ellipse(cx, cy, rx, ry, col, rot=rot)


def outlined_rrect(x, y, w, h, r, col, ow=5):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, OUTLINE)
    rrect(x, y, w, h, r, col)


def blob(parts, col, ow=6):
    """Union of ellipses (cx, cy, rx, ry[, rot]) with one shared outline."""
    for p in parts:
        rot = p[4] if len(p) > 4 else 0.0
        ellipse(p[0], p[1], p[2] + ow, p[3] + ow, OUTLINE, rot=rot)
    for p in parts:
        rot = p[4] if len(p) > 4 else 0.0
        ellipse(p[0], p[1], p[2], p[3], col, rot=rot)


def sparkle(cx, cy, r, col=(255, 196, 64)):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], col)


def handprint(cx, cy, s, col, alpha=200, flip=1):
    ellipse(cx, cy, 13 * s, 15 * s, col, alpha)
    for dx, dy, r in ((-15, -14, 5.5), (-6, -20, 6), (4, -21, 6),
                      (13, -16, 5.5), (19, -2, 5)):
        circle(cx + flip * dx * s, cy + dy * s, r * s, col, alpha)


# ---------------------------------------------------------------- scene
def draw():
    # wall gradient
    for yy in range(1024):
        t = yy / 1024
        col = (int(250 - 14 * t), int(231 - 26 * t), int(196 - 38 * t))
        rect(0, yy, 1024, 1, col)
    # subtle wall tiles
    for gx in range(0, 1025, 128):
        rect(gx, 0, 3, 824, (238, 210, 168))
    for gy in range(0, 825, 128):
        rect(0, gy, 1024, 3, (238, 210, 168))
    # floor
    rect(0, 824, 1024, 200, (176, 116, 64))
    for i, fy in enumerate(range(824, 1024, 50)):
        rect(0, fy, 1024, 4, (146, 92, 48))
        for fx in range((i % 2) * 170, 1024, 340):
            rect(fx, fy, 4, 50, (146, 92, 48))
    rect(0, 812, 1024, 14, (214, 172, 120))          # baseboard
    ellipse(512, 918, 300, 42, (120, 74, 40), 90)    # ground shadow

    # window (left)
    outlined_rrect(64, 84, 236, 308, 26, (196, 226, 232), 7)
    circle(140, 160, 34, (255, 214, 110))            # sun
    blob([(222, 150, 44, 20), (252, 162, 34, 16)], (255, 255, 255), ow=0)
    rect(176, 84, 10, 308, OUTLINE)
    rect(64, 232, 236, 10, OUTLINE)
    for i in range(5):                               # curtain scallops
        circle(92 + i * 46, 92, 30, (232, 122, 106))
    rect(52, 392, 260, 16, (146, 92, 48))            # sill
    outlined_rrect(120, 348, 52, 46, 8, (196, 96, 66), 4)   # herb pot
    for dx, dy in ((-14, -18), (0, -28), (14, -18), (-7, -34), (8, -36)):
        ellipse(146 + dx, 348 + dy, 10, 16, (92, 160, 92), rot=dx * 0.02)

    # utensil rail (top right)
    line(756, 72, 962, 72, 9, OUTLINE)
    for ux in (800, 900):
        circle(ux, 72, 8, OUTLINE)
    line(800, 78, 800, 146, 11, (120, 84, 56))       # whisk
    for rx in (10, 22, 34):
        arc(800, 196, rx, 50, -math.pi / 2, math.pi / 2, 5, (150, 162, 170))
        arc(800, 196, rx, 50, math.pi / 2, math.pi * 1.5, 5, (150, 162, 170))
    line(900, 78, 900, 156, 11, (120, 84, 56))       # spatula
    outlined_rrect(872, 156, 56, 66, 12, (232, 122, 106), 4)
    for sx in (888, 900, 912):
        line(sx, 172, sx, 206, 6, (196, 92, 76))

    # oven (right)
    outlined_rrect(724, 452, 240, 368, 22, (84, 110, 118), 7)
    rect(724, 452, 240, 64, (66, 90, 98))
    for i, kx in enumerate((766, 824, 882, 934)):
        circle(kx, 484, 17, OUTLINE)
        circle(kx, 484, 12, (222, 228, 230))
        line(kx, 484, kx + 8, 476 - i * 2, 5, OUTLINE)
    outlined_rrect(752, 548, 184, 196, 18, (58, 40, 34), 6)   # door
    rrect(768, 564, 152, 164, 14, (244, 138, 52))             # glow
    ellipse(844, 700, 70, 40, (255, 190, 84))
    ellipse(844, 716, 46, 22, (120, 66, 40))                  # bun inside
    line(752, 532, 936, 532, 13, (196, 206, 210))              # handle
    # striped towel draped over the oven handle
    outlined_rrect(884, 528, 52, 96, 8, (250, 240, 224), 4)
    for ty in (556, 578, 600):
        rect(888, ty, 44, 9, (232, 122, 106))

    # ---- robot arms, elbows out, raised high (behind loaf) ----
    for sx, hx, bend in ((396, 322, 262), (628, 702, 762)):
        line(sx, 640, bend, 506, 46, OUTLINE)
        line(sx, 640, bend, 506, 34, (253, 246, 236))
        line(bend, 506, hx, 252, 46, OUTLINE)
        line(bend, 506, hx, 252, 34, (253, 246, 236))
        circle(bend, 506, 27, (42, 157, 143))        # elbow joint
        arc(bend, 506, 27, 27, 0, 2 * math.pi, 6, OUTLINE)
        circle(bend, 506, 9, (255, 196, 64))

    # ---- body: short and round ----
    outlined_rrect(380, 556, 264, 262, 78, (253, 246, 236), 7)
    ellipse(512, 706, 102, 96, (240, 230, 212))      # belly shading
    # apron
    poly([(438, 606), (586, 606), (612, 806), (412, 806)], OUTLINE)
    poly([(445, 614), (579, 614), (603, 798), (421, 798)], (168, 216, 208))
    line(445, 614, 466, 560, 12, (42, 157, 143))     # apron straps
    line(579, 614, 558, 560, 12, (42, 157, 143))
    outlined_rrect(470, 716, 84, 58, 10, (140, 196, 188), 4)  # pocket
    handprint(490, 666, 1.15, (255, 255, 255), 215)
    handprint(552, 752, 0.9, (255, 255, 255), 190, flip=-1)
    ellipse(512, 638, 62, 16, (255, 255, 255), 120)  # flour smear
    # neckerchief
    poly([(462, 566), (562, 566), (512, 626)], OUTLINE)
    poly([(470, 570), (554, 570), (512, 618)], (232, 122, 106))
    circle(512, 574, 15, (196, 92, 76))
    # legs + feet
    for lx in (462, 562):
        line(lx, 806, lx, 866, 44, OUTLINE)
        line(lx, 806, lx, 866, 33, (253, 246, 236))
    outlined_ellipse(448, 886, 56, 26, (42, 157, 143), 6)
    outlined_ellipse(576, 886, 56, 26, (42, 157, 143), 6)
    ellipse(430, 878, 26, 10, (255, 255, 255), 150)  # floury toe
    ellipse(596, 878, 20, 9, (255, 255, 255), 130)

    # ---- head ----
    circle(322, 452, 40, OUTLINE)                    # ear dials
    circle(322, 452, 33, (42, 157, 143))
    circle(322, 452, 14, (255, 196, 64))
    circle(702, 452, 40, OUTLINE)
    circle(702, 452, 33, (42, 157, 143))
    circle(702, 452, 14, (255, 196, 64))
    outlined_ellipse(512, 448, 188, 164, (253, 246, 236), 7)
    ellipse(512, 540, 150, 66, (240, 230, 212), 160)  # chin shading
    # face panel
    outlined_rrect(372, 356, 280, 196, 88, (38, 64, 72), 5)
    # happy closed-arc eyes
    arc(448, 442, 34, 30, math.pi * 1.08, math.pi * 1.92, 13, (140, 240, 220))
    arc(576, 442, 34, 30, math.pi * 1.08, math.pi * 1.92, 13, (140, 240, 220))
    # raised brows
    arc(448, 402, 30, 22, math.pi * 1.15, math.pi * 1.85, 8, (140, 240, 220))
    arc(576, 402, 30, 22, math.pi * 1.15, math.pi * 1.85, 8, (140, 240, 220))
    # big open proud smile
    ellipse(512, 492, 46, 34, (24, 36, 42))
    rect(466, 458, 92, 34, (38, 64, 72))             # flatten the top
    ellipse(512, 512, 27, 15, (240, 130, 140))       # tongue
    rrect(482, 486, 60, 13, 6, (255, 255, 255))      # teeth
    # rosy cheeks + flour smudge
    ellipse(404, 492, 30, 18, (244, 140, 140), 170)
    ellipse(620, 492, 30, 18, (244, 140, 140), 170)
    ellipse(636, 380, 34, 20, (255, 255, 255), 190, rot=0.5)
    ellipse(392, 330, 26, 14, (255, 255, 255), 170, rot=-0.4)
    handprint(648, 528, 0.8, (255, 255, 255), 200, flip=-1)

    # chef hat, knocked sideways by the effort, floury
    blob([(300, 322, 46, 40), (348, 296, 50, 44), (398, 312, 38, 33)],
         (255, 255, 255), ow=6)
    poly([(276, 348), (424, 330), (428, 366), (282, 384)], OUTLINE)
    poly([(282, 352), (418, 335), (421, 360), (288, 377)], (244, 240, 230))
    ellipse(348, 300, 30, 16, (255, 255, 255), 160)

    # ---- the lopsided loaf, held high overhead ----
    loaf = [(448, 158, 188, 96),           # main body
            (312, 176, 100, 88),           # huge bulging left cheek
            (420, 226, 130, 52),           # sagging belly
            (624, 196, 92, 58, 0.55),      # drooping right side
            (700, 262, 44, 30, 0.9)]       # sad dangling end
    blob(loaf, (217, 144, 63), ow=7)
    ellipse(424, 112, 162, 56, (238, 178, 96), 200)   # golden top light
    ellipse(318, 140, 72, 48, (244, 196, 120), 190)
    ellipse(486, 232, 178, 40, (176, 104, 40), 170)  # toasted underside
    ellipse(688, 262, 40, 18, (176, 104, 40), 160, rot=0.85)
    # uneven scoring slashes: pale cut with a toasted lip
    for cx, cy, rx, ry, w in ((322, 128, 50, 28, 16), (448, 100, 64, 32, 18),
                              (562, 128, 38, 22, 14), (642, 188, 28, 15, 11)):
        arc(cx, cy + 7, rx, ry, math.pi * 1.12, math.pi * 1.78, w, (168, 96, 36))
        arc(cx, cy, rx, ry, math.pi * 1.12, math.pi * 1.78, w, (252, 232, 190))
    # flour dusting on top
    for cx, cy, rx, ry in ((376, 88, 66, 18), (516, 78, 52, 15),
                           (296, 118, 38, 13), (604, 158, 32, 11)):
        ellipse(cx, cy, rx, ry, (255, 252, 244), 165)
    # hands gripping under the loaf
    for hx, hy in ((322, 256), (700, 268)):
        outlined_ellipse(hx, hy, 40, 30, (253, 246, 236), 6)
        for fx in (-22, 0, 22):
            line(hx + fx, hy - 20, hx + fx, hy - 40, 15, OUTLINE)
            line(hx + fx, hy - 20, hx + fx, hy - 40, 9, (253, 246, 236))
        ellipse(hx, hy + 8, 24, 12, (255, 255, 255), 170)

    # ta-da sparkles + flour puffs
    for cx, cy, r in ((150, 452, 26), (806, 300, 30), (880, 392, 22),
                      (132, 600, 20), (742, 356, 18)):
        sparkle(cx, cy, r)
    for cx, cy, r in ((252, 470, 15), (776, 430, 13), (716, 96, 11),
                      (196, 66, 12), (560, 48, 10)):
        circle(cx, cy, r, (255, 255, 255), 150)
        circle(cx + r, cy + 6, r * 0.6, (255, 255, 255), 120)

    # tipped flour sack (left foreground), spilling toward the robot
    blob([(168, 818, 78, 66), (228, 786, 52, 44)], (232, 214, 182), ow=6)
    ellipse(252, 772, 40, 20, (255, 252, 244), rot=0.55)  # spilling mouth
    arc(252, 772, 40, 20, 0.4, 2.6, 6, OUTLINE)
    ellipse(292, 888, 88, 25, (255, 252, 244))            # spill pile
    ellipse(352, 902, 50, 17, (255, 252, 244), 220)
    # round label on the sack
    circle(162, 822, 34, (196, 96, 66))
    circle(162, 822, 27, (250, 240, 224))
    arc(162, 814, 15, 11, 0.15, math.pi - 0.15, 6, (196, 96, 66))
    line(146, 836, 178, 836, 6, (196, 96, 66))
    # rolling pin (right foreground)
    line(736, 904, 922, 860, 46, OUTLINE)
    line(736, 904, 922, 860, 36, (222, 178, 124))
    line(700, 914, 742, 902, 20, (146, 92, 48))
    line(916, 862, 956, 852, 20, (146, 92, 48))
    ellipse(822, 874, 62, 13, (255, 255, 255), 160, rot=-0.23)
    # scattered flour + footprints
    for cx, cy, rx in ((392, 930, 40), (640, 938, 48), (512, 952, 60),
                       (180, 950, 44), (880, 946, 40)):
        ellipse(cx, cy, rx, 13, (255, 252, 244), 190)
    handprint(700, 922, 0.85, (255, 252, 244), 200)


def encode_png():
    # box downscale 2x -> 1024x1024
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
            o += 3
    raw = b"".join(b"\x00" + bytes(out[y * 3072:(y + 1) * 3072])
                   for y in range(1024))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    return png


def main():
    draw()
    png = encode_png()
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as f:
            f.write(png)
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(png)


if __name__ == "__main__":
    main()
