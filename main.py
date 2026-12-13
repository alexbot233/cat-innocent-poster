#!/usr/bin/env python3
"""Render 'The Cat Is Innocent' - a single-frame PNG poster.

Deterministic, stdlib-only. Writes $OUT_DIR/entry.png (default /output).
"""
from __future__ import annotations

import math
import os
import struct
import zlib
from pathlib import Path

W, H = 900, 900

# Warm flat palette
WALL = (250, 244, 232)
FLOOR = (236, 214, 182)
FLOOR_SHADOW = (224, 198, 160)
BASEBOARD = (214, 190, 160)
RUG = (244, 228, 206)
RUG_EDGE = (228, 206, 178)

CAT = (72, 74, 88)          # dark charcoal for strong silhouette
CAT_LIGHT = (96, 99, 116)
CAT_INNER_EAR = (226, 170, 160)
CAT_CHEST = (232, 232, 236)
CAT_NOSE = (236, 170, 160)
WHITE = (255, 255, 255)
BLACK = (40, 40, 46)
PUPIL = (34, 36, 44)
EYE_HIGHLIGHT = (255, 255, 255)
PINK = (242, 190, 186)

POT = (196, 104, 62)
POT_DARK = (168, 82, 48)
POT_RIM = (210, 120, 74)
POT_INNER = (140, 68, 44)

SOIL = (110, 74, 46)
SOIL_DARK = (86, 56, 34)
SOIL_LIGHT = (134, 94, 60)

PLANT_GREEN = (92, 140, 78)
PLANT_GREEN_DARK = (66, 112, 58)
PLANT_YELLOW = (226, 190, 90)

PAW = (78, 50, 30)  # bold pawprints - dark soil color, high contrast on floor
PAW_DARK = (58, 36, 20)

