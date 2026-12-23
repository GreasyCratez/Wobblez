"""Wobblez's PEDAL / MORE page as a stomp3d scene (0.2.0): the artwork, the hardware, in the flat page's own positions.
The narrow charcoal pedal and its wide black outboard panel lie side by side on the desk. make_skin.py --scene exports it,
tools/stomp3d/bake.py bakes it into tools/chassis/. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "stomp3d"))
import stomp3d  # noqa: E402
import gc_mark  # noqa: E402
import skin  # noqa: E402

SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
K = stomp3d.K

FACE = (12, 6, 384, 616)
OUT = (418, 6, 852, 616)
COLS = [81, 199, 317]
KNOB = 55
K1Y, K2Y = 55, 181
NAME_DY, WIN_DY = 37.5, 61                 # printed name / value window centres below a knob's centre
WIN_W, OWIN_W, WIN_H = 86, 92, 24        # value windows: pedal width, panel width, height
TITLE_Y = 267                            # Wobble / Shape
TOG_Y = 304
ICON_Y = 341                             # the row of lit choices under the toggles
LEG_DX, ICON_DX = 25, 32                 # pitch of 1 2 4 and of the wave icons
ROW_Y = (ICON_Y + 19.5, ICON_Y + 37)     # (3 6 8) and (S B H)
BOX = (145, 134, 367, 359)               # the shape box
WORD_Y, SUB_Y = 414, 453
LED_Y, CAP_Y = 491, 514
PRE_Y = 538
FS_Y, FS = 566, 78
CRATE_Y, MARK_Y = 581, 604
JACK_Y = (298, 418)
OCOLS = [486, 618]
OT_Y = 38                                # Move / Hidden
OK1, OK2, OK3, OLEV = 103, 240, 377, 513
DIV_X, RX, RW = 682, 708, 536
MODE_Y, MODE_W, MODE_H = 90, 168, 70     # centre of the S / B / H keys
STEP_Y, STEP_H = 206, 46                 # centre of the STEPS display

BODY, BODY_LO = (71, 65, 60), (48, 44, 41)
PANEL, PANEL_LO = (33, 32, 31), (22, 21, 21)
INK = (240, 240, 236)
SOFT = (190, 190, 182)
LIME = (216, 224, 170)
WORD = (230, 237, 244)


def crate(d, cx, cy, s, col):
    """Our record crate: an open slatted box seen from the front, a record peeking out."""
    w, h, r = 26 * s, 16 * s, 9 * s
    top = cy - h / 2
    d.arc([cx - r, top - r, cx + r, top + r], 180, 360, fill=col, width=1.5 * s)
    d.arc([cx - r * .62, top - r * .62, cx + r * .62, top + r * .62], 200, 340, fill=col, width=.8 * s)
    d.pieslice([cx - 2.6 * s, top - 2.6 * s, cx + 2.6 * s, top + 2.6 * s], 180, 360, fill=col)
    d.rounded_rectangle([cx - w / 2, top, cx + w / 2, cy + h / 2], radius=1.6 * s, outline=col, width=1.6 * s)
    for k in (-1, 1):
        d.line([(cx + k * w / 6, top), (cx + k * w / 6, cy + h / 2)], fill=col, width=1.2 * s)
    d.line([(cx - w / 2, cy), (cx + w / 2, cy)], fill=col, width=1.2 * s)


def wave_icon(d, cx, cy, w, h, kind, rising, col, width):
    """Half a wave cycle: a sine S-curve, a ramp or a step, rising (shape A) or falling (shape B)."""
    pts = []
    for k in range(41):
        u = k / 40
        v = u if kind == "tri" else (1 - math.cos(math.pi * u)) / 2
        pts.append((cx - w / 2 + w * u, cy + h / 2 - h * (v if rising else 1 - v)))
    if kind == "square":
        y0, y1 = (cy + h / 2, cy - h / 2) if rising else (cy - h / 2, cy + h / 2)
        pts = [(cx - w / 2, y0), (cx, y0), (cx, y1), (cx + w / 2, y1)]
    d.line(pts, fill=col, width=width)


def build(widgets, wordmark):
    """widgets = make_skin.face_widgets(); wordmark = make_skin.wordmark (letters drawn from geometry)."""
    sc = stomp3d.Scene(
        slabs=[dict(id="face", rect=list(FACE), height=.95, radius=28, color=BODY, color2=BODY_LO, finish="powder", bevel=.075,
                    jacks=[[-1, JACK_Y[0]], [-1, JACK_Y[1]], [1, JACK_Y[0]], [1, JACK_Y[1]]], dips=[[70, 196], [204, 330]]),
               dict(id="out", rect=list(OUT), height=.42, radius=22, color=PANEL, color2=PANEL_LO, finish="satin", bevel=.07)],
        styles={"chrome": dict(shape="spun", height=.25, flutes=54, lip=.86, spin=.85, rough=.32, coat=.4, skirt=(212, 212, 217), skirt_metal=.6,
                               cap_color=(158, 158, 166), cap_metal=1.0)})
    pr = sc.print
    d = pr.d
    # ---- the pedal
    for col, rows in enumerate((("DRIVE (RAMP)", "RATE"), ("VOLUME", "DEPTH"), ("TONE", "SWAY"))):
        for name, ky in zip(rows, (K1Y, K2Y)):
            pr.text((COLS[col], ky + NAME_DY), name, SEMI, 17.5, INK, track=.9 if len(name) > 8 else 1.6)
    d.rounded_rectangle(list(BOX), radius=12, outline=LIME, width=2)
    pr.text((COLS[1], TITLE_Y), "Wobble", MONT, 18, LIME, track=.4, variation="ExtraBold")
    pr.text((COLS[2], TITLE_Y), "Shape", MONT, 18, LIME, track=.4, variation="ExtraBold")
    for y, row in zip(ROW_Y, (("3", "6", "8"), ("S", "B", "H"))):
        for k, t in enumerate(row):                                          # under the lit 1 2 4, column by column
            pr.text((COLS[0] + (k - 1) * LEG_DX, y), t, SEMI, 17.5, INK)
        for sgn, t in ((-1, "("), (1, ")")):
            pr.text((COLS[0] + sgn * (LEG_DX + 10), y), t, SEMI, 18.5, INK)
    for col in (1, 2):                                                       # the wave icons themselves light up: make_skin.py draws them
        for k in (-1, 1):
            x = COLS[col] + k * ICON_DX / 2
            d.line([(x - 2.6, ICON_Y), (x + 2.6, ICON_Y)], fill=INK, width=1.7)
    for txt, x, y, a in (("TAP/MIDI", FACE[0] + 15, JACK_Y[0], 90), ("OUT", FACE[0] + 15, JACK_Y[1], 90),
                         ("EXP/CV", FACE[0] + FACE[2] - 14, JACK_Y[0], -90), ("IN", FACE[0] + FACE[2] - 14, JACK_Y[1], -90)):
        pr.text((x, y), txt, SEMI, 20 if a > 0 else 17.5, INK, track=.7, angle=a)
    # the wordmark: every letter rides the tremolo wave, enamelled a hair proud of the powder coat
    wm, off = wordmark("wobblez", 32 * K, WORD)
    wx, wy = COLS[1] - wm.width / K / 2, WORD_Y + 14 + off / K
    m = Image.new("L", pr.im.size, 0)
    m.paste(wm.getchannel("A"), (int(round(wx * K)), int(round(wy * K))))
    with pr.layer(opacity=.55, blur=1.6) as s:                               # a soft contact shadow lifts it off the paint
        ink = Image.new("RGBA", wm.size, (12, 11, 10, 255))
        ink.putalpha(wm.getchannel("A"))
        s.im.alpha_composite(ink, (int(round((wx + 1.6) * K)), int(round((wy + 2.4) * K))))
    pr.paste(wm, wx, wy)
    pr.raise_mask(m, 70)
    pr.note("wordmark", (wx, WORD_Y - 16, wx + wm.width / K, WORD_Y + 12), None, WORD)
    pr.text((COLS[1] + 3, SUB_Y), "harmonic tremolo", MONT, 19, LIME, track=.6, variation="Medium")
    pr.text((COLS[0], CAP_Y), "TAP", SEMI, 17.5, INK, track=2)
    pr.text((COLS[2], CAP_Y), "BYPASS", SEMI, 17.5, INK, track=2)
    for sgn in (-1, 1):                                                      # the wobbling line through the crate
        pts = [(COLS[1] + sgn * (18 + 54 * t / 80), CRATE_Y + 1 + 4.5 * (1 - t / 80) * math.sin(t / 80 * math.pi * 5)) for t in range(81)]
        d.line(pts, fill=LIME, width=1.9)
        d.ellipse([COLS[1] + sgn * 74 - 2.6, CRATE_Y - 1.6, COLS[1] + sgn * 74 + 2.6, CRATE_Y + 3.6], fill=LIME)
    crate(d, COLS[1], CRATE_Y, .9, LIME)
    pr.mark(gc_mark, COLS[1], MARK_Y, 60, LIME)
    # ---- the outboard panel
    d.rounded_rectangle([OUT[0] + 10, OUT[1] + 10, OUT[0] + OUT[2] - 10, OUT[1] + OUT[3] - 10], radius=14, outline=(132, 137, 104), width=1.2)
    for x, t in zip(OCOLS, ("Move", "Hidden")):
        pr.text((x, OT_Y), t, MONT, 18, LIME, track=.4, variation="ExtraBold")
    for col, rows in enumerate((("PAN", "STEPS", "SMOOTH"), ("RAMP", "CLOCK DIV", "EXPRESSION"))):
        for name, ky in zip(rows, (OK1, OK2, OK3)):
            pr.text((OCOLS[col], ky + NAME_DY), name, SEMI, 17.5, INK, track=1.3)
    pr.text((OCOLS[0], OLEV - 40), "SYNC", SEMI, 17.5, INK, track=1.6)
    pr.text((OCOLS[1], OLEV - 40), "EXP PEDAL", SEMI, 17.5, INK, track=1.3)
    for y in range(28, 604, 9):
        d.ellipse([DIV_X - 1.1, y, DIV_X + 1.1, y + 2.2], fill=(112, 116, 90))

    def head(y, t, note=None):
        w = pr.text((RX, y), t, MONT, 18, LIME, track=1, anchor="lm", variation="ExtraBold")
        if note:
            pr.text((RX + w + 14, y), note, MED, 17.5, SOFT, track=.25, anchor="lm")

    head(34, "MODE", "the 1 2 4 toggle with the MODE dip on (it is, out of the box)")
    head(162, "STEPS", "one step per cycle: RATE, TAP or CLOCK DIV set its length")
    # one cycle: the rise with SHAPE A, the fall with SHAPE B, SWAY moving the split
    head(290, "ONE CYCLE")
    gx0, gx1, gy0, gy1, split = RX + 4, RX + 306, 330, 420, .38
    wave = lambda u: (1 - math.cos(math.pi * u / split)) / 2 if u < split else 1 - (u - split) / (1 - split)  # noqa: E731
    pts = [(gx0 + (gx1 - gx0) * k / 240, gy1 - (gy1 - gy0) * wave(k / 240)) for k in range(241)]
    sx = gx0 + (gx1 - gx0) * split
    fade = Image.new("L", pr.im.size, 0)
    fd = ImageDraw.Draw(fade)
    for y in range(gy0 * K, gy1 * K):
        fd.line([(0, y), (fade.width, y)], fill=int(20 + 105 * (1 - (y / K - gy0) / (gy1 - gy0))))
    with pr.layer(mask=fade) as f:
        f.polygon(pts + [(gx1, gy1), (gx0, gy1)], fill=LIME + (255,))
    with pr.layer(opacity=.45, blur=3) as f:
        f.line(pts, fill=LIME + (255,), width=5)
    d.line([(gx0, gy1), (gx1, gy1)], fill=(120, 120, 114), width=1.3)
    y = gy0 + 6
    while y < gy1:
        d.line([(sx, y), (sx, y + 3.5)], fill=INK, width=1.3)
        y += 7.5
    d.line(pts, fill=LIME, width=3.2)
    ay = gy0 - 14
    d.line([(sx - 33, ay), (sx + 33, ay)], fill=INK, width=1.5)
    for sgn in (-1, 1):
        d.polygon([(sx + sgn * 40, ay), (sx + sgn * 31, ay - 4.5), (sx + sgn * 31, ay + 4.5)], fill=INK)
    pr.text((sx + 48, ay), "SWAY moves the split", MED, 17.5, INK, track=.3, anchor="lm")
    pr.text(((gx0 + sx) / 2 - 1, gy1 + 17), "RISE: SHAPE A", MED, 17.5, INK, track=.4)
    pr.text(((sx + gx1) / 2 + 4, gy1 + 17), "FALL: SHAPE B", MED, 17.5, INK, track=.4)
    notes = ("DEPTH: how far it dips.", "Full = silence (S),", "fully dark / bright (H).", "", "PAN: the right side runs",
             "up to half a cycle late:", "full = auto-pan.", "Steps ping-pong.")
    y = 290
    for t in notes:
        if t:
            pr.text((RX + 356, y), t, MED, 17.5, INK, track=.25, anchor="lm")
        y += 21 if t else 12
    head(490, "OURS")
    for k, t in enumerate(("This panel is not on the pedal.", "The face on the left is: every knob", "holds the pedal's own MIDI value.")):
        pr.text((RX, 517 + k * 21), t, MED, 17.5, SOFT, track=.25, anchor="lm")
    crate(d, RX + 436, 520, 1.7, LIME)
    pr.mark(gc_mark, RX + 436, 559, 96, LIME)
    # ---- hardware from the live table
    on_face = lambda w: w["cx"] < 400  # noqa: E731
    skin.scene(sc, widgets, SEMI, window=lambda w: (22, 20, 19) if on_face(w) else (10, 10, 10),
               rim=lambda w: (112, 105, 98) if on_face(w) else (78, 77, 72), key=(38, 37, 35))
    for w in widgets:
        if w["kind"] == "icon":
            sc.live("wave icon %s %d" % (w["param"], w["idx"]), w["x"], w["y"], w["w"], w["h"])
        if w["kind"] == "strip":                                             # the STEPS display: a sunk glass strip
            sc.window(w["x"] + w["w"] / 2, w["y"] + w["h"] / 2, w["w"], w["h"], (12, 12, 11), rim=(92, 95, 74))
            sc.live("step pattern name", w["x"] + w["w"] / 2 - 60, w["y"] + w["h"] + 5, 120, 20, 20)
    return sc
