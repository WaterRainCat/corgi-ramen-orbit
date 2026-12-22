#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

A fully procedural illustration drawn with the Python standard library
only: shapes are rasterised onto a 2x supersampled canvas and box
downsampled for antialiasing, then written out as a PNG with zlib.
No third-party libraries, no embedded image data.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor
W = SIZE * SS


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def shade(c, f):
    return tuple(max(0, min(255, int(round(v * f)))) for v in c)


class Canvas:
    """RGB rasteriser; all coordinates are in final-image (1024) units."""

    def __init__(self):
        self.buf = bytearray(W * W * 3)

    # -- low level row span -------------------------------------------------
    def _span(self, y, x0, x1, color, alpha=255):
        """Fill pixels [x0, x1) on row y (device pixels)."""
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0
        if alpha >= 255:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            buf = self.buf
            r, g, b = color
            for i in range(base, base + n * 3, 3):
                buf[i] = int(buf[i] * ia + r * a)
                buf[i + 1] = int(buf[i + 1] * ia + g * a)
                buf[i + 2] = int(buf[i + 2] * ia + b * a)

    def _clip_interval(self, y_dev, x0, x1, clips):
        """Intersect [x0,x1) with clip circles [(cx,cy,r), ...] at a row."""
        for (cx, cy, r) in clips or ():
            dy = y_dev - cy * SS
            rr = r * SS
            if abs(dy) >= rr:
                return x0, x0
            dx = math.sqrt(rr * rr - dy * dy)
            x0 = max(x0, int(cx * SS - dx))
            x1 = min(x1, int(cx * SS + dx))
            if x1 <= x0:
                return x0, x0
        return x0, x1

    # -- shapes -------------------------------------------------------------
    def vgradient(self, top, bottom):
        for y in range(W):
            self._span(y, 0, W, lerp(top, bottom, y / (W - 1)))

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, grad=None, clips=None):
        y0 = int((cy - ry) * SS)
        y1 = int((cy + ry) * SS)
        for y in range(y0, y1 + 1):
            t = (y / SS - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t) * SS
            x0 = int(cx * SS - dx)
            x1 = int(cx * SS + dx)
            x0, x1 = self._clip_interval(y, x0, x1, clips)
            c = lerp(grad[0], grad[1], (t + 1) / 2) if grad else color
            self._span(y, x0, x1, c, alpha)

    def circle(self, cx, cy, r, color, alpha=255, grad=None, clips=None):
        self.ellipse(cx, cy, r, r, color, alpha, grad, clips)

    def poly(self, pts, color, alpha=255, grad=None, clips=None):
        ys = [p[1] for p in pts]
        y0 = int(min(ys) * SS)
        y1 = int(max(ys) * SS)
        n = len(pts)
        span_y = max(1.0, max(ys) - min(ys))
        for y in range(y0, y1 + 1):
            fy = y / SS
            nodes = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= fy < y_b) or (y_b <= fy < y_a):
                    nodes.append(x_a + (fy - y_a) / (y_b - y_a) * (x_b - x_a))
            nodes.sort()
            c = lerp(grad[0], grad[1], (fy - min(ys)) / span_y) if grad else color
            for i in range(0, len(nodes) - 1, 2):
                x0 = int(nodes[i] * SS)
                x1 = int(nodes[i + 1] * SS)
                x0, x1 = self._clip_interval(y, x0, x1, clips)
                self._span(y, x0, x1, c, alpha)

    def rrect(self, x, y, w, h, r, color, alpha=255, grad=None, clips=None):
        self.ellipse(x + r, y + r, r, r, color, alpha, None, clips)
        self.ellipse(x + w - r, y + r, r, r, color, alpha, None, clips)
        self.ellipse(x + r, y + h - r, r, r, color, alpha, None, clips)
        self.ellipse(x + w - r, y + h - r, r, r, color, alpha, None, clips)
        # centre cross, row by row so gradients/clips still apply
        for yy in range(int(y * SS), int((y + h) * SS) + 1):
            fy = yy / SS
            inset = 0.0
            if fy < y + r:
                inset = r - math.sqrt(max(0.0, r * r - (fy - y - r) ** 2))
            elif fy > y + h - r:
                inset = r - math.sqrt(max(0.0, r * r - (fy - y - h + r) ** 2))
            x0 = int((x + inset) * SS)
            x1 = int((x + w - inset) * SS)
            x0, x1 = self._clip_interval(yy, x0, x1, clips)
            c = lerp(grad[0], grad[1], (fy - y) / h) if grad else color
            self._span(yy, x0, x1, c, alpha)

    def path(self, pts, width, color, alpha=255, clips=None):
        """Thick polyline with round joins/caps (stamped discs)."""
        r = width / 2.0
        for i in range(len(pts) - 1):
            (x_a, y_a), (x_b, y_b) = pts[i], pts[i + 1]
            dist = math.hypot(x_b - x_a, y_b - y_a)
            steps = max(1, int(dist / max(1.0, r * 0.55)))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x_a + (x_b - x_a) * t, y_a + (y_b - y_a) * t,
                            r, color, alpha, None, clips)

    def line(self, p1, p2, width, color, alpha=255, clips=None):
        self.path([p1, p2], width, color, alpha, clips)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=255, clips=None, n=42):
        pts = []
        for i in range(n + 1):
            t = i / n
            u = 1 - t
            pts.append((
                u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
            ))
        self.path(pts, width, color, alpha, clips)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255, clips=None):
        """Elliptical arc; angles in degrees, 0 = +x, growing clockwise."""
        sweep = abs(a1 - a0)
        steps = max(4, int(sweep / 2.2))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.path(pts, width, color, alpha, clips)

    def band(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255, clips=None):
        """Flat elliptical arc band (single alpha fill, no stamp beading)."""
        steps = max(8, int(abs(a1 - a0) / 3))
        outer, inner = [], []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            outer.append((cx + (rx + width / 2) * math.cos(a),
                          cy + (ry + width / 2) * math.sin(a)))
            inner.append((cx + (rx - width / 2) * math.cos(a),
                          cy + (ry - width / 2) * math.sin(a)))
        self.poly(outer + inner[::-1], color, alpha, None, clips)

    def sparkle(self, cx, cy, r, color, alpha=255):
        pts = []
        for i in range(8):
            a = math.pi / 4 * i - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.22
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.poly(pts, color, alpha)

    def droplet(self, cx, cy, r, color=(255, 196, 92)):
        self.circle(cx, cy, r, shade(color, 0.82))
        self.circle(cx - r * 0.18, cy - r * 0.2, r * 0.78, color)
        self.circle(cx - r * 0.34, cy - r * 0.4, max(1.6, r * 0.26),
                    (255, 255, 255), 225)

    def paw_print(self, cx, cy, s, color, alpha=255):
        self.ellipse(cx, cy + s * 0.28, s * 0.62, s * 0.5, color, alpha)
        for dx, dy in ((-0.72, -0.34), (-0.26, -0.58), (0.26, -0.58), (0.72, -0.34)):
            self.ellipse(cx + dx * s, cy + dy * s, s * 0.24, s * 0.32, color, alpha)


