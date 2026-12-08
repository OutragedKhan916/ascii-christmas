"""
Mei Mei ASCII Christmas reel (9:16, Instagram size)
-----------------------------------------------
Top half : Mei Mei in coloured ASCII.
           A comet flies in and traces her outline, she fills in, the room
           (window + snow + Christmas tree) appears,
           a Santa hat drops on her, she says "mew!", hearts float up,
           her paw rises and waves, a gift pops in, and the message
           writes itself in sparkles. Ends on a little end card.
Bottom   : this very file scrolling past, like a live coding view.

Music    : put your song next to this file named  song.mp3  (or .ogg / .wav).
           Set SONG_START below to start at the chorus.

Install  : pip install -r requirements.txt
Run      : python mei_mei.py            plays in a window (R = replay, Q/Esc = quit)
           python mei_mei.py --save     writes mei_mei.mp4 (with the song if found)
"""
import io
import keyword
import math
import os
import subprocess
import sys
import time
import tokenize

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ======================================================================= settings
HERE = os.path.dirname(os.path.abspath(__file__))
PHOTO = os.path.join(HERE, "mei.png")
LOGO_FILE = os.path.join(HERE, "logo.png")   # club logo (transparent round PNG)
SONG = next((os.path.join(HERE, f) for f in ("song.mp3", "song.ogg", "song.wav", "song.m4a")
             if os.path.exists(os.path.join(HERE, f))), None)
SONG_START = 0.0                    # seconds into the song to start from (e.g. the chorus)
SAVE = "--save" in sys.argv
OUT_FILE = os.path.join(HERE, "mei_mei.mp4")

MESSAGE = ("Enjoy your", "winter holiday!")
END_TEXT = "with love, Mei Mei"
HANDLE = "@mei.mei"
TEXT_COLOR = (205, 30, 50)          # one colour for all the writing (deep red)

FW, FH = 1080, 1920                 # final frame: 9:16 vertical (Instagram / TikTok / Reels)
W = 1080                            # width of the ASCII scene (top); the code panel goes underneath
FPS = 30
LENGTH = 21.4                      # song: music until ~21.1 s, big final hit at 20.2 s
BEAT = 0.488                        # 123 bpm -> one beat; every cue below lands on the beat grid
CW, CH = 6, 11                      # one ASCII character cell, in pixels
COLS, ROWS = W // CW, 107
TOP_H = ROWS * CH                   # 1177 px tall ASCII scene on top, code underneath
PANEL_W = FW

# timeline (seconds) - cues sit on the song's beat grid (BEAT = 0.488 s)
T_COMET_IN = (1 * BEAT, 2 * BEAT)          # 0.49 - 0.98
T_TRACE = (2 * BEAT, 7 * BEAT)             # 0.98 - 3.42   comet draws her outline
T_FILL = (7 * BEAT, 10 * BEAT)             # 3.42 - 4.88   she fills in
T_ROOM = (9 * BEAT, 12 * BEAT)             # 4.39 - 5.86   room + tree appear
T_HAT = (12 * BEAT, 13 * BEAT)             # 5.86 - 6.34   hat drops, lands on the beat
T_MEW = (15 * BEAT, 19 * BEAT)             # 7.32 - 9.27
T_HEARTS = 16 * BEAT
T_PAW = (17 * BEAT, 19 * BEAT)             # 8.30 - 9.27
T_GIFT = (19 * BEAT, 20 * BEAT)            # 9.27 - 9.76   present pops in while she waves
T_BOX_OPEN = (20 * BEAT, 21 * BEAT)        # 9.76 - 10.25  lid flips open
T_LOGO_UP = (21 * BEAT, 24 * BEAT)         # 10.25 - 11.71 club logo floats up out of the box
T_LOGO_DOWN = (24 * BEAT, 26 * BEAT)       # 11.71 - 12.69 ...and back down inside
T_BOX_CLOSE = (26 * BEAT, 27 * BEAT)       # 12.69 - 13.18 lid closes
T_TEXT = (21 * BEAT, 26 * BEAT)            # 10.25 - 12.69 message writes itself
T_MSG_OUT = (32 * BEAT, 33 * BEAT)         # 15.6 - 16.1   message fades
T_END = (33 * BEAT, 37 * BEAT)             # 16.1 - 18.1   "with love" writes itself
T_BURST = 20.2                             # the song's big final hit -> sparkle burst
T_FADE = (21.0, 21.4)                      # everything fades with the last note


# ======================================================================= helpers
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, a, b):
    return clamp((t - a) / (b - a))


def smooth(x):
    return x * x * (3 - 2 * x)


def back_out(x, s=1.7):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def _font(paths, size):
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def mono(size):
    return _font(["consolab.ttf", "consola.ttf", "courbd.ttf",
                  "/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Monaco.ttf",
                  "DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"], size)