SHADOW = (210, 188, 160)
OUTLINE = (60, 52, 46)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Canvas:
    def __init__(self, w: int, h: int, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        r, g, b = bg
        for i in range(w * h):
            j = i * 3
            self.px[j] = r
            self.px[j + 1] = g
            self.px[j + 2] = b

    def set_pixel(self, x: int, y: int, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = int(clamp(x0, 0, self.w))
        x1 = int(clamp(x1, 0, self.w))
        y0 = int(clamp(y0, 0, self.h))
        y1 = int(clamp(y1, 0, self.h))
        if x1 <= x0 or y1 <= y0:
            return
        r, g, b = color
        for y in range(y0, y1):
            row = (y * self.w + x0) * 3
            n = x1 - x0
            self.px[row:row + n * 3] = bytes((r, g, b)) * n

    def fill_circle(self, cx, cy, r, color):
        self.fill_ellipse(cx, cy, r, r, color)

    def fill_ellipse(self, cx, cy, rx, ry, color):
        if rx <= 0 or ry <= 0:
            return
        x0 = int(math.floor(cx - rx - 1))
        x1 = int(math.ceil(cx + rx + 1))
        y0 = int(math.floor(cy - ry - 1))
        y1 = int(math.ceil(cy + ry + 1))
        x0 = clamp(x0, 0, self.w)
        x1 = clamp(x1, 0, self.w)
        y0 = clamp(y0, 0, self.h)
        y1 = clamp(y1, 0, self.h)
        rx2 = rx * rx
        ry2 = ry * ry
        r, g, b = color
        for y in range(y0, y1):
            dy = (y + 0.5 - cy)
            dy2 = dy * dy
            if dy2 > ry2:
                continue
            # horizontal span
            dx_max = rx * math.sqrt(max(0.0, 1.0 - dy2 / ry2))
            sx = int(math.floor(cx - dx_max))
            ex = int(math.ceil(cx + dx_max))
            if sx < x0:
                sx = x0
            if ex > x1:
                ex = x1
            if ex <= sx:
                continue
            row = (y * self.w + sx) * 3
            n = ex - sx
            self.px[row:row + n * 3] = bytes((r, g, b)) * n

    def fill_poly(self, pts, color):
        # Scanline polygon fill.
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y_min = max(0, int(math.floor(min(ys))))
        y_max = min(self.h - 1, int(math.ceil(max(ys))))
        r, g, b = color
        npts = len(pts)
        for y in range(y_min, y_max + 1):
            yscan = y + 0.5
            inter = []
            for i in range(npts):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % npts]
                if y1 == y2:
                    continue
                if yscan < min(y1, y2) or yscan >= max(y1, y2):
                    continue
                x = x1 + (yscan - y1) * (x2 - x1) / (y2 - y1)
                inter.append(x)
            inter.sort()
            for k in range(0, len(inter), 2):
                if k + 1 >= len(inter):
                    break
                sx = int(math.floor(inter[k]))
                ex = int(math.ceil(inter[k + 1]))
                if sx < 0:
                    sx = 0
                if ex > self.w:
                    ex = self.w
                if ex <= sx:
                    continue
                row = (y * self.w + sx) * 3
                n = ex - sx
                self.px[row:row + n * 3] = bytes((r, g, b)) * n

    def fill_round_rect(self, x0, y0, x1, y1, radius, color):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        radius = int(radius)
        if x1 <= x0 or y1 <= y0:
            return
        radius = max(0, min(radius, (x1 - x0) // 2, (y1 - y0) // 2))
        # center and sides
        self.fill_rect(x0 + radius, y0, x1 - radius, y1, color)
        self.fill_rect(x0, y0 + radius, x0 + radius, y1 - radius, color)
        self.fill_rect(x1 - radius, y0 + radius, x1, y1 - radius, color)
        # corners
        self.fill_circle(x0 + radius, y0 + radius, radius, color)
        self.fill_circle(x1 - radius - 1, y0 + radius, radius, color)
        self.fill_circle(x0 + radius, y1 - radius - 1, radius, color)
        self.fill_circle(x1 - radius - 1, y1 - radius - 1, radius, color)

    def stroke_thick_line(self, x0, y0, x1, y1, thickness, color):
        # Draw as a series of circles along the line (simple, deterministic).
        dx = x1 - x0
        dy = y1 - y0
        dist = math.hypot(dx, dy)
        if dist == 0:
            self.fill_circle(x0, y0, thickness / 2, color)
            return
        steps = max(2, int(dist * 2))
        r = thickness / 2
        for i in range(steps + 1):
            t = i / steps
            x = x0 + dx * t
            y = y0 + dy * t
            self.fill_circle(x, y, r, color)

    def fill_ring(self, cx, cy, outer_r, inner_r, color):
        # simple ring by drawing outer then punching inner using bounds (approx via mask)
        # For small rings easier to just draw per-pixel in bbox
        if outer_r <= 0 or inner_r < 0 or inner_r >= outer_r:
            if outer_r > 0:
                self.fill_circle(cx, cy, outer_r, color)
            return
        x0 = int(math.floor(cx - outer_r - 1))
        x1 = int(math.ceil(cx + outer_r + 1))
        y0 = int(math.floor(cy - outer_r - 1))
        y1 = int(math.ceil(cy + outer_r + 1))
        x0 = clamp(x0, 0, self.w)
        x1 = clamp(x1, 0, self.w)
        y0 = clamp(y0, 0, self.h)
        y1 = clamp(y1, 0, self.h)
        or2 = outer_r * outer_r
        ir2 = inner_r * inner_r
        r, g, b = color
        for y in range(y0, y1):
            dy = y + 0.5 - cy
            dy2 = dy * dy
            if dy2 > or2:
                continue
            for x in range(x0, x1):
                dx = x + 0.5 - cx
                d2 = dx * dx + dy2
                if ir2 <= d2 <= or2:
                    i = (y * self.w + x) * 3
                    self.px[i] = r
                    self.px[i + 1] = g
                    self.px[i + 2] = b


def draw_pawprint(c: Canvas, cx, cy, size, angle_deg, color, color_dark=None):
    """Draw a paw print: one big pad and four toe beans. angle_deg points 'forward'."""
    if color_dark is None:
        color_dark = color
    a = math.radians(angle_deg)
    # local axes: forward = (sin? better use standard)
    # forward vector
    fx = math.sin(a)
    fy = -math.cos(a)
    # right vector
    rx = math.cos(a)
    ry = math.sin(a)

    def T(lx, ly):
        # local (right, forward) to world
        return (cx + rx * lx + fx * ly, cy + ry * lx + fy * ly)

    # main pad (slightly wider)
    px, py = T(0, -size * 0.05)
    c.fill_ellipse(px, py, size * 0.55, size * 0.45, color)
    # highlight/shadow bottom
    px2, py2 = T(0, -size * 0.15)
    c.fill_ellipse(px2, py2, size * 0.42, size * 0.32, color_dark)

    # toe beans
    toes = [(-0.42, 0.55, 0.20), (-0.15, 0.72, 0.19), (0.15, 0.72, 0.19), (0.42, 0.55, 0.20)]
    for tx, ty, tr in toes:
        px, py = T(tx * size, ty * size)
        c.fill_ellipse(px, py, size * tr, size * (tr * 1.05), color)
        px2, py2 = T(tx * size, (ty - 0.04) * size)
        c.fill_ellipse(px2, py2, size * tr * 0.75, size * tr * 0.8, color_dark)


def draw_scene(c: Canvas):
    # Background: wall and floor
    horizon = 360
    c.fill_rect(0, 0, W, horizon, WALL)
    c.fill_rect(0, horizon, W, H, FLOOR)

    # subtle floor gradient bands (flat poster style)
    for i, shade in enumerate([FLOOR, (232, 208, 174), (228, 202, 166), (236, 214, 182), FLOOR]):
        y0 = horizon + i * 108
        y1 = horizon + (i + 1) * 108
        c.fill_rect(0, y0, W, min(y1, H), shade)

    # baseboard
    c.fill_rect(0, horizon - 10, W, horizon + 18, BASEBOARD)
    c.fill_rect(0, horizon + 18, W, horizon + 22, (200, 176, 146))

    # keep wall clean and uncluttered (no frame/art distraction)
    # rug / floor mat under scene for warmth
    c.fill_ellipse(470, 700, 360, 150, RUG_EDGE)
    c.fill_ellipse(470, 700, 340, 132, RUG)

    # A faint shadow under pot area
    c.fill_ellipse(260, 690, 170, 55, (218, 196, 164))
    # shadow under cat (kept light so paw trail remains readable)
    c.fill_ellipse(665, 748, 140, 30, (220, 198, 168))

    # Tipped pot and spilled soil (the evidence)
    draw_spill_and_pot(c)

    # Pawprint trail from soil to cat paws (THE PUNCHLINE - boldest element)
    draw_paw_trail(c)

    # Cat (sits on right, composed, innocent)
    draw_cat(c)

    # a few small soil crumbs near trail for continuity (subtle)
    for (sx, sy, sr) in [(430, 640, 5), (505, 655, 4), (360, 675, 4), (545, 620, 3)]:
        c.fill_circle(sx, sy, sr, SOIL_DARK)


def draw_spill_and_pot(c: Canvas):
    # Soil mound spilling from pot
    c.fill_ellipse(360, 665, 150, 70, SOIL)
    c.fill_ellipse(340, 655, 120, 55, SOIL_LIGHT)
    c.fill_ellipse(400, 680, 90, 45, SOIL_DARK)
    c.fill_ellipse(300, 685, 70, 35, SOIL_DARK)
    # a few clumps
    for (cx, cy, rx, ry, col) in [
        (430, 645, 28, 18, SOIL),
        (280, 650, 24, 16, SOIL),
        (455, 685, 22, 14, SOIL_DARK),
        (250, 700, 18, 12, SOIL_DARK),
        (390, 700, 26, 15, SOIL),
    ]:
        c.fill_ellipse(cx, cy, rx, ry, col)

    # Pot body (tipped on its side, mouth facing right toward spill)
    # We'll draw as a rotated-ish shape using polygon + ellipses.
    # Pot base is on the left, mouth open to the right.
    pot_cx, pot_cy = 210, 610
    # outer body
    body = [(120, 650), (150, 560), (270, 540), (330, 590), (320, 660), (250, 700), (150, 700)]
    c.fill_poly(body, POT)
    # darker lower shading
    body_shadow = [(130, 660), (165, 635), (300, 640), (310, 670), (250, 705), (155, 700)]
    c.fill_poly(body_shadow, POT_DARK)
    # rim (mouth) as an ellipse facing right
    c.fill_ellipse(320, 615, 38, 70, POT_RIM)
    c.fill_ellipse(312, 615, 28, 58, POT_INNER)
    # inner soil visible at mouth
    c.fill_ellipse(318, 625, 20, 45, SOIL_DARK)
    # rim lip highlight
    c.fill_ellipse(332, 600, 10, 40, POT_RIM)

    # pot base/foot on left
    c.fill_ellipse(140, 645, 28, 40, POT_DARK)
    c.fill_ellipse(145, 645, 20, 32, POT)

    # decorative band on pot
    band = [(175, 575), (265, 555), (300, 585), (295, 605), (255, 585), (175, 600)]
    c.fill_poly(band, (214, 132, 90))

    # Broken? no - harmless. Just tipped.
    # A small plant fallen out
    draw_plant(c)


def draw_plant(c: Canvas):
    # Stem lying on the soil/floor
    c.stroke_thick_line(310, 640, 430, 590, 8, PLANT_GREEN_DARK)
    c.stroke_thick_line(430, 590, 500, 560, 7, PLANT_GREEN)
    c.stroke_thick_line(360, 620, 410, 560, 6, PLANT_GREEN)
    # Leaves
    c.fill_ellipse(500, 545, 34, 18, PLANT_GREEN)
    c.fill_ellipse(505, 540, 28, 14, PLANT_GREEN_DARK)
    c.fill_ellipse(420, 550, 30, 16, PLANT_GREEN_DARK)
    c.fill_ellipse(415, 546, 24, 12, PLANT_GREEN)
    c.fill_ellipse(455, 575, 26, 14, PLANT_GREEN)
    c.fill_ellipse(360, 600, 24, 14, PLANT_GREEN_DARK)
    # a droopy flower
    c.fill_ellipse(530, 545, 16, 14, PLANT_YELLOW)
    c.fill_ellipse(530, 545, 10, 9, (240, 210, 120))
    c.fill_circle(530, 545, 5, (180, 120, 60))
    # little fallen leaf near pot mouth
    c.fill_ellipse(340, 600, 18, 10, PLANT_GREEN)


def draw_paw_trail(c: Canvas):
    # Unbroken trail of distinct pawprints leading from the spilled soil mound
    # straight to the cat's front paws. Bold, dark, unmistakable.
    # This is the single visual clue that solves the "crime".
    prints = [
        # emerging right out of the spilled soil mound
        (350, 700, 32, 8),
        (392, 724, 32, 2),
        (434, 708, 31, -10),
        (474, 732, 31, 0),
        (514, 714, 30, -10),
        (552, 732, 29, -2),
        (588, 718, 28, -10),
        # steps right up to the cat's tucked front paws (cat sits at x~660, paws around y~692)
        (618, 728, 27, -4),
        (642, 712, 26, -8),
    ]
    # dusty connector on the floor reinforces an unbroken trail (prints remain the stars)
    # connect from inside the spilled soil mound to the first print, and from last print to the paws
    trail_points = [(322, 688)] + [(p[0], p[1]) for p in prints] + [(648, 704)]
    for i in range(len(trail_points) - 1):
        x0, y0 = trail_points[i]
        x1, y1 = trail_points[i + 1]
        c.stroke_thick_line(x0, y0, x1, y1, 12, (176, 142, 106))
        c.stroke_thick_line(x0, y0, x1, y1, 7, (160, 124, 90))
    # soften the start where it emerges from the soil mound
    c.fill_ellipse(330, 692, 28, 18, (150, 116, 82))
    c.fill_ellipse(346, 698, 24, 15, (140, 104, 72))
    c.fill_ellipse(318, 686, 20, 13, (146, 110, 76))
    # draw prints on top (bold, high contrast)
    for (px, py, size, ang) in prints:
        # soft shadow for contrast on the floor
        draw_pawprint(c, px + 2, py + 3, size * 1.06, ang, (136, 108, 78))
        draw_pawprint(c, px, py, size, ang, PAW, PAW_DARK)


def draw_cat(c: Canvas):
    # Seated cat, centered-right, facing viewer. Symmetrical, composed.
    # Positioning
    cx = 660
    body_top = 360
    body_bottom = 700

    # Tail curled around the front (prim, composed) - draw behind body on one side then wrap
    draw_tail(c, cx, body_bottom)

    # Body (upright seated pear/egg)
    c.fill_ellipse(cx, 560, 118, 155, CAT)
    # lighter belly/chest
    c.fill_ellipse(cx, 585, 72, 120, CAT_LIGHT)
    c.fill_ellipse(cx, 595, 58, 100, (150, 152, 168))

    # Front paws tucked neatly and symmetrically together at bottom front
    paw_y = 692
    paw_dx = 34
    for side in (-1, 1):
        px = cx + side * paw_dx
        c.fill_ellipse(px, paw_y, 36, 24, (88, 90, 106))
        c.fill_ellipse(px, paw_y + 4, 32, 18, (110, 112, 128))
        # little toe separators on paws
        for d in (-12, 0, 12):
            c.stroke_thick_line(px + d, paw_y + 10, px + d, paw_y + 22, 2, (90, 92, 108))

    # tiny soil smudge on one paw (garnish clue tying cat to the trail)
    c.fill_ellipse(cx - 38, 702, 9, 5, SOIL_DARK)
    c.fill_ellipse(cx - 36, 700, 6, 4, SOIL)

    # Head
    head_cx = cx
    head_cy = 395
    c.fill_ellipse(head_cx, head_cy, 110, 100, CAT)
    # cheek fluff
    c.fill_ellipse(head_cx - 78, head_cy + 35, 34, 28, CAT)
    c.fill_ellipse(head_cx + 78, head_cy + 35, 34, 28, CAT)

    # Ears
    # left ear
    ear_l = [(head_cx - 95, head_cy - 20), (head_cx - 65, head_cy - 130), (head_cx - 15, head_cy - 55)]
    c.fill_poly(ear_l, CAT)
    ear_l_inner = [(head_cx - 82, head_cy - 25), (head_cx - 62, head_cy - 105), (head_cx - 30, head_cy - 55)]
    c.fill_poly(ear_l_inner, CAT_INNER_EAR)
    # right ear
    ear_r = [(head_cx + 95, head_cy - 20), (head_cx + 65, head_cy - 130), (head_cx + 15, head_cy - 55)]
    c.fill_poly(ear_r, CAT)
    ear_r_inner = [(head_cx + 82, head_cy - 25), (head_cx + 62, head_cy - 105), (head_cx + 30, head_cy - 55)]
    c.fill_poly(ear_r_inner, CAT_INNER_EAR)

    # Face markings / lighter muzzle area
    c.fill_ellipse(head_cx, head_cy + 28, 62, 48, (98, 100, 118))

    # Eyes - HUGE, wide, innocent (big circles with large pupils)
    eye_y = head_cy - 5
    eye_dx = 44
    # white of eyes
    c.fill_ellipse(head_cx - eye_dx, eye_y, 32, 34, WHITE)
    c.fill_ellipse(head_cx + eye_dx, eye_y, 32, 34, WHITE)
    # pupils (large, round, looking slightly up/at viewer = innocent)
    c.fill_ellipse(head_cx - eye_dx, eye_y + 2, 18, 20, PUPIL)
    c.fill_ellipse(head_cx + eye_dx, eye_y + 2, 18, 20, PUPIL)
    # eye shine
    c.fill_circle(head_cx - eye_dx - 7, eye_y - 7, 6, EYE_HIGHLIGHT)
    c.fill_circle(head_cx + eye_dx - 7, eye_y - 7, 6, EYE_HIGHLIGHT)
    c.fill_circle(head_cx - eye_dx + 8, eye_y + 8, 3, EYE_HIGHLIGHT)
    c.fill_circle(head_cx + eye_dx + 8, eye_y + 8, 3, EYE_HIGHLIGHT)

    # upper eyelids (calm, slightly lowered = composed/serene)
    c.fill_ellipse(head_cx - eye_dx, eye_y - 26, 34, 14, CAT)
    c.fill_ellipse(head_cx + eye_dx, eye_y - 26, 34, 14, CAT)
    # little eyelid line suggestion
    c.stroke_thick_line(head_cx - eye_dx - 30, eye_y - 18, head_cx - eye_dx + 30, eye_y - 18, 3, (60, 62, 76))
    c.stroke_thick_line(head_cx + eye_dx - 30, eye_y - 18, head_cx + eye_dx + 30, eye_y - 18, 3, (60, 62, 76))

    # Nose
    nose = [(head_cx - 10, head_cy + 28), (head_cx + 10, head_cy + 28), (head_cx, head_cy + 40)]
    c.fill_poly(nose, CAT_NOSE)

    # Mouth - small, closed, calm (tiny 'w' but subtle/prim)
    c.stroke_thick_line(head_cx, head_cy + 40, head_cx - 10, head_cy + 50, 2.5, (70, 68, 72))
    c.stroke_thick_line(head_cx, head_cy + 40, head_cx + 10, head_cy + 50, 2.5, (70, 68, 72))

    # Whiskers
    for side in (-1, 1):
        sx = head_cx + side * 28
        for dy, ang in [(-6, -10), (4, 0), (14, 10)]:
            ey = head_cy + 34 + dy
            ex = sx + side * 85
            eyy = ey + ang
            c.stroke_thick_line(sx, ey, ex, eyy, 2, (220, 220, 225))

    # Eyebrows - neutral and prim (calm/blameless, not worried)
    c.stroke_thick_line(head_cx - eye_dx - 16, eye_y - 46, head_cx - eye_dx + 16, eye_y - 48, 2.5, (88, 90, 104))
    c.stroke_thick_line(head_cx + eye_dx + 16, eye_y - 46, head_cx + eye_dx - 16, eye_y - 48, 2.5, (88, 90, 104))

    # Garnish clue 1: one tiny soil crumb on a whisker
    crumb_x = head_cx + 28 + 55
    crumb_y = head_cy + 34 + 4 + 3
    c.fill_circle(crumb_x, crumb_y, 5, SOIL_DARK)
    c.fill_circle(crumb_x - 1, crumb_y - 1, 3, SOIL)

    # Garnish clue 2: little leaf stuck on head
    leaf_cx = head_cx + 52
    leaf_cy = head_cy - 92
    c.fill_ellipse(leaf_cx, leaf_cy, 16, 9, PLANT_GREEN)
    c.fill_ellipse(leaf_cx + 2, leaf_cy - 1, 12, 7, PLANT_GREEN_DARK)
    c.stroke_thick_line(leaf_cx - 14, leaf_cy + 2, leaf_cx + 14, leaf_cy - 2, 2, PLANT_GREEN_DARK)

    # A tiny bit of soil on chest (very subtle)
    c.fill_circle(cx - 30, 620, 4, (100, 72, 50))
    c.fill_circle(cx + 18, 640, 3, (100, 72, 50))


def draw_tail(c: Canvas, cx, body_bottom):
    # Prim curled tail wrapped around the cat's front paws (kept right/low so it doesn't hide paw trail)
    pts = [
        (cx + 118, 610),
        (cx + 150, 645),
        (cx + 154, 690),
        (cx + 132, 726),
        (cx + 98, 736),
        (cx + 70, 728),
        (cx + 56, 714),
    ]
    # draw thick tail
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        c.stroke_thick_line(x0, y0, x1, y1, 24, CAT)
    # inner lighter stripe
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        c.stroke_thick_line(x0, y0 + 2, x1, y1 + 2, 12, CAT_LIGHT)
    # tail tip rounded, tucked near paws
    c.fill_circle(pts[-1][0], pts[-1][1], 13, CAT)
    c.fill_circle(pts[-1][0] + 1, pts[-1][1] + 1, 8, CAT_LIGHT)


def write_png_rgb(path: str, width: int, height: int, rgb: bytes) -> None:
    """Write a simple RGB PNG (no alpha) using stdlib only."""
    assert len(rgb) == width * height * 3

    def chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type)
        crc = zlib.crc32(data, crc) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    # Raw scanlines with filter type 0
    row_bytes = width * 3
    raw = bytearray((row_bytes + 1) * height)
    for y in range(height):
        raw[y * (row_bytes + 1)] = 0  # filter type 0
        start = y * (row_bytes + 1) + 1
        raw[start:start + row_bytes] = rgb[y * row_bytes:(y + 1) * row_bytes]

    compressor = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=15, memLevel=8, strategy=zlib.Z_DEFAULT_STRATEGY)
    compressed = compressor.compress(bytes(raw)) + compressor.flush()

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)  # 8-bit RGB
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", compressed))
        f.write(chunk(b"IEND", b""))


def main() -> None:
    out_dir = os.environ.get("OUT_DIR", "/output")
    out_path = Path(out_dir) / "entry.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    canvas = Canvas(W, H, WALL)
    draw_scene(canvas)

    # Final safety: ensure no stray pixels outside? (we clamp all draws)
    write_png_rgb(str(out_path), W, H, bytes(canvas.px))

    # Print the output path at the end
    print(str(out_path.resolve()))


if __name__ == "__main__":
    main()