def bez_pts(p0, p1, p2, p3, n=36):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
        ))
    return pts


def wavy(x0, y0, x1, y1, amp, waves, phase=0.0, n=40):
    """Wavy strand from (x0,y0) to (x1,y1) — a noodle."""
    pts = []
    dx, dy = x1 - x0, y1 - y0
    length = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length
    for i in range(n + 1):
        t = i / n
        off = amp * math.sin(phase + t * waves * 2 * math.pi) * math.sin(t * math.pi)
        pts.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
    return pts


# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------
WALL_TOP = (38, 74, 102)
WALL_BOT = (16, 36, 58)
SPACE = (7, 14, 34)
METAL = (168, 182, 196)
METAL_D = (96, 112, 130)
ORANGE = (238, 154, 74)       # corgi coat
ORANGE_D = (206, 116, 44)
CREAM = (255, 243, 224)
SUIT = (240, 244, 248)
SUIT_SH = (187, 200, 214)
ACCENT = (242, 110, 44)       # suit orange
TEAL = (24, 120, 128)
NOODLE = (255, 214, 110)
NOODLE_D = (238, 178, 72)
BROTH = (247, 190, 84)
BOWL_RED = (214, 58, 48)
INK = (43, 32, 28)


def draw_cabin(cv):
    cv.vgradient(WALL_TOP, WALL_BOT)
    # warm cabin light washing in from the upper right
    for i in range(30):
        cv.circle(1010, 40, 680 - i * 22, (255, 208, 145), 3)
    # wall panels
    panel = (255, 255, 255)
    for x in (64, 700, 940):
        cv.line((x, 0), (x, 1024), 3, panel, 22)
    for y in (120, 905):
        cv.line((0, y), (1024, y), 3, panel, 20)
    # rivets along the top panel seam
    for x in range(40, 1024, 92):
        cv.circle(x, 120, 5, METAL_D)
        cv.circle(x - 1.5, 118.5, 2, (220, 232, 244))
    # little control panel, right edge
    cv.rrect(936, 330, 74, 210, 14, (24, 52, 74))
    for i, c in enumerate([(255, 96, 84), (120, 230, 150), (255, 205, 92),
                           (120, 200, 255), (255, 150, 200)]):
        y = 366 + i * 36
        cv.circle(962, y, 9, shade(c, 0.55))
        cv.circle(962, y, 7, c)
        cv.rrect(980, y - 4, 20, 8, 4, (140, 170, 196), 160)
    # sticky notes with a tiny paw doodle, upper left wall
    for (x, y, c) in ((44, 44, (255, 224, 130)), (112, 66, (255, 183, 197))):
        cv.rrect(x + 4, y + 6, 62, 62, 4, (0, 0, 0), 70)
        cv.rrect(x, y, 62, 62, 4, c)
        cv.paw_print(x + 31, y + 32, 15, shade(c, 0.72))
    # hazard stripes along the bottom-left floor edge
    for i in range(9):
        x = -30 + i * 62
        cv.poly([(x, 1024), (x + 34, 968), (x + 66, 968), (x + 32, 1024)],
                (245, 178, 52) if i % 2 == 0 else (30, 44, 62))