def script(size):
    return _font(["segoescb.ttf", "BRUSHSCI.TTF", "Gabriola.ttf",
                  "/System/Library/Fonts/Supplemental/Apple Chancery.ttf",
                  "/System/Library/Fonts/Supplemental/Snell Roundhand.ttc",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf"], size)


def sans(size):
    return _font(["seguibl.ttf", "arialbd.ttf",
                  "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
                  "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
                  "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"], size)


def bezier(p0, p1, p2, p3, n=30):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def heart_pts(cx, cy, size):
    a = np.linspace(0, 2 * np.pi, 40)
    x = 16 * np.sin(a) ** 3
    y = -(13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a))
    return [(cx + px * size / 32, cy + py * size / 32) for px, py in zip(x, y)]


# ======================================================================= glyphs
RAMP = " .'`,:;-~^\"=+!i|*?ltfjrxnvczuJCLYUXZO0Qmwqpdbkhao#MW&8%B@"
_gf = mono(10)
ATLAS = np.zeros((95, CH, CW), np.float32)            # printable ASCII 32..126
for code in range(32, 127):
    g = Image.new("L", (CW, CH))
    ImageDraw.Draw(g).text((0, -1), chr(code), font=_gf, fill=255)
    ATLAS[code - 32] = np.asarray(g, np.float32) / 255
RAMP_IDX = np.array([ord(c) - 32 for c in RAMP])


def gi(ch):
    return ord(ch) - 32


rng = np.random.default_rng(7)
NOISE_CAT = rng.random((ROWS, COLS))
NOISE_ROOM = rng.random((ROWS, COLS))
NOISE_CHAR = rng.integers(0, 1000, (ROWS, COLS))
NOISE_PHASE = rng.uniform(0, 6.3, (ROWS, COLS))


# ======================================================================= the photo
if not os.path.exists(PHOTO):
    sys.exit("Can't find mei.png - put the photo next to this script.")
src = np.asarray(Image.open(PHOTO).convert("RGB"))
src = (np.clip((src.astype(np.float32) - 35) / (225 - 35), 0, 1) ** 1.1 * 255).astype(np.uint8)
sh, sw = src.shape[:2]
fx, fy = sw / 405, sh / 537                              # points below are for the 405x537 photo

paw_mask = np.zeros((sh, sw), np.uint8)
cv2.ellipse(paw_mask, (int(197 * fx), int(388 * fy)), (int(92 * fx), int(86 * fy)), 0, 0, 360, 255, -1)
cv2.rectangle(paw_mask, (int(122 * fx), int(388 * fy)), (int(282 * fx), sh), 255, -1)
NO_PAW = cv2.inpaint(src, cv2.dilate(paw_mask, np.ones((9, 9), np.uint8)), 25, cv2.INPAINT_TELEA).astype(np.float32)
PAW_A = cv2.GaussianBlur(paw_mask, (0, 0), 4).astype(np.float32) / 255
SRC_F = src.astype(np.float32)

_yy, _xx = np.mgrid[0:sh, 0:sw]
_d = ((_xx - sw * 0.506) / (sw * 0.50)) ** 2 + ((_yy - sh * 0.58) / (sh * 0.60)) ** 2
CAT_ALPHA = np.clip(1.3 - _d * 0.8, 0, 1) ** 1.4

PH = 780
S = PH / sh
PW = int(sw * S)
PX, PY = (W - PW) // 2, TOP_H - PH - 20


def to_scene(x, y):
    """photo coords (405x537 reference) -> scene pixels"""
    return PX + x * fx * S, PY + y * fy * S


# ======================================================================= the club logo
LOGO = Image.open(LOGO_FILE).convert("RGBA") if os.path.exists(LOGO_FILE) else None


# ======================================================================= the room
WIN = (50, 150, 330, 600)                                 # window x0, y0, x1, y1
TREE_X, TREE_TOP, TREE_BASE, TREE_HW = 930, 440, 1060, 140
FLOOR_Y = 1060


def build_room():
    y = np.linspace(0, 1, TOP_H)[:, None, None]
    room = (np.array([22, 18, 34]) * (1 - y) + np.array([46, 30, 30]) * y) * np.ones((1, W, 1))
    im = Image.fromarray(room.astype(np.uint8))
    d = ImageDraw.Draw(im)
    # window: night sky, moon, frame
    x0, y0, x1, y1 = WIN
    for i in range(y1 - y0):
        k = i / (y1 - y0)
        d.line([(x0, y0 + i), (x1, y0 + i)], fill=(int(14 + 20 * k), int(26 + 26 * k), int(60 + 40 * k)))
    d.ellipse([245, 190, 295, 240], fill=(235, 235, 210))
    d.rectangle([x0, y0, x1, y1], outline=(95, 70, 55), width=18)
    d.line([((x0 + x1) // 2, y0), ((x0 + x1) // 2, y1)], fill=(95, 70, 55), width=12)
    d.line([(x0, (y0 + y1) // 2), (x1, (y0 + y1) // 2)], fill=(95, 70, 55), width=12)
    d.rectangle([x0 - 25, y1, x1 + 25, y1 + 22], fill=(120, 90, 70))
    # floor
    d.rectangle([0, FLOOR_Y, W, TOP_H], fill=(70, 45, 32))
    for k in range(0, W, 140):
        d.line([(k, FLOOR_Y), (k - 60, TOP_H)], fill=(50, 32, 24), width=4)
    # tree: five overlapping tiers with scalloped skirts, drawn bottom-up
    d.rectangle([TREE_X - 24, TREE_BASE - 60, TREE_X + 24, FLOOR_Y + 40], fill=(95, 58, 36))
    ht, tiers = TREE_BASE - TREE_TOP, 5
    ornaments = []
    for i in reversed(range(tiers)):
        apex = TREE_TOP + 20 + i * 0.15 * ht
        bot = apex + 0.34 * ht
        hw = TREE_HW * (0.42 + 0.58 * (i + 1) / tiers)
        bumps = i + 3
        u = np.linspace(0, 1, 80)
        skirt = [(TREE_X - hw + 2 * hw * k, bot - 6 + 16 * abs(math.sin(k * bumps * math.pi))) for k in u]
        d.polygon([(TREE_X, apex)] + skirt, fill=(24, 105 + i * 6, 50))
        d.polygon([(TREE_X - 6, apex + 14)] + [(x * 0.82 + TREE_X * 0.18 - 10, y - 12) for x, y in skirt[:len(skirt) // 2]],
                  fill=(40, 140 + i * 5, 72))
        d.line(skirt, fill=(8, 40, 20), width=10)
        for k in range(bumps):
            ox = TREE_X - hw + 2 * hw * (k + 0.5) / bumps
            if abs(ox - TREE_X) < hw * 0.85:
                ornaments.append((ox, bot + 6, (i + k) % 3))
    for ox, oy, ci in ornaments:
        d.ellipse([ox - 11, oy - 11, ox + 11, oy + 11], fill=[(210, 40, 50), (235, 185, 60), (90, 140, 235)][ci])
        d.ellipse([ox - 5, oy - 7, ox - 1, oy - 3], fill=(255, 255, 255))
    # star
    pts = []
    for k in range(10):
        rr = 36 if k % 2 == 0 else 15
        a = k * math.pi / 5 - math.pi / 2
        pts.append((TREE_X + math.cos(a) * rr, TREE_TOP + 8 + math.sin(a) * rr))
    d.polygon(pts, fill=(255, 215, 90))
    return np.asarray(im, np.float32)


ROOM = build_room()
ROOM_CELLS = cv2.resize(ROOM, (COLS, ROWS), interpolation=cv2.INTER_AREA) * 0.8

_r = np.random.default_rng(5)
TREE_LIGHTS = []
for _ in range(40):
    yy = _r.uniform(TREE_TOP + 70, TREE_BASE - 70)
    span = TREE_HW * (yy - TREE_TOP) / (TREE_BASE - TREE_TOP) * 0.75
    TREE_LIGHTS.append((int((TREE_X + _r.uniform(-span, span)) / CW), int(yy / CH), _r.uniform(0, 6.3)))
BULB_COLORS = [(255, 70, 70), (90, 255, 120), (255, 210, 80), (90, 170, 255), (255, 120, 220)]

FLAKES = np.column_stack([_r.uniform(WIN[0] / CW + 3, WIN[2] / CW - 3, 70), _r.uniform(0, ROWS, 70),
                          _r.uniform(3, 8, 70), _r.uniform(0, 6.3, 70), _r.integers(0, 2, 70)])


BURST = list(zip(_r.uniform(0, 2 * math.pi, 220), _r.uniform(12, 55, 220)))


# ======================================================================= comet path (her outline)
OUTLINE = [(45, 537), (50, 440), (60, 350), (75, 280), (80, 230), (70, 170), (66, 110), (72, 60),
           (90, 25), (125, 42), (160, 58), (205, 52), (250, 55), (282, 38), (315, 22), (334, 60),
           (334, 120), (326, 180), (332, 240), (346, 300), (356, 380), (366, 460), (372, 537)]
_pts = np.array([to_scene(x, y) for x, y in OUTLINE])
_seg = np.r_[0, np.cumsum(np.hypot(*np.diff(_pts, axis=0).T))]
_s = np.linspace(0, _seg[-1], 900)
PATH = np.column_stack([np.interp(_s, _seg, _pts[:, 0]), np.interp(_s, _seg, _pts[:, 1])])
INTRO = bezier((60, 40), (420, 120), (120, 700), tuple(PATH[0]), 120)


# ======================================================================= message masks
def text_cells(lines, size, top, gap):
    f = script(size)
    m = Image.new("L", (W, TOP_H))
    d = ImageDraw.Draw(m)
    order = np.full((ROWS, COLS), np.inf)
    full = np.zeros((ROWS, COLS), bool)
    for li, line in enumerate(lines):
        while d.textlength(line, font=f) > W - 60:
            f = script(f.size - 4)
        lw = d.textlength(line, font=f)
        x0 = (W - lw) / 2
        one = Image.new("L", (W, TOP_H))
        ImageDraw.Draw(one).text((x0, top + li * gap), line, font=f, fill=255)
        cells = cv2.resize(np.asarray(one, np.float32), (COLS, ROWS), interpolation=cv2.INTER_AREA) > 60
        xs = (np.arange(COLS) * CW - x0) / lw
        order = np.where(cells, li + np.clip(xs, 0, 1)[None, :], order)
        full |= cells
    return full, order / len(lines)


MSG_CELLS, MSG_ORDER = text_cells(MESSAGE, 92, 40, 106)


def text_image(lines, size, top, gap):
    """crisp lettering (alpha) + per-pixel 'write order' so it can be revealed left to right"""
    f = script(size)
    alpha = np.zeros((TOP_H, W), np.float32)
    order = np.full((TOP_H, W), np.inf, np.float32)
    for li, line in enumerate(lines):
        m = Image.new("L", (W, TOP_H))
        d = ImageDraw.Draw(m)
        while d.textlength(line, font=f) > W - 60:
            f = script(f.size - 4)
        lw = d.textlength(line, font=f)
        x0 = (W - lw) / 2
        d.text((x0, top + li * gap), line, font=f, fill=255)
        a = np.asarray(m, np.float32) / 255
        xs = np.clip((np.arange(W) - x0) / lw, 0, 1)
        order = np.where(a > 0, (li + xs[None, :]) / len(lines), order)
        alpha = np.maximum(alpha, a)
    shadow = cv2.GaussianBlur(cv2.dilate(alpha, np.ones((9, 9), np.uint8)), (0, 0), 3)
    return alpha, shadow, order


MSG_A, MSG_SH, MSG_PX = text_image(MESSAGE, 92, 40, 106)
END_CELLS, END_ORDER = text_cells((END_TEXT,), 96, 60, 0)
END_A, END_SH, END_PX = text_image((END_TEXT,), 96, 60, 0)


MEW_POS = (870, 290)


def draw_mew(top, t):
    """crisp 'mew!' lettering on top of the ASCII bubble so it stays readable"""
    if not T_MEW[0] + 0.1 < t < T_MEW[1]:
        return top
    k = back_out(prog(t, T_MEW[0], T_MEW[0] + 0.25))
    im = Image.new("L", (W, TOP_H))
    ImageDraw.Draw(im).text((MEW_POS[0], MEW_POS[1] - 14 + math.sin(t * 9) * 5), "mew!", font=sans(int(130 * k)),
                            fill=255, anchor="mm")
    a = (np.asarray(im, np.float32) / 255)[..., None]
    top[:] = top * (1 - a) + np.array((170, 15, 50), np.float32) * a
    return top


def draw_lettering(top, t):
    fade = 1 - prog(t, *T_FADE)
    msg_k = (1 - prog(t, *T_MSG_OUT)) * fade
    for a, shd, order, (t0, t1), k in ((MSG_A, MSG_SH, MSG_PX, T_TEXT, msg_k), (END_A, END_SH, END_PX, T_END, fade)):
        if t > t0 and k > 0:
            vis = (order <= prog(t, t0, t1)).astype(np.float32)
            vis = cv2.dilate(vis, np.ones((1, 9), np.uint8))          # soft pen edge
            sh = (shd * vis * k)[..., None]
            al = (a * vis * k)[..., None]
            glow = 0.9 + 0.1 * math.sin(t * 4)
            top *= 1 - sh * 0.85                                          # dark backing for contrast
            top[:] = top * (1 - al) + np.array(TEXT_COLOR, np.float32) * glow * al
    return top


# ======================================================================= per-frame layers
def cat_layer(t):
    p = prog(t, *T_PAW)
    drop = 330 * fy * (1 - back_out(p)) if p < 1 else 0
    wave = math.sin((t - T_PAW[1]) * 8) * 7 if t > T_PAW[1] else 0
    M = cv2.getRotationMatrix2D((200 * fx, 520 * fy), wave, 1.0)
    M[1, 2] += drop
    paw = cv2.warpAffine(SRC_F, M, (sw, sh))
    a = cv2.warpAffine(PAW_A, M, (sw, sh))[..., None]
    img = NO_PAW * (1 - a) + paw * a
    rgb = np.zeros((TOP_H, W, 3), np.float32)
    alpha = np.zeros((TOP_H, W), np.float32)
    rgb[PY:PY + PH, PX:PX + PW] = cv2.resize(img * CAT_ALPHA[..., None], (PW, PH), interpolation=cv2.INTER_AREA)
    alpha[PY:PY + PH, PX:PX + PW] = cv2.resize(CAT_ALPHA, (PW, PH), interpolation=cv2.INTER_AREA)
    return (cv2.resize(rgb, (COLS, ROWS), interpolation=cv2.INTER_AREA),
            cv2.resize(alpha, (COLS, ROWS), interpolation=cv2.INTER_AREA)[..., None])


def overlay_layer(t):
    """hat, hearts and gift, drawn in pixels then turned into ASCII with everything else"""
    if t < T_HAT[0]:
        return None
    im = Image.new("RGBA", (W, TOP_H))
    d = ImageDraw.Draw(im)
    # --- Santa hat
    if t < T_HAT[1]:
        p = prog(t, *T_HAT) ** 2
        yoff, rot = -800 * (1 - p), 0.3 * (1 - p)
    else:
        dt = t - T_HAT[1]
        dec = math.exp(-dt * 5.5)
        yoff, rot = -abs(math.sin(dt * 14)) * 40 * dec, math.sin(dt * 11) * 0.12 * dec
    cx, cy = to_scene(207, 70)
    sc, ang = 1.0, -0.14 + rot
    c, s = math.cos(ang), math.sin(ang)
    flop = math.sin(t * 3) * 6

    def tf(pts):
        return [(cx + (x * c - y * s) * sc, cy + yoff + (x * s + y * c) * sc) for x, y in pts]

    cone = np.vstack([bezier((-112, 0), (-90, -120), (10, -200), (120 + flop, -150)),
                      bezier((120 + flop, -150), (70, -120), (90, -60), (112, 0))])
    d.polygon(tf(cone), fill=(235, 30, 45, 255))
    d.line(tf(bezier((-40, -10), (-20, -90), (30, -140), (90, -150))), fill=(160, 12, 25, 255), width=14)
    d.polygon(tf([(-138, -26), (138, -26), (138, 32), (-138, 32)]), fill=(255, 255, 255, 255))
    for x, y in tf([(-138, 3), (138, 3)]):
        d.ellipse([x - 29, y - 29, x + 29, y + 29], fill=(255, 255, 255, 255))
    (px, py), = tf([(125 + flop, -150)])
    d.ellipse([px - 36, py - 36, px + 36, py + 36], fill=(255, 255, 255, 255))
    # --- hearts floating up
    hx, hy = to_scene(300, 95)
    for i in range(7):
        age = t - (T_HEARTS + i * 0.38)
        if 0 < age < 2.4:
            k = 1 - prog(age, 1.6, 2.4)
            x = hx + 60 + math.sin(age * 3 + i) * 30 + (i % 3) * 30
            y = hy - age * 150
            size = (44 + (i % 3) * 12) * min(1, age * 4)
            d.polygon(heart_pts(x, y, size), fill=(int(245 * k), int(110 * k), int(160 * k), int(255 * k)))
    # --- big "mew!" speech bubble (pops in on the beat, wobbles)
    if T_MEW[0] < t < T_MEW[1]:
        k = back_out(prog(t, T_MEW[0], T_MEW[0] + 0.25))
        bx, by = MEW_POS[0], MEW_POS[1] + math.sin(t * 9) * 5
        w, h = 340 * k, 200 * k
        d.polygon([(bx - 100 * k, by + h / 2 - 10), (bx - 170 * k, by + h / 2 + 100 * k), (bx - 30 * k, by + h / 2 - 10)],
                  fill=(255, 255, 255, 255))
        d.rounded_rectangle([bx - w / 2, by - h / 2, bx + w / 2, by + h / 2], radius=int(70 * k), fill=(255, 255, 255, 255))
    # --- gift box: pops in, lid opens, club logo floats up and back down, lid closes
    g = prog(t, *T_GIFT)
    if g > 0:
        k = back_out(g)
        bx, by, bw, bh = 190, FLOOR_Y + 30, 190 * k, 140 * k
        o = smooth(prog(t, *T_BOX_OPEN)) - smooth(prog(t, *T_BOX_CLOSE))     # 0 closed .. 1 open
        # logo (drawn first, so the front of the box hides it while it is still inside)
        up = smooth(prog(t, *T_LOGO_UP)) - smooth(prog(t, *T_LOGO_DOWN))
        if LOGO is not None and t > T_LOGO_UP[0] - 0.3 and t < T_LOGO_DOWN[1] + 0.3:
            y_in = by - bh * 0.45
            size = int(120 + 150 * up)
            ly = y_in + (by - bh - 230 - y_in) * up
            spr = LOGO.resize((size, size), Image.LANCZOS).rotate(math.sin(t * 5) * 7 * up, resample=Image.BICUBIC)
            im.paste(spr, (int(bx - size / 2), int(ly - size / 2)), spr)
        # box body
        d.rectangle([bx - bw / 2, by - bh, bx + bw / 2, by], fill=(210, 35, 50, 255))
        d.rectangle([bx - 13 * k, by - bh, bx + 13 * k, by], fill=(255, 210, 80, 255))
        # lid (hinged at its left edge, flips up when open)
        hx_, hy_ = bx - bw / 2 - 9 * k, by - bh + 4 * k
        th = -o * math.radians(115)
        c_, s_ = math.cos(th), math.sin(th)

        def lid(pts):
            return [(hx_ + (x - hx_) * c_ - (y - hy_) * s_, hy_ + (x - hx_) * s_ + (y - hy_) * c_) for x, y in pts]

        def ell(cx_, cy_, rx, ry):
            return [(cx_ + rx * math.cos(a_), cy_ + ry * math.sin(a_)) for a_ in np.linspace(0, 2 * math.pi, 24)]

        lx0, lx1, ly0, ly1 = bx - bw / 2 - 9 * k, bx + bw / 2 + 9 * k, by - bh - 28 * k, by - bh + 4 * k
        d.polygon(lid([(lx0, ly0), (lx1, ly0), (lx1, ly1), (lx0, ly1)]), fill=(232, 48, 62, 255))
        d.polygon(lid([(bx - 13 * k, ly0), (bx + 13 * k, ly0), (bx + 13 * k, ly1), (bx - 13 * k, ly1)]), fill=(255, 210, 80, 255))
        d.polygon(lid(ell(bx - 30 * k, ly0 - 20 * k, 30 * k, 20 * k)), fill=(255, 210, 80, 255))
        d.polygon(lid(ell(bx + 30 * k, ly0 - 20 * k, 30 * k, 20 * k)), fill=(255, 210, 80, 255))
        d.polygon(lid(ell(bx, ly0 - 8 * k, 11 * k, 11 * k)), fill=(230, 170, 50, 255))
    a = np.asarray(im, np.float32)
    rgb = cv2.resize(a[..., :3], (COLS, ROWS), interpolation=cv2.INTER_AREA)
    al = cv2.resize(a[..., 3] / 255, (COLS, ROWS), interpolation=cv2.INTER_AREA)[..., None]
    return rgb, al


def put(idx, col, c, r, ch, color):
    if 0 <= r < ROWS and 0 <= c < COLS:
        idx[r, c] = gi(ch)
        col[r, c] = color


def put_text(idx, col, c, r, text, color):
    for i, ch in enumerate(text):
        if ch != "\0":
            put(idx, col, c + i, r, ch, color)


# ======================================================================= the ASCII frame
def ascii_frame(t):
    cat, cat_a = cat_layer(t)
    fill = prog(t, *T_FILL)
    room_p = prog(t, *T_ROOM)
    cat_vis = (NOISE_CAT < fill)[..., None]
    room_vis = (NOISE_ROOM < room_p)[..., None]
    cells = ROOM_CELLS * room_vis * (1 - cat_a) + cat * 1.2 * cat_vis
    ov = overlay_layer(t)
    if ov is not None:
        cells = cells * (1 - ov[1]) + ov[0]

    lum = cells @ np.array([0.299, 0.587, 0.114], np.float32)
    idx = RAMP_IDX[np.clip(lum / 255 * (len(RAMP) - 1), 0, len(RAMP) - 1).astype(int)].copy()
    col = np.clip(cells * 1.6, 0, 255)

    # --- snow in the window
    if room_p > 0:
        for x, y, sp, ph, kind in FLAKES:
            c = int(x + math.sin(t * 1.3 + ph) * 2)
            r = int((y + sp * t) % ROWS)
            if WIN[1] / CH + 1 < r < WIN[3] / CH - 1 and cat_a[r, c, 0] < 0.4 and NOISE_ROOM[r, c] < room_p:
                put(idx, col, c, r, "*" if kind else ".", (230, 240, 255))

    # --- tree lights + star glow
    if room_p > 0.6:
        for c, r, ph in TREE_LIGHTS:
            b = 0.5 + 0.5 * math.sin(t * 3 + ph)
            colr = BULB_COLORS[int(ph * 10) % len(BULB_COLORS)]
            put(idx, col, c, r, "o" if b > 0.5 else ".", tuple(int(v * (0.4 + 0.6 * b)) for v in colr))
        sc, sr = int(TREE_X / CW), int(TREE_TOP / CH)
        tw = 0.6 + 0.4 * math.sin(t * 5)
        for dr in range(-4, 5):
            for dc in range(-8, 9):
                dist = math.hypot(dc / 2, dr)
                if 2.2 < dist < 4.5 and (dc + dr + int(t * 6)) % 3 == 0:
                    put(idx, col, sc + dc, sr + dr, "+" if dist < 3.3 else ".",
                        tuple(int(v * tw * (1.2 - dist / 4.5)) for v in (255, 220, 120)))

    # --- comet: flies in, then traces her outline
    trail_fade = 1 - prog(t, T_TRACE[1], T_TRACE[1] + 1.0)
    if T_COMET_IN[0] < t and trail_fade > 0:
        if t < T_COMET_IN[1]:
            p = prog(t, *T_COMET_IN)
            pts, head = INTRO, int(p * (len(INTRO) - 1))
            trail = INTRO[max(0, head - 40):head + 1]
        else:
            p = smooth(prog(t, *T_TRACE))
            pts, head = PATH, int(p * (len(PATH) - 1))
            trail = PATH[:head + 1]
        n = len(trail)
        for i, (x, y) in enumerate(trail):
            age = n - 1 - i
            b = (0.7 + 0.3 * math.exp(-age / 35)) * trail_fade
            ch = "*+#*"[(i * 7) % 4] if age > 6 else "@"
            c0, r0 = int(x / CW), int(y / CH)
            put(idx, col, c0, r0, ch, (int(255 * b), int(215 * b), int(130 * b)))
            put(idx, col, c0 + 1, r0, ".", (int(200 * b), int(150 * b), int(80 * b)))
            put(idx, col, c0 - 1, r0, ".", (int(200 * b), int(150 * b), int(80 * b)))
        if t < T_TRACE[1] + 0.2:
            hx, hy = pts[head]
            hc, hr = int(hx / CW), int(hy / CH)
            for dr in range(-3, 4):
                for dc in range(-6, 7):
                    dist = math.hypot(dc / 2, dr)
                    if dist < 3.2:
                        b = 1 - dist / 3.2
                        put(idx, col, hc + dc, hr + dr, "@" if dist < 0.8 else ("*" if dist < 1.8 else "."),
                            (255, int(230 + 25 * b), int(150 + 100 * b)) if dist < 1.8 else (int(255 * b), int(200 * b), int(110 * b)))
            sp = np.random.default_rng(int(t * FPS))
            for _ in range(10):
                j = max(0, head - sp.integers(5, 60))
                sx, sy = pts[j]
                put(idx, col, int(sx / CW + sp.normal(0, 3)), int(sy / CH + sp.normal(0, 1.5)),
                    "*" if sp.random() < 0.5 else "+", (255, 240, 200))

    # --- the message: sparkles at the pen tip and around the written part
    for cells, order, (t0, t1) in ((MSG_CELLS, MSG_ORDER, T_TEXT), (END_CELLS, END_ORDER, T_END)):
        if t0 < t < t1 + 4:
            p = prog(t, t0, t1)
            near = cells & (order <= p) & (order > p - 0.03)
            rs, cs = np.nonzero(near)
            sp = np.random.default_rng(int(t * FPS) + 99)
            for k in sp.choice(len(rs), min(len(rs), 10), replace=False) if len(rs) else []:
                put(idx, col, cs[k] + sp.integers(-2, 3), rs[k] + sp.integers(-2, 3), "*", (255, 200, 200))
            rs, cs = np.nonzero(cells & (order <= p))
            for k in sp.choice(len(rs), min(len(rs), 6), replace=False) if len(rs) else []:
                put(idx, col, cs[k] + sp.integers(-6, 7), rs[k] + sp.integers(-3, 4), "+",
                    tuple(int(v) for v in np.clip(np.array(TEXT_COLOR) * 1.4, 0, 255)))

    # --- the song's final hit: sparkle burst
    if t > T_BURST:
        age = t - T_BURST
        life_all = 1 - prog(age, 0.7, 1.2)
        if life_all > 0:
            for k, (ang, spd) in enumerate(BURST):
                x = COLS / 2 + math.cos(ang) * spd * age * 1.8
                y = ROWS * 0.45 + math.sin(ang) * spd * age + 25 * age * age
                put(idx, col, int(x), int(y), "*+.o"[k % 4], tuple(int(v * life_all) for v in BULB_COLORS[k % 5]))

    # --- fade out, end card
    fade = 1 - prog(t, *T_FADE)
    col *= fade
    glyphs = int((idx != 0).sum())
    out = ATLAS[idx][..., None] * col[:, :, None, None, :]
    return out.transpose(0, 2, 1, 3, 4).reshape(TOP_H, W, 3), glyphs


# ======================================================================= code panel (this file)
STATUS_H, TAB_H = 36, 42
CODE_TOP = TOP_H + STATUS_H + TAB_H
CODE_H = FH - CODE_TOP
LH = 26
CODE_BG = (13, 17, 23)
_cf = mono(19)
_sf = mono(17)


def build_code_image():
    text = open(os.path.abspath(__file__), encoding="utf-8").read()
    lines = text.splitlines()
    img = Image.new("RGB", (PANEL_W, LH * len(lines) + CODE_H), CODE_BG)
    d = ImageDraw.Draw(img)
    cw = _cf.getlength("M")
    x0 = 96
    for i in range(len(lines)):
        d.text((76, i * LH + 3), str(i + 1), font=_cf, fill=(70, 78, 90), anchor="ra")
    colors = {tokenize.STRING: (152, 195, 121), tokenize.COMMENT: (92, 99, 112),
              tokenize.NUMBER: (209, 154, 102), tokenize.OP: (86, 182, 194)}
    prev = ""
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER):
                continue
            if tok.type == tokenize.NAME:
                c = (198, 120, 221) if keyword.iskeyword(tok.string) else \
                    (97, 175, 239) if prev in ("def", "class") else (171, 178, 191)
            else:
                c = colors.get(tok.type, (171, 178, 191))
            (r, ccol) = tok.start
            for j, part in enumerate(tok.string.split("\n")):
                x = x0 + (ccol if j == 0 else 0) * cw
                d.text((x, (r - 1 + j) * LH + 3), part, font=_cf, fill=c)
            prev = tok.string
    except (tokenize.TokenError, IndentationError):
        for i, line in enumerate(lines):
            d.text((x0, i * LH + 3), line, font=_cf, fill=(171, 178, 191))
    return np.asarray(img), len(lines)


CODE_IMG, N_LINES = build_code_image()


def code_panel(frame, t, n, glyphs):
    total = max(0, N_LINES * LH - CODE_H)
    off = int(smooth(prog(t, 0.3, LENGTH - 1)) * total)
    frame[CODE_TOP:] = CODE_IMG[off:off + CODE_H]
    hl = CODE_TOP + CODE_H // 2 - (CODE_H // 2) % LH - (off % LH)
    frame[hl:hl + LH] = np.clip(frame[hl:hl + LH].astype(np.int16) + 18, 0, 255)
    bar = Image.new("RGB", (FW, STATUS_H + TAB_H), (8, 10, 14))
    d = ImageDraw.Draw(bar)
    d.text((14, 9), f"{HANDLE}   frame {n:4d}   glyphs {glyphs:6,d}   t {t:5.2f}s", font=_sf, fill=(120, 128, 140))
    d.rectangle([0, STATUS_H, FW, STATUS_H + TAB_H], fill=(21, 24, 30))
    d.rectangle([0, STATUS_H, 190, STATUS_H + TAB_H], fill=CODE_BG)
    d.text((16, STATUS_H + 11), "mei_mei.py", font=_sf, fill=(200, 205, 215))
    dot = (80, 220, 120) if (t * 2) % 1 < 0.6 else (40, 120, 70)
    d.ellipse([FW - 210, STATUS_H + 15, FW - 198, STATUS_H + 27], fill=dot)
    d.text((FW - 190, STATUS_H + 11), f"running   {FPS} fps", font=_sf, fill=(140, 148, 160))
    frame[TOP_H:CODE_TOP] = np.asarray(bar)


def render(t):
    n = int(t * FPS)
    top, glyphs = ascii_frame(t)
    frame = np.zeros((FH, FW, 3), np.uint8)
    frame[:TOP_H, :W] = np.clip(draw_lettering(draw_mew(top, t), t), 0, 255)
    code_panel(frame, t, n, glyphs)
    return frame


# ======================================================================= save / play
def save_video():
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{FW}x{FH}",
           "-r", str(FPS), "-i", "-"]
    if SONG:
        cmd += ["-ss", str(SONG_START), "-i", SONG, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k",
                "-af", f"afade=t=out:st={T_FADE[0]}:d={LENGTH - T_FADE[0]}", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", OUT_FILE]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(LENGTH * FPS)
    for i in range(total):
        p.stdin.write(render(i / FPS).tobytes())
        print(f"\rrendering {i + 1}/{total}", end="", flush=True)
    p.stdin.close()
    p.wait()
    print(f"\nsaved {OUT_FILE}" + ("" if SONG else "  (no song.mp3 found, so it's silent)"))


def play():
    import pygame
    pygame.init()
    info = pygame.display.Info()
    wh = int(info.current_h * 0.88)
    ww = int(wh * FW / FH)
    screen = pygame.display.set_mode((ww, wh))
    ox = oy = 0
    pygame.display.set_caption("Mei Mei  (R = replay, Q = quit)")
    music = False
    if SONG:
        try:
            pygame.mixer.init()
            pygame.mixer.music.load(SONG)
            music = True
        except pygame.error as e:
            print("couldn't play the song:", e)

    def restart():
        if music:
            pygame.mixer.music.stop()
            pygame.mixer.music.set_volume(1.0)
            try:
                pygame.mixer.music.play(start=SONG_START)
            except pygame.error:
                pygame.mixer.music.play()
        return time.perf_counter(), False

    start, faded = restart()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key in (pygame.K_q, pygame.K_ESCAPE)):
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN and e.key == pygame.K_r:
                start, faded = restart()
        t = time.perf_counter() - start
        if music and not faded and t > T_FADE[0]:
            pygame.mixer.music.fadeout(int((LENGTH - T_FADE[0]) * 1000))
            faded = True
        frame = cv2.resize(render(min(t, LENGTH + 5)), (ww, wh), interpolation=cv2.INTER_AREA)
        screen.blit(pygame.image.frombuffer(frame.tobytes(), (ww, wh), "RGB"), (ox, oy))
        pygame.display.flip()


if __name__ == "__main__":
    if SAVE:
        save_video()
    else:
        play()