def draw_porthole(cv, rng):
    cx, cy, r_out, r_in = 348, 392, 302, 264
    clip = [(cx, cy, r_in)]
    # drop shadow + metal rim
    cv.circle(cx + 10, cy + 16, r_out + 6, (0, 0, 0), 90)
    cv.circle(cx, cy, r_out, METAL_D, grad=((196, 210, 224), (92, 108, 128)))
    cv.circle(cx, cy, r_in + 14, (70, 86, 104))
    # deep space
    cv.circle(cx, cy, r_in, SPACE, grad=((16, 30, 66), (4, 8, 24)))
    # stars
    for _ in range(150):
        a = rng.uniform(0, 2 * math.pi)
        rr = r_in * math.sqrt(rng.uniform(0, 1))
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        s = rng.uniform(1.2, 3.4)
        cv.circle(x, y, s, (255, 255, 255), rng.randint(90, 255), clips=clip)
    for (x, y, s) in ((180, 210, 13), (520, 180, 10), (470, 300, 8), (140, 420, 9)):
        cv.sparkle(x, y, s, (255, 244, 200), 220)
    # a small moon
    cv.circle(168, 232, 27, (226, 232, 240), grad=((244, 248, 252), (176, 188, 204)),
              clips=clip)
    for (x, y, r) in ((158, 224, 6), (178, 242, 4.5), (172, 218, 3.5)):
        cv.circle(x, y, r, (178, 190, 206), 170, clips=clip)

    # ---- Earth, big in the lower half of the window ----
    ex, ey, er = 268, 618, 262
    eclip = clip + [(ex, ey, er)]
    cv.circle(ex, ey, er, (38, 110, 196),
              grad=((96, 178, 240), (18, 66, 150)), clips=clip)
    # continents: clustered blobs
    land = [(150, 520, 86, 52), (225, 486, 70, 44), (96, 586, 62, 48),
            (300, 548, 58, 40), (196, 600, 74, 46), (356, 500, 44, 30),
            (128, 668, 66, 42), (268, 664, 58, 38), (84, 512, 40, 30),
            (262, 512, 42, 28), (168, 648, 46, 30), (330, 618, 40, 26),
            (120, 560, 36, 26), (238, 576, 38, 24)]
    land_cols = [(92, 162, 108), (112, 176, 114), (198, 180, 124),
                 (76, 146, 102), (100, 168, 106)]
    for i, (x, y, rx, ry) in enumerate(land):
        rx, ry = rx * 0.88, ry * 0.88
        base = land_cols[i % len(land_cols)]
        cv.ellipse(x, y, rx, ry, base, clips=eclip)
        # satellite blobs break up the perfect ovals into coastlines
        cv.ellipse(x + rx * 0.72, y - ry * 0.48, rx * 0.36, ry * 0.4,
                   base, clips=eclip)
        cv.ellipse(x - rx * 0.68, y + ry * 0.42, rx * 0.3, ry * 0.36,
                   shade(base, 0.9), clips=eclip)
        cv.ellipse(x - rx * 0.25, y - ry * 0.3, rx * 0.58, ry * 0.55,
                   shade(base, 1.16), clips=eclip)
        cv.ellipse(x + rx * 0.34, y + ry * 0.26, rx * 0.38, ry * 0.4,
                   shade(base, 0.84), clips=eclip)
    for (x, y, rx, ry) in ((210, 560, 34, 19), (330, 590, 27, 16), (150, 626, 29, 17)):
        cv.ellipse(x, y, rx, ry, (222, 196, 130), 150, clips=eclip)  # drylands
    # polar cap
    cv.ellipse(ex - 30, ey - er + 16, 84, 17, (240, 248, 255), 175, clips=eclip)
    # cloud swirls: thin streaks, not ovals
    clouds = [(170, 470, 110, 13), (330, 452, 92, 11), (110, 560, 84, 10),
              (290, 620, 120, 13), (180, 700, 96, 11), (390, 560, 66, 9),
              (240, 530, 70, 8), (150, 640, 76, 9), (350, 680, 70, 9)]
    for (x, y, rx, ry) in clouds:
        cv.ellipse(x, y, rx, ry * 0.68, (255, 255, 255), 58, clips=eclip)
        cv.ellipse(x - rx * 0.3, y - ry * 0.5, rx * 0.5, ry * 0.5,
                   (255, 255, 255), 68, clips=eclip)
    # night-side shading + city lights
    cv.circle(ex + 150, ey + 90, er - 40, (6, 16, 48), 92, clips=eclip)
    for _ in range(46):
        a = rng.uniform(-0.4, 1.5)
        rr = rng.uniform(120, 235)
        x, y = ex + rr * math.cos(a), ey + rr * math.sin(a)
        if (x - cx) ** 2 + (y - cy) ** 2 < (r_in - 6) ** 2:
            cv.circle(x, y, rng.uniform(1.4, 2.6), (255, 214, 130), 230)
    # atmosphere glow along the limb
    cv.band(ex, ey, er - 3, er - 3, 168, 372, 13, (140, 220, 255), 150, clips=clip)
    cv.band(ex, ey, er - 12, er - 12, 180, 360, 7, (200, 240, 255), 170, clips=clip)
    # glass reflection streak
    cv.poly([(150, 640), (330, 150), (408, 150), (228, 640)],
            (255, 255, 255), 26, clips=clip)
    cv.poly([(262, 640), (420, 220), (448, 220), (290, 640)],
            (255, 255, 255), 18, clips=clip)
    # rim bolts + inner shadow
    cv.arc(cx, cy, r_in + 4, r_in + 4, 0, 360, 9, (40, 54, 70), 190)
    for i in range(12):
        a = math.radians(i * 30 + 15)
        x, y = cx + (r_out - 19) * math.cos(a), cy + (r_out - 19) * math.sin(a)
        cv.circle(x, y, 9, (84, 100, 118))
        cv.circle(x - 2.5, y - 2.5, 3.4, (226, 238, 248))


def draw_backpack(cv):
    # life-support pack peeking out behind the suit, left side
    cv.rrect(428, 512, 128, 218, 34, (52, 84, 104),
             grad=((96, 132, 156), (44, 72, 94)))
    cv.rrect(446, 534, 92, 74, 16, (30, 58, 78))
    for i, c in enumerate([(120, 230, 150), (255, 205, 92), (120, 200, 255)]):
        cv.circle(468 + i * 26, 560, 8, c)
    cv.rrect(458, 586, 68, 10, 5, (150, 190, 214), 200)
    # twin tanks
    for x in (452, 502):
        cv.rrect(x, 624, 40, 92, 18, (196, 210, 222),
                 grad=((228, 238, 246), (150, 168, 186)))
        cv.rrect(x, 648, 40, 14, 6, ACCENT)
    # corrugated hose looping from the pack to the suit's shoulder port
    hose = bez_pts((520, 548), (446, 512), (452, 622), (534, 646))
    cv.path(hose, 25, (84, 102, 122))
    cv.path(hose, 16, (132, 152, 172))
    for i in range(3, len(hose) - 3, 4):
        x, y = hose[i]
        cv.circle(x, y, 9.5, (92, 112, 134), 150)
    cv.circle(534, 646, 15, (70, 88, 108))
    cv.circle(534, 646, 8, ACCENT)


def draw_suit_body(cv):
    # soft contact shadow on the cabin wall
    cv.ellipse(690, 700, 235, 250, (0, 0, 0), 62)
    # torso: a round little suit, belly forward
    cv.ellipse(662, 648, 168, 156, SUIT, grad=((252, 254, 255), (196, 210, 224)))
    cv.ellipse(662, 700, 138, 104, (255, 255, 255), 120)          # belly light
    cv.arc(662, 648, 168, 156, 18, 162, 10, SUIT_SH, 160)         # lower shading
    # belt
    cv.band(662, 706, 150, 112, 26, 154, 22, (70, 92, 112))
    cv.rrect(634, 772, 56, 34, 9, (245, 190, 80))                  # buckle
    cv.rrect(646, 780, 32, 18, 6, (160, 110, 40))
    # chest control unit
    cv.rrect(598, 626, 128, 92, 18, (34, 64, 84),
             grad=((52, 88, 112), (26, 50, 70)))
    cv.rrect(614, 640, 60, 30, 7, (140, 230, 210))
    cv.path(wavy(620, 656, 668, 656, 6, 2.2), 4, (20, 110, 100))
    for i, c in enumerate([(255, 96, 84), (255, 205, 92), (120, 230, 150)]):
        cv.circle(696, 646 + i * 24, 8.5, shade(c, 0.6))
        cv.circle(696, 646 + i * 24, 7, c)
        cv.circle(693.5, 643.5 + i * 24, 2.4, (255, 255, 255), 220)
    cv.rrect(614, 684, 52, 22, 6, ACCENT)
    cv.paw_print(640, 696, 9, (255, 255, 255))
    # mission patch on the left chest
    cv.circle(752, 692, 27, (28, 84, 140))
    cv.band(752, 692, 24, 24, 0, 360, 4, (255, 214, 110))
    cv.circle(752, 698, 11, (96, 178, 240))
    cv.ellipse(747, 694, 7, 4.5, (104, 198, 122))
    cv.sparkle(766, 678, 7, (255, 244, 200))
    # suit seams / wrinkles
    cv.arc(560, 690, 60, 84, 110, 205, 5, SUIT_SH, 170)
    cv.arc(764, 690, 60, 84, -25, 70, 5, SUIT_SH, 170)


def draw_legs(cv):
    # short legs kicking in zero gravity, boot soles toward the viewer
    # left boot peeks out from behind the bowl so both feet read
    for (hx, hy, bx, by) in ((566, 756, 396, 878), (756, 756, 806, 836)):
        cv.path([(hx, hy), ((hx + bx) / 2, (hy + by) / 2 + 16), (bx, by - 26)],
                74, SUIT)
        cv.line((bx - 27, by - 54), (bx + 27, by - 54), 14, ACCENT)  # boot cuff
        # sole facing us, with a paw pad — the corgi joke
        cv.ellipse(bx, by, 47, 54, (96, 74, 62),
                   grad=((128, 100, 82), (78, 58, 46)))
        cv.ellipse(bx, by, 38, 45, (238, 196, 168))
        cv.paw_print(bx, by + 4, 27, (214, 130, 118))


def draw_head(cv):
    hx, hy = 655, 402
    # ears first (they poke up inside the helmet)
    for sgn in (-1, 1):
        # wide-based, round-tipped ears — corgi, not cat; the tip is
        # part of the ear polygon so it never reads as a floating blob
        base_x = hx + sgn * 98
        tip_x = hx + sgn * 108
        ear = [(base_x - 66, hy - 40), (tip_x - 40, hy - 126),
               (tip_x - 19, hy - 156), (tip_x + 21, hy - 154),
               (tip_x + 43, hy - 122), (base_x + 66, hy - 58),
               (base_x + 34, hy - 24), (base_x - 30, hy - 26)]
        cv.poly(ear, ORANGE_D, grad=((246, 170, 92), (206, 116, 44)))
        inner = [(base_x - 30, hy - 60), (tip_x - sgn * 2, hy - 128),
                 (base_x + 36, hy - 72), (base_x + 8, hy - 46)]
        cv.poly(inner, (248, 178, 168))
        cv.poly([(base_x - 13, hy - 70), (tip_x - sgn * 4, hy - 112),
                 (base_x + 20, hy - 76)], (252, 204, 190))
    # head
    cv.ellipse(hx, hy, 152, 136, ORANGE, grad=((250, 182, 104), (222, 132, 56)))
    # cream cheeks + blaze
    cv.ellipse(hx - 92, hy + 52, 62, 58, CREAM, 235)
    cv.ellipse(hx + 92, hy + 52, 62, 58, CREAM, 235)
    cv.poly([(hx - 17, hy - 128), (hx + 17, hy - 128), (hx + 36, hy + 6),
             (hx - 36, hy + 6)], CREAM)
    # cheek fluff tufts sticking out sideways
    for sgn in (-1, 1):
        for dy in (22, 54, 84):
            cv.poly([(hx + sgn * 126, hy + dy - 18), (hx + sgn * 156, hy + dy + 4),
                     (hx + sgn * 120, hy + dy + 24)], CREAM)
    cv.ellipse(hx, hy + 66, 88, 62, CREAM)                          # muzzle
    # forehead tuft
    cv.path(wavy(hx - 34, hy - 122, hx + 6, hy - 152, 9, 1.2), 15, ORANGE)
    cv.path(wavy(hx + 38, hy - 120, hx + 12, hy - 150, 9, 1.2), 15, ORANGE)
    # pale corgi brow spots + raised, delighted brows
    for sgn in (-1, 1):
        cv.ellipse(hx + sgn * 68, hy - 56, 19, 9, (255, 220, 170), 175)
    cv.arc(hx - 68, hy - 58, 30, 20, 196, 330, 8, (150, 84, 36))
    cv.arc(hx + 68, hy - 58, 30, 20, 210, 344, 8, (150, 84, 36))
    # big shiny eyes, glancing down at the noodles
    for sgn in (-1, 1):
        ex = hx + sgn * 68
        cv.ellipse(ex, hy - 6, 27, 34, (52, 34, 26))
        cv.ellipse(ex, hy + 8, 20, 23, (96, 56, 32))   # iris low = looking down
        cv.circle(ex - 8, hy - 12, 9, (255, 255, 255))
        cv.circle(ex + 9, hy + 16, 4.5, (255, 255, 255), 230)
        cv.arc(ex, hy - 8, 28, 34, 195, 345, 6, (120, 66, 30))  # upper lid
    # blush
    cv.ellipse(hx - 116, hy + 44, 30, 17, (255, 140, 130), 130)
    cv.ellipse(hx + 116, hy + 44, 30, 17, (255, 140, 130), 130)
    # nose
    cv.ellipse(hx, hy + 42, 27, 19, (58, 40, 38))
    cv.ellipse(hx - 8, hy + 35, 10, 6, (255, 255, 255), 200)
    cv.line((hx, hy + 58), (hx, hy + 70), 6, (150, 96, 70))
    # open slurping mouth
    cv.ellipse(hx + 6, hy + 92, 40, 32, (122, 44, 44))
    cv.ellipse(hx + 6, hy + 106, 27, 17, (248, 138, 148))          # tongue
    cv.ellipse(hx - 16, hy + 74, 10, 6, (255, 255, 255))           # teeth hint
    cv.arc(hx + 6, hy + 88, 42, 34, 8, 172, 7, (150, 96, 70))


def draw_bowl(cv):
    bx, by = 578, 806          # rim centre; bowl is the foreground hero prop
    cv.ellipse(bx + 14, by + 96, 196, 118, (0, 0, 0), 66)          # wall shadow
    # bowl body: a wide half-ellipse with a foot ring
    body = [(bx - 196 + 392 * i / 40,
             by + 128 * math.sin(math.pi * i / 40) ** 0.82) for i in range(41)]
    cv.poly(body + [(bx + 196, by), (bx - 196, by)], BOWL_RED,
            grad=((232, 84, 68), (168, 36, 34)))
    cv.arc(bx, by + 6, 188, 118, 16, 164, 15, (255, 236, 214))     # cream band
    cv.arc(bx, by + 6, 172, 104, 20, 160, 6, (255, 214, 110))
    cv.paw_print(bx, by + 76, 30, (255, 240, 220))                  # emblem
    cv.rrect(bx - 62, by + 118, 124, 24, 10, (150, 32, 30))         # foot
    # rim + broth surface
    cv.ellipse(bx, by, 198, 56, (255, 240, 220))
    cv.ellipse(bx, by, 184, 48, BROTH, grad=((255, 214, 120), (240, 168, 66)))
    # noodle mounds: stacked wavy strands
    rng = random.Random(7)
    for row in range(6):
        yy = by - 30 + row * 11
        x0 = bx - 150 + rng.uniform(0, 26)
        x1 = bx + 150 - rng.uniform(0, 26)
        cv.path(wavy(x0, yy, x1, yy + rng.uniform(-5, 5), 7, 5.5,
                     rng.uniform(0, 6)), 9, NOODLE_D)
        cv.path(wavy(x0, yy - 3, x1, yy - 3, 7, 5.5, rng.uniform(0, 6)), 6, NOODLE)
    # toppings: halved egg, chashu slice, narutomaki, seaweed, onions
    cv.ellipse(bx - 104, by - 12, 36, 23, (255, 252, 244))
    cv.circle(bx - 104, by - 14, 14, (255, 176, 52))
    cv.circle(bx - 109, by - 19, 4.5, (255, 226, 150))
    # chashu: tan pork slice with a fat spiral, centre-left of the bowl
    cv.ellipse(bx - 34, by - 20, 38, 24, (226, 178, 138))
    cv.ellipse(bx - 34, by - 20, 29, 17, (240, 202, 164))
    cv.arc(bx - 34, by - 20, 19, 11, 0, 320, 6, (214, 160, 118))
    cv.arc(bx - 34, by - 20, 9, 5.5, 30, 350, 5, (226, 178, 138))
    cv.circle(bx + 112, by - 8, 30, (255, 252, 244))
    cv.arc(bx + 112, by - 8, 19, 19, 0, 300, 8, (248, 130, 168))
    cv.arc(bx + 112, by - 8, 9, 9, 40, 340, 7, (248, 130, 168))
    # seaweed sheet tucked at an angle, with a lighter sheen stripe
    cv.poly([(bx + 48, by - 38), (bx + 98, by - 54), (bx + 108, by - 4),
             (bx + 58, by + 6)], (28, 74, 58))
    cv.poly([(bx + 58, by - 34), (bx + 96, by - 47), (bx + 102, by - 10),
             (bx + 66, by - 2)], (44, 110, 80))
    cv.line((bx + 66, by - 30), (bx + 74, by + 0), 5, (110, 190, 140), 170)
    for (x, y) in ((bx - 40, by + 18), (bx + 8, by - 26), (bx + 58, by + 22),
                   (bx - 142, by + 8), (bx + 146, by + 16)):
        cv.circle(x, y, 9, (84, 190, 96))
        cv.circle(x, y, 4.5, (196, 240, 190))
    # glossy broth highlights
    cv.ellipse(bx - 120, by - 30, 52, 10, (255, 255, 255), 90)
    cv.ellipse(bx + 130, by + 24, 40, 8, (255, 255, 255), 70)


def draw_arms_and_noodles(cv):
    # left arm reaching to steady the (floating) bowl
    cv.path([(548, 640), (472, 700), (428, 772)], 66, SUIT)
    cv.line((436, 736), (461, 757), 15, ACCENT)                    # cuff band
    # right arm raised, paw gripping the chopsticks
    cv.path([(786, 622), (852, 578), (878, 522)], 66, SUIT)
    cv.line((838, 570), (896, 528), 17, ACCENT)                    # cuff band
    cv.arc(786, 622, 40, 44, -60, 90, 7, SUIT_SH, 160)

    tip = (716, 618)           # chopstick tips, pinching the noodle bundle
    # hanging noodle curtain from the tips down into the bowl
    for i, dx in enumerate((-34, -20, -8, 4, 16, 28)):
        x_top = tip[0] + dx * 0.55
        x_bot = 640 + dx * 1.7
        cv.path(wavy(x_top, tip[1] + 6, x_bot, 792, 8, 2.3, i * 1.7), 8.5, NOODLE_D)
        cv.path(wavy(x_top, tip[1] + 6, x_bot, 792, 8, 2.3, i * 1.7), 5.5, NOODLE)
    # the slurp: thick strands stretching from the bundle up into the
    # mouth. A little "noodle port" hatch on the neck ring sells how
    # they get through the sealed helmet — the joke, engineered.
    cv.ellipse(668, 544, 36, 21, (70, 88, 108))
    cv.ellipse(668, 544, 28, 15, (30, 58, 78))
    for dx in (-30, 30):
        cv.circle(668 + dx, 544, 4.5, (226, 238, 248))
    for i, dx in enumerate((-18, -9, 0, 9, 18)):
        cv.path(wavy(tip[0] + dx, tip[1] - 4, 668 + dx * 0.35, 500, 7, 2.2,
                     i * 2.1), 11, NOODLE_D)
        cv.path(wavy(tip[0] + dx, tip[1] - 4, 668 + dx * 0.35, 500, 7, 2.2,
                     i * 2.1), 7.5, NOODLE)
    # noodle bundle at the pinch point
    cv.ellipse(tip[0] + 3, tip[1] + 4, 42, 27, NOODLE_D)
    cv.ellipse(tip[0], tip[1], 40, 26, NOODLE)
    for i in range(4):
        cv.path(wavy(tip[0] - 34, tip[1] - 12 + i * 8, tip[0] + 34,
                     tip[1] - 10 + i * 8, 6, 3, i), 5, NOODLE_D)
    # chopsticks: two clearly separated, dark-outlined tapered sticks
    # pinching the bundle from above and below
    # stick ends peek out either side of the gripping paw (878, 520)
    for (px, py, tx, ty) in ((856, 486, tip[0] - 14, tip[1] - 20),
                             (904, 558, tip[0] + 30, tip[1] + 24)):
        dx, dy = tx - px, ty - py
        length = math.hypot(dx, dy)
        nx, ny = -dy / length, dx / length
        for half, col in ((11, (92, 54, 28)), (7.5, None)):
            cv.poly([(px + nx * half, py + ny * half),
                     (px - nx * half, py - ny * half),
                     (tx - nx * half * 0.38, ty - ny * half * 0.38),
                     (tx + nx * half * 0.38, ty + ny * half * 0.38)],
                    col or (168, 108, 58),
                    grad=None if col else ((196, 140, 82), (140, 88, 46)))
        cv.circle(px, py, 9, (92, 54, 28))
        cv.circle(px, py, 6.5, (196, 140, 82))
    # paws (orange, with toe beans) over sticks and bowl rim
    cv.ellipse(878, 520, 40, 36, ORANGE, grad=((250, 182, 104), (222, 132, 56)))
    for dx in (-18, 0, 18):
        cv.ellipse(878 + dx, 496, 11, 13, ORANGE)
    cv.paw_print(878, 528, 20, (214, 130, 118))
    # finger wraps over both stick shafts, so the paw reads as gripping
    for (fx, fy) in ((848, 502), (904, 542)):
        cv.ellipse(fx, fy, 16, 12, ORANGE_D)
        cv.ellipse(fx - 2, fy - 2, 13, 9.5, ORANGE)
    cv.ellipse(424, 786, 42, 34, ORANGE, grad=((250, 182, 104), (222, 132, 56)))
    for dx in (-20, 0, 20):
        cv.ellipse(424 + dx, 764, 11, 13, ORANGE)
    cv.paw_print(424, 792, 19, (214, 130, 118))


def draw_helmet(cv):
    hx, hy, r = 655, 398, 212
    # glass tint + big soft reflection, kept subtle so the face stays cute
    cv.circle(hx, hy, r, (170, 220, 250), 26)
    cv.band(hx, hy, r - 36, r - 36, 172, 258, 26, (255, 255, 255), 52)
    cv.band(hx, hy, r - 62, r - 62, 190, 238, 11, (255, 255, 255), 80)
    cv.band(hx, hy, r - 42, r - 42, 30, 72, 14, (255, 255, 255), 40)
    cv.sparkle(hx - 152, hy - 104, 15, (255, 255, 255), 235)
    # broth splat on the cheek/glass from an over-enthusiastic slurp
    for (x, y, r) in ((744, 476, 11), (762, 494, 6), (730, 496, 5),
                      (756, 460, 4)):
        cv.circle(x, y, r, (247, 176, 72), 205)
        cv.circle(x - r * 0.3, y - r * 0.35, max(1.6, r * 0.3),
                  (255, 240, 200), 230)
    # rim
    cv.band(hx, hy, r, r, 0, 360, 17, (198, 212, 226))
    cv.band(hx, hy, r, r, 140, 300, 17, (240, 248, 252))
    cv.band(hx, hy, r - 11, r - 11, 0, 360, 4, (120, 140, 160), 170)
    # neck ring: a collar band at the base of the bubble, not a disc
    cv.band(hx, hy + 128, 158, 62, 12, 168, 30, (168, 186, 204))
    cv.band(hx, hy + 142, 158, 62, 16, 164, 10, ACCENT)
    for i in range(7):
        a = math.radians(28 + i * 21)
        cv.circle(hx + 158 * math.cos(a), hy + 128 + 62 * math.sin(a), 6,
                  (96, 112, 130))


def draw_floating(cv, rng):
    # steam that balls up into bubbles in zero gravity
    for (x, y, r) in ((418, 692, 24), (460, 626, 18), (406, 592, 13),
                      (496, 560, 10), (772, 706, 14)):
        cv.circle(x, y, r, (255, 255, 255), 135)
        cv.circle(x - r * 0.34, y - r * 0.38, max(2.0, r * 0.28),
                  (255, 255, 255), 220)
    # escaped broth droplets + spring onion rings
    for (x, y, r) in ((806, 686, 15), (852, 742, 11), (392, 866, 13),
                      (316, 772, 10), (906, 452, 9)):
        cv.droplet(x, y, r)
    for (x, y) in ((828, 640), (366, 690), (884, 806)):
        cv.circle(x, y, 11, (84, 190, 96))
        cv.circle(x, y, 5.5, (196, 240, 190))
    # a loose noodle curl drifting away, trailing a droplet
    curl = []
    for i in range(46):
        t = i / 45
        a = t * math.pi * 4.4
        rr = 6 + 30 * t
        curl.append((332 + rr * math.cos(a), 884 + rr * math.sin(a) * 0.82))
    cv.path(curl, 8, NOODLE_D)
    cv.path(curl, 5, NOODLE)
    cv.droplet(300, 928, 9)
    # floating spoon, upper right
    cv.path([(884, 268), (928, 330)], 13, (196, 210, 222))
    cv.ellipse(872, 248, 30, 38, (214, 226, 238),
               grad=((240, 248, 252), (170, 188, 206)))
    cv.ellipse(872, 250, 20, 27, (176, 194, 212))
    cv.ellipse(872, 256, 15, 19, BROTH)          # a spoonful of broth
    cv.ellipse(866, 246, 6, 8, (255, 230, 160))
    cv.ellipse(862, 232, 7, 11, (255, 255, 255), 210)
    cv.droplet(846, 300, 8)
    # seasoning packet tumbling nearby
    px, py = 912, 884
    cv.poly([(px - 44, py - 58), (px + 40, py - 72), (px + 52, py + 46),
             (px - 32, py + 60)], (245, 178, 52),
            grad=((255, 206, 96), (232, 150, 40)))
    cv.poly([(px - 44, py - 58), (px + 40, py - 72), (px + 44, py - 44),
             (px - 40, py - 30)], BOWL_RED)
    cv.paw_print(px + 4, py - 2, 22, (255, 248, 230))
    # wavy noodle lines printed under the paw, so it reads as seasoning
    for dy in (30, 42):
        cv.path(wavy(px - 26, py + dy, px + 34, py + dy - 6, 4, 3), 4.5,
                (255, 248, 230))
    for i in range(6):  # crimped edge
        cv.circle(px - 38 + i * 16, py - 62 - i * 2, 5, (200, 120, 36))
    # sparkles of pure joy around the corgi
    for (x, y, s) in ((452, 300, 15), (896, 408, 14), (842, 176, 11),
                      (470, 520, 10), (958, 620, 10)):
        cv.sparkle(x, y, s, (255, 230, 150), 235)
    # gentle vignette
    for (x, y) in ((0, 0), (1024, 0), (0, 1024), (1024, 1024)):
        cv.circle(x, y, 520, (4, 10, 22), 30)
    # final clean-up: feather-repaint the blaze centre (cream under
    # glass tint) so no stray seam mark sits between the eyes
    for r, a in ((23, 70), (19, 140), (16, 255)):
        cv.ellipse(655, 398, r, r, (246, 241, 227), a)


def render():
    cv = Canvas()
    rng = random.Random(20261223)
    draw_cabin(cv)
    draw_porthole(cv, rng)
    draw_backpack(cv)
    draw_suit_body(cv)
    draw_legs(cv)
    draw_head(cv)
    draw_bowl(cv)
    draw_helmet(cv)
    # arms/noodles last of the figure so the slurp crosses the neck ring
    draw_arms_and_noodles(cv)
    draw_floating(cv, rng)
    return cv


def downsample(cv):
    """Box-downsample the supersampled canvas to SIZE x SIZE RGB rows."""
    src = cv.buf
    out = bytearray(SIZE * SIZE * 3)
    stride = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4] + 2) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5] + 2) >> 2
            o += 3
    return out


def write_png(path, rgb):
    raw = bytearray()
    row = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * row:(y + 1) * row]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample(render()))
    print(f"wrote {path} ({SIZE}x{SIZE}, {size} bytes)")


if __name__ == "__main__":
    main()
