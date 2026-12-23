#!/usr/bin/env python3
"""Wobblez skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The face follows the real tremolo pedal (photo: briefs/Wobblez-ref/photo_front.jpg). Since 0.2.0 the PEDAL / MORE page is a
3D render: tools/face3d.py holds the artwork and the flat positions, tools/stomp3d/ bakes them into tools/chassis/, and this
script lays the live controls over the baked page. Our spin, one idea: the wordmark wobbles. The lowercase "wobblez" stands
where the maker's wordmark stands, in the same weight and colour, each letter riding a tremolo wave.

Five tabs (function keys):
  PEDAL   the face + our OUTSIDE THE BOX panel. Q-Links in columns: A DRIVE / RATE / 1 2 4, B VOLUME / DEPTH / SHAPE A,
          C TONE / SWAY / SHAPE B, D PAN / STEPS / SMOOTH / SYNC (ours).
  MORE    the same screen; Q-Links E RAMP / CLOCK DIV / EXPRESSION / EXP and F the footswitches and the preset toggle.
  DIPS    the back edge as on the pedal: two red banks, RISE/FALL and ON/OFF, labels in white.
  MIDI    expression, clock division, MIDI channel, MPC tempo, preset save and the pedal's CC chart.
  BENT    the circuit-bent tremolo board (tools/bent_board.py, shared by the family; tools/bent_spec.py).

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws value labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (registers Wobblez's mocha mask and metronome mascot)
import face3d      # noqa: E402  the PEDAL / MORE page as a 3D scene (tools/stomp3d)
import stomp3d     # noqa: E402
import skin        # noqa: E402  (tools/stomp3d/skin.py)

CHASSIS = os.path.join(HERE, "chassis")
CH = None           # stomp3d.Chassis, loaded in main()

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/wobble_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Volume", "Drive", "Tone", "Rate", "Depth", "Sway", "Tap Div", "Shape A", "Shape B", "Tap", "Preset", "Engage",
          "Ramp", "Pan", "Steps", "Smooth", "Expression", "Exp Active", "MIDI Clock",
          "Ramp Volume", "Ramp Tone", "Ramp Rate", "Ramp Depth", "Ramp Sway", "Bounce", "Mode", "MoToByp",
          "Dir Volume", "Dir Tone", "Dir Rate", "Dir Depth", "Dir Sway", "Tap Ctl", "Tap Div 3", "Sweep",
          "Clock Div", "MIDI Ch", "Save Left", "Save Right",
          "Lamp", "Bias", "Bleed", "Touch", "Tick", "Throw", "Cap", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
RF = ["Rise", "Fall"]
STEP_NAMES = ["Off", "Chop", "Offbeat", "Dotted", "Gallop", "Clave", "Tresillo", "Half Time", "Random"]
CHOICES = {"Tap Div": ["1 / 3 / S", "2 / 6 / B", "4 / 8 / H"], "Shape A": ["Sine", "Tri", "Square"],
           "Shape B": ["Square", "Tri", "Sine"], "Preset": ["Left", "Live", "Right"], "Steps": STEP_NAMES,
           "MIDI Clock": ["Ignore", "Follow"],
           "Dir Volume": RF, "Dir Tone": RF, "Dir Rate": RF, "Dir Depth": RF, "Dir Sway": RF,
           "Tap Ctl": ["Rate", "Ramp"], "Tap Div 3": ["1 2 4", "3 6 8"], "Sweep": ["Bottom", "Top"],
           "Clock Div": ["Whole", "Half", "Quarter", "Q Trip", "Eighth", "8th Trip", "16th", "16th Trip", "32nd"],
           "Cap": ["Stock", "Slow", "Audio"]}
BOOLS = ["Tap", "Engage", "Exp Active", "Ramp Volume", "Ramp Tone", "Ramp Rate", "Ramp Depth", "Ramp Sway", "Bounce",
         "Mode", "MoToByp", "Save Left", "Save Right", "Bend"]
# The step patterns (bit k = step k), as in src/wobble_engine.h
STEP_MASKS = [0xFFFF, 0xFFFF, 0xAAAA, 0x4925, 0xDDDD, 0x1449, 0x4949, 0x1111, 0xFFFF]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette, sampled from the photos: warm charcoal powder coat, white print, pale lime for the shape box
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (74, 69, 64)
BODY_LO = (52, 49, 46)
INK = (236, 236, 232)          # the white labels
INK_SOFT = (176, 176, 170)
LIME = (216, 224, 170)         # the shape box, its title, the subtitle, the mark between the footswitches
WORD = (226, 233, 240)         # the wordmark (cool white)
DARK = (22, 21, 20)
OUT_TOP, OUT_BOT = (46, 44, 42), (30, 29, 27)     # our outboard panel: the same paint, darker
BG_TOP, BG_BOT = (22, 22, 21), (10, 10, 10)
RED = (226, 38, 43)            # GreasyCratez red
DIP_RED = (198, 40, 46)
DIP_RED_HI = (222, 70, 72)
DIP_RED_LO = (138, 22, 28)
RED_LED = (255, 64, 56)
AMBER_LED = (255, 180, 60)
W, HT = 1280, 628
SS = 4

KNOB = 68                     # the flat knobs of the MIDI page (the PEDAL / MORE page lives in tools/face3d.py)
NAME_DY = 10                  # printed name centre below the knob's bottom edge
PILL_DY, VAL_H, PILL_W = 20, 18, 88
CELL_W = 96


def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight="Medium"):
    f = ImageFont.truetype(FONT_MONT, size)
    f.set_variation_by_name(weight)
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def rotated_text(text, fnt, fill, track=1.5, pad=4, ccw=True):
    """Text rotated 90 degrees (ccw: reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90 if ccw else -90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    p = xx * dx + yy * dy
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    c1, c2 = np.array(c1, np.float32), np.array(c2, np.float32)
    arr = c1[None, None, :] + (c2 - c1)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def metal(big, cx, cy, r, base=168, amp=70, lobes=2, rot=-35.0, spin=True, seed=1, tint=(1.0, 1.0, 1.02)):
    """Polished or spun metal disc (RGBA, big x big): brightness swings round the angle (the room reflected in it),
    a lit top-left, fine concentric spin lines."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    b = base + amp * np.cos(lobes * (ang - math.radians(rot)))
    b += 22 * np.cos(ang - math.radians(-135))                         # top-left light
    if spin:
        rng = np.random.default_rng(seed)
        rings = rng.normal(0, 1, 4096).astype(np.float32)
        idx = np.clip((rr / max(r, 1) * 4000).astype(np.int32), 0, 4095)
        b += 7 * rings[idx]
    b = np.clip(b, 0, 255)
    rgb = np.stack([b * tint[0], b * tint[1], b * tint[2]], -1)
    a = np.clip((r - rr) * 1.5, 0, 1) * 255
    arr = np.concatenate([np.clip(rgb, 0, 255), a[..., None]], -1).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0):
    """The pedal's knob from above: a knurled silver skirt, a bright bevel, a spun conic top, a white pointer in a slot
    cut through skirt and top (as in the photo)."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.07, big * 0.11, big * 0.97, big * 1.0], fill=(0, 0, 0, 175))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.035)))
    rim_r = big * 0.465
    # the knurled skirt: silver with fine straight knurl, lit top-left
    skirt = metal(big, c, c, rim_r, base=188, amp=46, lobes=1, rot=-135, spin=False)
    base = Image.alpha_composite(base, skirt)
    d = ImageDraw.Draw(base)
    for k in range(88):
        a = 2 * math.pi * k / 88
        r0, r1 = rim_r * 0.80, rim_r * 0.995
        lit = math.cos(a + math.radians(135))
        col = (255, 255, 255, int(60 + 70 * max(0.0, lit))) if k % 2 == 0 else (30, 30, 34, int(90 + 60 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * r0, c + math.sin(a) * r0), (c + math.cos(a) * r1, c + math.sin(a) * r1)], fill=col,
               width=max(1, int(SS * 0.9)))
    d.ellipse([c - rim_r, c - rim_r, c + rim_r, c + rim_r], outline=(40, 40, 44, 220), width=int(SS * 1.0))
    # bevel ring and a dark seam
    bev_r = rim_r * 0.80
    d.ellipse([c - bev_r, c - bev_r, c + bev_r, c + bev_r], fill=(54, 54, 58, 255))
    bev = metal(big, c, c, bev_r * 0.975, base=200, amp=50, lobes=1, rot=-135, spin=False)
    base = Image.alpha_composite(base, bev)
    top_r = bev_r * 0.86
    d = ImageDraw.Draw(base)
    d.ellipse([c - top_r - SS, c - top_r - SS, c + top_r + SS, c + top_r + SS], fill=(70, 70, 76, 255))
    base = Image.alpha_composite(base, metal(big, c, c, top_r, base=118, amp=72, lobes=2, rot=-30, spin=True, seed=7))
    d = ImageDraw.Draw(base)
    d.ellipse([c - SS * 1.2, c - SS * 1.2, c + SS * 1.2, c + SS * 1.2], fill=(90, 90, 96, 200))      # the spin centre
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        ux, uy = math.cos(ang), math.sin(ang)
        px, py = -uy, ux
        w_ = big * 0.064
        r0, r1 = top_r * 0.14, rim_r * 0.99

        def quad(rad0, rad1, half):
            return [(c + ux * rad0 + px * half, c + uy * rad0 + py * half), (c + ux * rad1 + px * half, c + uy * rad1 + py * half),
                    (c + ux * rad1 - px * half, c + uy * rad1 - py * half), (c + ux * rad0 - px * half, c + uy * rad0 - py * half)]
        dd.polygon(quad(r0 - SS, r1, w_ / 2 + SS * 1.6), fill=(26, 26, 30, 255))     # the slot
        dd.polygon(quad(r0, r1 - SS * 0.5, w_ / 2), fill=(250, 250, 248, 255))        # the white pointer
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def pill_button(text, on, w, h, colour, text_on=DARK, sub=None):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=min(h, 22) * SS / 2,
                        fill=rgba(colour) if on else (0, 0, 0, 80), outline=rgba(colour), width=int(SS * 1.6))
    tc = rgba(text_on) if on else rgba(colour)
    if sub:
        tracked(d, (w * SS / 2, h * SS * 0.40), text, mont(int(h * SS * 0.42), "Bold"), tc, track=SS)
        tracked(d, (w * SS / 2, h * SS * 0.76), sub, font(FONT_SEMI, 15 * SS), tc, track=SS * 1.2)
    else:
        tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(min(h * 0.46, 19) * SS)), tc, track=SS * 1.2)
    return downsample(big, w, h)


def dip_switch(down, w, h):
    """One slot of a red dip bank, as on the back edge: a dark recess with a white slider (up or down)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bw, bh = w * SS, h * SS
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=SS * 4, fill=rgba(DIP_RED_LO))
    d.rounded_rectangle([SS * 2, SS * 2, bw - SS * 2, bh - SS * 2], radius=SS * 3, fill=(96, 14, 18, 255))
    sh = int(bh * 0.46)
    y0 = bh - SS * 3 - sh if down else SS * 3
    d.rounded_rectangle([SS * 4, y0 + SS * 2, bw - SS * 4, y0 + sh + SS * 2], radius=SS * 3, fill=(50, 6, 8, 160))
    d.rounded_rectangle([SS * 4, y0, bw - SS * 4, y0 + sh], radius=SS * 3, fill=(246, 244, 242, 255))
    for k in range(3):
        yy = y0 + sh * (0.35 + 0.15 * k)
        d.line([(SS * 8, yy), (bw - SS * 8, yy)], fill=(196, 192, 192, 255), width=SS)
    return downsample(big, w, h)


def steps_strip(w, h):
    """The STEPS display: one frame per pattern, 16 lamps behind the baked glass (open = lit lime, closed = dark; the
    beats a shade lighter). w x h = the glass as it landed on the screen."""
    frames = []
    for p, mask in enumerate(STEP_MASKS):
        big = Image.new("RGBA", (w * SS, h * SS), (12, 12, 11, 0))
        glow = Image.new("RGBA", big.size, LIME + (0,))
        d, g = ImageDraw.Draw(big), ImageDraw.Draw(glow)
        cw = (w - 20) / 16.0
        rnd = random.Random(7)
        for k in range(16):
            box = [(10 + k * cw + 2.5) * SS, 8 * SS, (10 + (k + 1) * cw - 2.5) * SS, (h - 8) * SS]
            on = False if p == 0 else (k == 0 or rnd.random() < 0.62) if p == 8 else bool((mask >> k) & 1)
            if p == 8 and on and k:
                d.rounded_rectangle(box, radius=4 * SS, fill=(40, 41, 34, 255), outline=rgba(LIME), width=int(SS * 1.6))
                tracked(d, ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), "?", font(FONT_SEMI, 18 * SS), rgba(LIME), track=0)
            elif on:
                g.rounded_rectangle(box, radius=4 * SS, fill=rgba(LIME, 150))
                lamp = linear(int(box[2] - box[0]), int(box[3] - box[1]), mix(LIME, (255, 255, 255), .35), mix(LIME, (150, 160, 90), .25)).convert("RGBA")
                m = Image.new("L", lamp.size, 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, lamp.width - 1, lamp.height - 1], radius=4 * SS, fill=255)
                big.paste(lamp, (int(box[0]), int(box[1])), m)
            else:
                d.rounded_rectangle(box, radius=4 * SS, fill=(46, 45, 42, 255) if k % 4 else (66, 65, 60, 255))
        if p == 0:
            d.rectangle([(10 + 4 * cw) * SS, 0, (10 + 12 * cw) * SS, h * SS], fill=(12, 12, 11, 255))
            tracked(d, (w * SS / 2, h * SS / 2), "OFF  -  THE WAVE PLAYS", font(FONT_SEMI, 18 * SS), rgba(INK), track=1.6 * SS)
        out = glow.filter(ImageFilter.GaussianBlur(3.2 * SS))
        out.alpha_composite(big)
        frames.append(downsample(out, w, h))
    strip = Image.new("RGBA", (w, h * len(frames)), (0, 0, 0, 0))
    for k, f in enumerate(frames):
        strip.paste(f, (0, k * h))
    return strip


# ------------------------------------------------------------------------------------------------------------------
# The wordmark: lowercase "wobblez", built from geometry in the weight of the real one, each letter riding a wave
# ------------------------------------------------------------------------------------------------------------------
def _glyph(ch, S=33.0):
    """Mask of one letter in font units (x-height 100, ascender 150, stroke S). Returns (width, draw function)."""
    def ring(d, ox, cx, cy, rx, ry, s=S):
        d.ellipse([ox(cx - rx), oy(cy - ry), ox(cx + rx), oy(cy + ry)], fill=255)
        d.ellipse([ox(cx - rx + s), oy(cy - ry + s * 0.52), ox(cx + rx - s), oy(cy + ry - s * 0.52)], fill=0)

    def stem(d, ox, x0, y0, y1, s=S):
        d.rounded_rectangle([ox(x0), oy(y0), ox(x0 + s), oy(y1)], radius=U * s * 0.18, fill=255)

    if ch == "o":
        return 104, lambda d, ox: ring(d, ox, 52, -50, 52, 52)
    if ch == "b":
        def f(d, ox):
            ring(d, ox, 58, -50, 52, 52)
            stem(d, ox, 6, -152, 0)
        return 110, f
    if ch == "l":
        def f(d, ox):
            # the stem, its foot curling to the right like the real wordmark's curled strokes
            stem(d, ox, 4, -152, -40)
            cx, cy, rx, ry = 4 + 42, -42, 42, 42
            d.pieslice([ox(cx - rx), oy(cy - ry), ox(cx + rx), oy(cy + ry)], 90, 180, fill=255)
            d.pieslice([ox(cx - rx + S), oy(cy - ry + S * 0.52), ox(cx + rx - S), oy(cy + ry - S * 0.52)], 90, 180, fill=0)
            d.rectangle([ox(cx - 1), oy(-S * 0.52), ox(cx + 12), oy(0)], fill=255)
        return 62, f
    if ch == "e":
        def f(d, ox):
            ring(d, ox, 52, -50, 52, 52)
            d.rectangle([ox(4), oy(-58), ox(100), oy(-58 + S * 0.78)], fill=255)
            d.polygon([(ox(52), oy(-44)), (ox(120), oy(-36)), (ox(120), oy(-12))], fill=0)   # the open lower right
        return 104, f
    if ch == "w":
        def f(d, ox):
            for x0 in (0, 76):
                d.pieslice([ox(x0), oy(-100), ox(x0 + 80), oy(0)], 0, 180, fill=255)
                d.pieslice([ox(x0 + S), oy(-100 + S * 0.95), ox(x0 + 80 - S), oy(-S * 0.95)], 0, 180, fill=0)
            for x0 in (0, 76 - S / 2 + 2, 152 - S):
                stem(d, ox, x0 + (2 if x0 else 0), -100, -48)
            d.rectangle([ox(0), oy(-100), ox(156), oy(-50)], fill=0)
            for x0 in (0, 76 - S / 2 + 2, 156 - S):
                stem(d, ox, x0, -100, -46)
        return 158, f
    if ch == "z":
        def f(d, ox):
            d.rectangle([ox(2), oy(-100), ox(86), oy(-100 + S * 0.85)], fill=255)
            d.rectangle([ox(0), oy(-S * 0.85), ox(90), oy(0)], fill=255)
            d.polygon([(ox(86 - S * 1.25), oy(-100 + S * 0.8)), (ox(86), oy(-100 + S * 0.8)), (ox(S * 1.25 + 2), oy(-S * 0.8)),
                       (ox(2), oy(-S * 0.8))], fill=255)
            # a swash: the base stroke curls down under the line, the way the real "g" hangs its loop
            d.pieslice([ox(60), oy(-22), ox(120), oy(40)], 270, 450, fill=255)
            d.pieslice([ox(60 + S * 0.8), oy(-22 + S * 0.85), ox(120 - S * 0.8), oy(40 - S * 0.85)], 260, 460, fill=0)
            d.rectangle([ox(60), oy(-22 + S * 0.85), ox(90), oy(40)], fill=0)
        return 120, f
    raise ValueError(ch)


XS = 0.74        # the real wordmark is condensed: letters are drawn at this horizontal scale
U = 1.0          # set by wordmark(): pixels per font unit at the drawing scale


def oy(v):
    return _OY + v * U


_OY = 0.0


def wordmark(word, xh, col, wobble=True):
    """RGBA image of the word with x-height xh (screen px), drawn at SS x. Each letter rides a tremolo wave."""
    global U, _OY
    U = xh * SS / 100.0
    gap = 7.0
    widths = [_glyph(ch)[0] for ch in word]
    total = (sum(widths) + gap * (len(word) - 1)) * XS
    pad = 60
    Wd, Hd = int((total + 2 * pad) * U), int((150 + 70 + 2 * pad) * U)
    out = Image.new("L", (Wd, Hd), 0)
    x = pad
    for k, ch in enumerate(word):
        w_, f = _glyph(ch)
        m = Image.new("L", (Wd, Hd), 0)
        d = ImageDraw.Draw(m)
        _OY = (pad + 150) * U
        f(d, lambda v, x0=x: (x0 + v * XS) * U)
        if wobble:
            # the tremolo: the baseline rides a wave, each letter leans with the slope
            ph = k / (len(word) - 1) * 2 * math.pi * 1.15
            dy = 9.0 * math.sin(ph) * U
            ang = -4.0 * math.cos(ph)
            cxp, cyp = (x + w_ * XS / 2) * U, (pad + 100) * U
            m = m.rotate(ang, resample=Image.BICUBIC, center=(cxp, cyp), translate=(0, dy))
        out = ImageChops.lighter(out, m)
        x += (w_ + gap) * XS
    img = Image.new("RGBA", (Wd, Hd), rgba(col, 0))
    img.putalpha(out)
    bbox = out.getbbox()
    img = img.crop(bbox)
    return downsample(img, max(1, img.width // SS), max(1, img.height // SS)), (bbox[1] - (pad + 150) * U) / SS


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
def enclosure(im, x0, y0, w, h, top, bot, radius=24, grain=True, seed=1):
    """Rounded die-cast box: soft drop shadow, matte powder coat (fine grain), a faint top-left edge light."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 4, y0 + 7, x0 + w + 4, y0 + h + 7], radius=radius, fill=(0, 0, 0, 170))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    body = np.array(linear(w, h, top, bot, 100), np.float32)
    if grain:
        rng = np.random.default_rng(seed)
        n = rng.normal(0, 2.2, (h, w)).astype(np.float32)
        body += n[..., None]
    body_im = Image.fromarray(np.clip(body + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body_im, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=(20, 19, 18, 230), width=2)
    hl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([x0 + 2, y0 + 2, x0 + w - 3, y0 + h - 3], radius=radius - 2, outline=(255, 255, 255, 34), width=2)
    hm = Image.new("L", im.size, 0)
    ImageDraw.Draw(hm).polygon([(x0, y0), (x0 + w * 0.8, y0), (x0, y0 + h * 0.6)], fill=255)
    hl.putalpha(ImageChops.multiply(hl.getchannel("A"), hm.filter(ImageFilter.GaussianBlur(40))))
    im.alpha_composite(hl)
    return m


def crate_mark(d, cx, cy, s, col):
    """Our record crate: an open slatted box seen from the front, a record peeking out."""
    w, h = 26 * s, 17 * s
    d.ellipse([cx - 9 * s, cy - h / 2 - 9 * s, cx + 9 * s, cy - h / 2 + 9 * s], outline=rgba(col), width=max(1, int(1.6 * s)))
    d.ellipse([cx - 2.4 * s, cy - h / 2 - 2.4 * s, cx + 2.4 * s, cy - h / 2 + 2.4 * s], fill=rgba(col))
    d.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], fill=rgba(BODY_LO), outline=rgba(col), width=max(1, int(1.8 * s)))
    for k in (-1, 1):
        d.line([(cx + k * w / 6, cy - h / 2), (cx + k * w / 6, cy + h / 2)], fill=rgba(col), width=max(1, int(1.4 * s)))
    d.line([(cx - w / 2, cy), (cx + w / 2, cy)], fill=rgba(col), width=max(1, int(1.2 * s)))


def draw_pedal_tab():
    return CH.background()


# --- DIPS: the back edge, as in the photo ---------------------------------------------------------------------------
DIP_W, DIP_H, DIP_PITCH = 46, 96, 56
DIP_Y = 268
# (bank title, params left to right, labels, the value that puts the slider DOWN for each)
DIP_BANKS = [
    ("RISE / FALL", ["Sweep", "Tap Div 3", "Tap Ctl", "Dir Sway", "Dir Depth", "Dir Rate", "Dir Tone", "Dir Volume"],
     ["Sweep", "Division", "Control", "Sway", "Depth", "Rate", "Tone", "Volume"]),
    ("ON / OFF", ["MoToByp", "Mode", "Bounce", "Ramp Sway", "Ramp Depth", "Ramp Rate", "Ramp Tone", "Ramp Volume"],
     ["MoToByp", "Mode", "Bounce", "Sway", "Depth", "Rate", "Tone", "Volume"]),
]
# Slider down = "rise" (left box) / "on" (right box). The Dir switches are 0 = Rise, so their "on" image is UP.
UP_WHEN_ON = {"Dir Sway", "Dir Depth", "Dir Rate", "Dir Tone", "Dir Volume"}
BLOCK_W = 8 * DIP_PITCH + 18
BLOCK_X = [168, 168 + BLOCK_W + 60]


def dip_x(bank, k):
    return BLOCK_X[bank] + 9 + k * DIP_PITCH + (DIP_PITCH - DIP_W) // 2


DIP_NOTES = [
    ("VOLUME ... SWAY", "RISE / FALL: down rises (clockwise), up falls; also the expression polarity"),
    ("CONTROL", "Down (R): taps set the ramp time.  Up (P): taps set RATE"),
    ("DIVISION", "Down (3): 3 / 6 / 8 cycles per tap.  Up (1): 1 / 2 / 4"),
    ("SWEEP", "Down (T): knob .. full.  Up (B): 0 .. knob"),
    ("VOLUME ... SWAY", "ON / OFF: the knobs that ramp or follow expression"),
    ("BOUNCE", "On: ramps back and forth.  Off: one ramp, then holds"),
    ("MODE", "On: the 1 2 4 toggle picks S / B / H; taps count 1 (or 3)"),
    ("MOTOBYP", "Momentary bypass on the pedal; the touch screen latches"),
]


def draw_dips_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, (30, 29, 28), (12, 12, 11), 90).convert("RGBA"))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (W / 2, 24), "THE BACK EDGE", mont(18, "ExtraBold"), rgba(LIME), track=2)
    tracked(d, (W / 2, 46), "dip switches as on the pedal (seen from behind)  -  saved with each preset", font(FONT_MED, 15),
            rgba(INK_SOFT), track=0.6)
    lab = font(FONT_SEMI, 18)
    for b, (bank, _, legends) in enumerate(DIP_BANKS):
        bx = BLOCK_X[b]
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([bx + 4, DIP_Y - 16 + 8, bx + BLOCK_W + 4, DIP_Y + DIP_H + 18 + 8], radius=6, fill=(0, 0, 0, 160))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        body = linear(BLOCK_W, DIP_H + 34, DIP_RED_HI, DIP_RED, 90).convert("RGBA")
        m = Image.new("L", body.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, body.size[0] - 1, body.size[1] - 1], radius=6, fill=255)
        im.paste(body, (bx, DIP_Y - 16), m)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([bx, DIP_Y - 16, bx + BLOCK_W - 1, DIP_Y + DIP_H + 17], radius=6, outline=rgba(DIP_RED_LO), width=2)
        for k in range(8):
            x = dip_x(b, k)
            tracked(d, (x + DIP_W / 2, DIP_Y - 7), str(8 - k), font(FONT_SEMI, 13), (255, 220, 214, 220), track=0)
            t = rotated_text(legends[k], lab, rgba(INK), track=1.0)
            im.alpha_composite(t, (int(x + DIP_W / 2 - t.width / 2), DIP_Y - 36 - t.height))
        d = ImageDraw.Draw(im, "RGBA")
        # the bracket over the five parameter switches, as printed on the back
        p0 = dip_x(b, 3 if b == 0 else 3) + DIP_W / 2
        p1 = dip_x(b, 7) + DIP_W / 2
        ytop = DIP_Y - 36 - 108
        d.line([(p0 - 8, ytop), (p1 + 8, ytop)], fill=rgba(INK, 220), width=2)
        for k in range(3, 8):
            xx = dip_x(b, k) + DIP_W / 2
            d.line([(xx, ytop), (xx, ytop + 10)], fill=rgba(INK, 220), width=2)
        # side box: rise / fall (left), on / off (right)
        if b == 0:
            sx = bx - 70
            words = ("fall", "rise")
        else:
            sx = bx + BLOCK_W + 14
            words = ("off", "on")
        d.rounded_rectangle([sx, DIP_Y + 2, sx + 56, DIP_Y + DIP_H - 2], radius=6, outline=rgba(INK, 220), width=2)
        tracked(d, (sx + 28, DIP_Y + 26), words[0], font(FONT_SEMI, 18), rgba(INK), track=1)
        tracked(d, (sx + 28, DIP_Y + DIP_H - 26), words[1], font(FONT_SEMI, 18), rgba(INK), track=1)
        tracked(d, (bx + BLOCK_W / 2, DIP_Y + DIP_H + 40), bank, mont(16, "ExtraBold"), rgba(LIME), track=2)
    # the "Tap" legend under the left bank's mode switches, and the expression box
    tx = dip_x(0, 0)
    for k, (a, b_) in enumerate((("T", "B"), ("3", "1"), ("R", "P"))):
        xx = dip_x(0, k) + DIP_W / 2
        tracked(d, (xx, DIP_Y + DIP_H + 62), "%s / %s" % (a, b_), font(FONT_SEMI, 15), rgba(INK, 230), track=0.8)
    tracked(d, (tx - 40, DIP_Y + DIP_H + 62), "down / up", font(FONT_MED, 13), rgba(INK_SOFT), track=0.5)
    ex0, ex1 = dip_x(0, 3) - 4, dip_x(1, 7) + DIP_W + 4
    ey = DIP_Y - 36 - 108 - 30
    d.rounded_rectangle([ex0 + 120, ey - 16, ex1 - 120, ey + 16], radius=6, outline=rgba(INK, 220), width=2)
    tracked(d, ((ex0 + ex1) / 2, ey), 'EXPRESSION  "OR"  RAMP PARAMETERS', font(FONT_SEMI, 17), rgba(INK), track=1.6)
    for b in (0, 1):
        xm = (dip_x(b, 3) + dip_x(b, 7) + DIP_W) / 2
        d.line([(xm, ey + 16), (xm, DIP_Y - 36 - 108)], fill=rgba(INK, 200), width=2)
    nf, bf = font(FONT_MED, 15), font(FONT_SEMI, 15)
    y0 = DIP_Y + DIP_H + 92
    for i, (k, txt) in enumerate(DIP_NOTES):
        col, row = i // 4, i % 4
        x = 24 + col * 628
        y = y0 + row * 22
        d.text((x, y), k, font=bf, fill=rgba(LIME))
        d.text((x + 126, y), txt, font=nf, fill=rgba(INK, 220))
    return im


# --- MIDI -----------------------------------------------------------------------------------------------------------
MIDI_ROW_Y = 150
MIDI_X = [150, 380, 610]


def draw_midi_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    enclosure(im, 10, 6, 740, HT - 12, BODY_HI, BODY_LO, radius=22, seed=5)
    enclosure(im, 768, 6, 502, HT - 12, OUT_TOP, OUT_BOT, radius=18, seed=6)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (380, 32), "MIDI  &  TEMPO", mont(19, "ExtraBold"), rgba(LIME), track=2)
    lab = font(FONT_SEMI, 17)
    for x, n in zip(MIDI_X, ("EXPRESSION", "CLOCK DIV", "MIDI CH")):
        tracked(d, (x, MIDI_ROW_Y + KNOB // 2 + NAME_DY), n, lab, rgba(INK), track=1.4)
    d.rounded_rectangle([40, 76, 720, 268], radius=10, outline=rgba(LIME, 200), width=2)
    cap = font(FONT_SEMI, 17)
    for (x, y, t) in ((150, 300, "MPC TEMPO (SYNC)"), (150, 400, "EXPRESSION PEDAL"), (520, 300, "SAVE PRESET SLOT")):
        tracked(d, (x, y), t, cap, rgba(INK), track=1.6)
    crate_mark(d, 590, 440, 1.6, LIME)
    tiny = font(FONT_MED, 15)
    notes = ["Follow: RATE locks to the MPC's tempo at CLOCK DIV; STEPS land on the grid while the song plays.",
             "Exp On: EXPRESSION moves the ON/OFF-dip knobs; with no dips on it moves the wave itself (a volume pedal).",
             "Save stores the current settings in the preset toggle's L or R slot (the toggle recalls them)."]
    for i, t in enumerate(notes):
        d.text((24, 540 + i * 22), t, font=tiny, fill=rgba(INK, 220))
    tracked(d, (1019, 30), "PEDAL CC MAP", mont(18, "ExtraBold"), rgba(LIME), track=2)
    tracked(d, (1019, 52), "our reading of the family chart  -  value = plugin value", font(FONT_MED, 14), rgba(INK_SOFT), track=0.6)
    rows = [("14", "DRIVE"), ("15", "VOLUME"), ("16", "TONE"), ("17", "RATE"), ("18", "DEPTH"), ("19", "SWAY"), ("20", "RAMP"),
            ("21", "CLOCK DIV 0-8"), ("51", "MIDI CLOCK 0 / 127"), ("93", "TAP (any value)"), ("100", "EXPRESSION"),
            ("102", "BYPASS 0 / 127"),
            ("--", "no CCs for the toggles"), ("--", "or the dip switches"), ("?", "unverified: check the"),
            ("?", "pedal's MIDI manual")]
    cf, nf = font(FONT_SEMI, 15), font(FONT_MED, 15)
    for i, (c, n) in enumerate(rows):
        col, row = i // 9, i % 9
        x = 786 + col * 244
        y = 78 + row * 56
        d.rounded_rectangle([x, y, x + 54, y + 26], radius=6, fill=rgba(LIME))
        tracked(d, (x + 27, y + 13), c, cf, rgba(DARK), track=0.5)
        d.text((x + 62, y + 4), n, font=nf, fill=rgba(INK, 230))
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def face_widgets():
    """PEDAL / MORE tabs (same screen), in FLAT page positions: tools/face3d.py builds the 3D scene from this table and
    placed() moves every control to where it landed on the baked page."""
    F, wg = face3d, []

    def knob(p, x, y):
        wg.append(dict(kind="knob", param=p, cx=x, cy=y, wy=y + F.WIN_DY, size=F.KNOB, style="chrome",
                       ww=F.WIN_W if x < 400 else F.OWIN_W, wh=F.WIN_H))

    def lit(kind, p, x, y, w, h, idx, n, **kw):
        """A choice printed under a toggle that lights up while it is the current one (touch it to choose it)."""
        wg.append(dict(kind=kind, param=p, idx=idx, n=n, x=x - w / 2, y=y - h / 2, w=w, h=h, img="lg_%s_%d" % (p.replace(" ", "").lower(), idx),
                       fg=INK, hi=LIME, on_fg=DARK, size=18, track=.8, **kw))

    for col, ps in enumerate((("Drive", "Rate"), ("Volume", "Depth"), ("Tone", "Sway"))):
        for p, ky in zip(ps, (F.K1Y, F.K2Y)):
            knob(p, F.COLS[col], ky)
    for col, p in enumerate(("Tap Div", "Shape A", "Shape B")):
        wg.append(dict(kind="lever", param=p, cx=F.COLS[col], cy=F.TOG_Y, pos=(-1, 0, 1)))
    for k, t in enumerate(("1", "2", "4")):
        lit("legend", "Tap Div", F.COLS[0] + (k - 1) * F.LEG_DX, F.ICON_Y, 23, 21, k, 3, text=t)
    for col, p, kinds in ((1, "Shape A", ("sine", "tri", "square")), (2, "Shape B", ("square", "tri", "sine"))):
        for k, wave in enumerate(kinds):
            lit("icon", p, F.COLS[col] + (k - 1) * F.ICON_DX, F.ICON_Y, 23, 21, k, 3, wave=wave, rising=col == 1)
    # preset toggle (small, no legend: the middle LED shows a recalled slot)
    wg.append(dict(kind="lever", param="Preset", cx=F.COLS[1], cy=F.PRE_Y, pos=(-1, 0, 1), s=0.8))
    # LEDs and footswitches (the skin draws the LEDs straight from the parameters)
    wg.append(dict(kind="led", param="Tap", cx=F.COLS[0], cy=F.LED_Y, colors=[AMBER_LED], strip="led_amber.png", frames=2))
    wg.append(dict(kind="led", param="Preset", cx=F.COLS[1], cy=F.LED_Y, colors=[AMBER_LED], strip="led_preset.png", frames=3))
    wg.append(dict(kind="led", param="Engage", cx=F.COLS[2], cy=F.LED_Y, colors=[RED_LED], strip="led_red.png", frames=2))
    wg.append(dict(kind="stomp", param="Tap", cx=F.COLS[0], cy=F.FS_Y, size=F.FS))
    wg.append(dict(kind="stomp", param="Engage", cx=F.COLS[2], cy=F.FS_Y, size=F.FS))
    # outboard: MOVE and HIDDEN columns
    for col, ps in enumerate((("Pan", "Steps", "Smooth"), ("Ramp", "Clock Div", "Expression"))):
        for p, ky in zip(ps, (F.OK1, F.OK2, F.OK3)):
            knob(p, F.OCOLS[col], ky)
    wg.append(dict(kind="lever", param="MIDI Clock", cx=F.OCOLS[0], cy=F.OLEV, pos=(-1, 1)))
    lit("legend", "MIDI Clock", F.OCOLS[0] - 28, F.OLEV + 40, 50, 25, 0, 2, text="FREE")
    lit("legend", "MIDI Clock", F.OCOLS[0] + 28, F.OLEV + 40, 50, 25, 1, 2, text="MPC")
    wg.append(dict(kind="button", param="Exp Active", cx=F.OCOLS[1], cy=F.OLEV + 16, size=84, lit=LIME, glow=0.35, pure=1.0, lines=(("EXP", "EXP ON"),),
                   ink=LIME, ink_on=DARK, on="btn_exp_on.png", off="btn_exp_off.png"))
    # MODE keys (bound to the 1 2 4 / S B H toggle) and the STEPS display
    for k, (t, sub) in enumerate((("S", "STANDARD"), ("B", "BOTH"), ("H", "HARMONIC"))):
        wg.append(dict(kind="button", id="Mode key " + t, param="Tap Div", idx=k, n=3, cx=F.RX + F.MODE_W / 2 + k * (F.RW - F.MODE_W) / 2, cy=F.MODE_Y,
                       w=F.MODE_W, h=F.MODE_H, lit=LIME, glow=0.35, pure=1.0, lines=((t, t), (sub, sub)), ink=LIME, ink_on=DARK,
                       on="key_mode_%d_on.png" % k, off="key_mode_%d_off.png" % k))
    wg.append(dict(kind="strip", param="Steps", x=F.RX, y=F.STEP_Y - F.STEP_H // 2, w=F.RW, h=F.STEP_H, strip="steps.png", frames=len(STEP_MASKS)))
    return wg


def placed(ch):
    """The table on the baked page; the STEPS glass is this plugin's own kind."""
    out = skin.place(ch, face_widgets())
    for w in out:
        if w["kind"] == "strip":
            x, y, ww, hh = ch.rect(w["x"], w["y"], w["w"], w["h"])
            w.update(x=int(round(x)), y=int(round(y)), w=int(round(ww)), h=int(round(hh)))
        elif w["kind"] == "icon":
            w["x"], w["y"] = ch.centred(w["x"] + w["w"] / 2, w["y"] + w["h"] / 2, w["w"], w["h"])
        elif w["kind"] == "led":                                             # keep the glow inside the Q-Link frame
            x, y, bw, bh = w["box"]
            w["box"] = [x + bw // 2 - LED_R, y + bh // 2 - LED_R, 2 * LED_R, 2 * LED_R]
    return out


LED_R = 19


def led_strip(ch, w, order):
    """The baked LED cut to its bezel and near glow with a soft edge; order = the baked colour (0 = dark) of each value."""
    st, n, box = ch.patch("led", w["param"])
    cx, cy, s = box[2] // 2, box[3] // 2, 2 * LED_R
    yy, xx = np.mgrid[0:s, 0:s] + .5
    edge = np.clip((LED_R - np.hypot(xx - LED_R, yy - LED_R)) / 5, 0, 1)
    out = Image.new("RGBA", (s, s * len(order)), (0, 0, 0, 0))
    for k, c in enumerate(order):
        im = stomp3d.frame(st, c, n).crop((cx - LED_R, cy - LED_R, cx + LED_R, cy + LED_R))
        im.putalpha(Image.fromarray((np.asarray(im.getchannel("A")) * edge).astype(np.uint8)))
        out.paste(im, (0, k * s))
    return out


def wave_legend(w, on):
    """A wave icon as a lit choice, in the same pill as the words."""
    im = stomp3d.legend("", on, w["w"], w["h"], FONT_SEMI, w["size"], w["fg"], w["hi"])
    big = Image.new("RGBA", (w["w"] * SS, w["h"] * SS), rgba(w["on_fg"] if on else w["fg"], 0))
    face3d.wave_icon(ImageDraw.Draw(big), big.width / 2, big.height / 2, 14 * SS, 12 * SS, w["wave"], w["rising"],
                     rgba(w["on_fg"] if on else w["fg"]), int(2.2 * SS))
    im.alpha_composite(downsample(big, w["w"], w["h"]))
    return im


def key_faces(ch, w):
    """A baked key with its words on the cap: (unlit, lit)."""
    st, n, box = ch.patch("key", w.get("id", w["param"]))
    kx, ky = ch.a["keys"][w.get("id", w["param"])]
    out = []
    for on in (0, 1):
        im = stomp3d.frame(st, on, n).copy()
        big = Image.new("RGBA", (im.width * SS, im.height * SS), rgba(w["ink_on"] if on else w["ink"], 0))
        d = ImageDraw.Draw(big)
        col = rgba(w["ink_on"] if on else w["ink"])
        x, y = (kx - box[0]) * SS, (ky - box[1]) * SS
        if len(w["lines"]) == 1:
            tracked(d, (x, y), w["lines"][0][on], font(FONT_SEMI, 20 * SS), col, track=.6 * SS)
        else:
            tracked(d, (x, y - 11 * SS), w["lines"][0][on], mont(29 * SS, "Bold"), col, track=0)
            tracked(d, (x, y + 15 * SS), w["lines"][1][on], font(FONT_SEMI, 18 * SS), col, track=1.2 * SS)
        im.alpha_composite(downsample(big, im.width, im.height))
        out.append(im)
    return out


def dips_widgets():
    wg = []
    for b, (_, params, _) in enumerate(DIP_BANKS):
        for k, p in enumerate(params):
            wg.append(dict(kind="dip", param=p, x=dip_x(b, k), y=DIP_Y, w=DIP_W, h=DIP_H, up_on=p in UP_WHEN_ON))
    return wg


def midi_widgets():
    wg = []
    for x, p in zip(MIDI_X, ("Expression", "Clock Div", "MIDI Ch")):
        wg.append(dict(kind="knob", param=p, cx=x, cy=MIDI_ROW_Y, size=KNOB, strip="knob_face.png"))
    for k, t in enumerate(("IGNORE", "FOLLOW")):
        wg.append(dict(kind="pill", param="MIDI Clock", idx=k, n=2, x=40 + k * 122, y=322, w=114, h=40, img="pill_mc_%d" % k, text=t))
    wg.append(dict(kind="pill", param="Exp Active", idx=1, n=1, x=96, y=422, w=104, h=40, img="pill_exp", text="EXP ON"))
    wg.append(dict(kind="pill", param="Save Left", idx=1, n=1, x=420, y=322, w=96, h=44, img="pill_savel", text="SAVE L"))
    wg.append(dict(kind="pill", param="Save Right", idx=1, n=1, x=526, y=322, w=96, h=44, img="pill_saver", text="SAVE R"))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_cell_def(strip, size):
    """Knob + value readout. The cell is the knob plus a value strip below it (the printed name is in the background)."""
    w, h = CELL_W, size + PILL_DY + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(INK), 17.0), "%d %d %d %d" % ((w - PILL_W) // 2, size + PILL_DY, PILL_W, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def strip_def(strip, w, h, frames):
    """The STEPS display: a film strip you can drag, with the pattern's name below it."""
    children = [focus_child(w, h + 24),
                entry("strip", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (w, h), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(LIME), 22.0), "0 %d %d %d" % (h + 3, w, 22), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + PILL_DY + VAL_H
    if k == "strip":
        return wd["x"], wd["y"], wd["w"], wd["h"] + 24
    return wd["x"], wd["y"], wd["w"], wd["h"]


def build_tui(widgets_by_tab, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff141312"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))

    def children_for(widgets):
        ch = []
        for wd in widgets:
            p = wd["param"]
            remap = [("Data", H(p))]
            k = wd["kind"]
            if skin.baked(wd):
                ch.append(skin.entry_for(wd, H, remap))
                continue
            x, y, w, h = widget_box(wd)
            if k == "knob":
                ch.append(entry(p, "knob_%s_%d" % (wd["strip"].split(".")[0], wd["size"]), obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k == "strip":
                ch.append(entry(p + " strip", "strip_%s" % wd["strip"].split(".")[0], obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k in ("pill", "legend", "icon"):
                bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                                "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "dip":
                on, off = ("dip_up.png", "dip_down.png") if wd["up_on"] else ("dip_down.png", "dip_up.png")
                ch.append(entry(p, "Button", button_data(on, off, 1, 1), "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
        return ch

    tabs = []
    specs = [("PEDAL", 0, "bg_pedal.png", widgets_by_tab["face"], pedal_qrects(widgets_by_tab["face"])),
             ("MORE", 1, "bg_pedal.png", widgets_by_tab["face"], more_qrects(widgets_by_tab["face"])),
             ("DIPS", 2, "bg_dips.png", widgets_by_tab["dips"], [dip_qrect(g) for g in range(4)]),
             ("MIDI", 3, "bg_midi.png", widgets_by_tab["midi"], [midi_qrect()])]
    for name, fk, bg, widgets, rects in specs:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", 0),
                        ("componentDefinition", component_definition([], children_for(widgets), bgc, bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 4), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, ch in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(ch))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


# Q-Link columns (one bank per column, Bank Direction "Column": each column read top to bottom)
FACE_COLS = [["Drive", "Rate", "Tap Div"], ["Volume", "Depth", "Shape A"], ["Tone", "Sway", "Shape B"],
             ["Pan", "Steps", "Smooth", "MIDI Clock"]]
MORE_COLS = [["Ramp", "Clock Div", "Expression", "Exp Active"], ["Tap", "Preset", "Engage"]]


def _rects(face, cols, kinds):
    """Frames round the baked parts of each column."""
    F, parts = face3d, []
    for w in face:
        if w["kind"] in kinds:
            parts.append(w)
        if w["kind"] in ("legend", "icon"):                                    # and the choices under a toggle
            parts.append(dict(w, box=[w["x"], w["y"], w["w"], w["h"]]))
        if w["kind"] == "legend" and w["param"] == "Tap Div":                   # with the two printed rows below 1 2 4
            x, y = CH.at(F.COLS[0], F.ROW_Y[1] + 8)
            parts.append(dict(w, box=[int(x) - 20, int(y) - 1, 40, 1]))
    return [skin.qrect(parts, c, ch=CH) for c in cols]


def pedal_qrects(face):
    return _rects(face, FACE_COLS, ("knob", "lever"))


def more_qrects(face):
    return _rects(face, MORE_COLS[:1], ("knob", "button")) + _rects(face, MORE_COLS[1:], ("stomp", "lever", "led"))


def dip_qrect(g):
    b, k0 = g // 2, (g % 2) * 4
    x0 = dip_x(b, k0) - 6
    x1 = dip_x(b, k0 + 3) + DIP_W + 6
    return "%d %d %d %d" % (x0, DIP_Y - 6, x1 - x0, DIP_H + 12)


def midi_qrect():
    x0 = MIDI_X[0] - CELL_W // 2 - 6
    x1 = MIDI_X[2] + CELL_W // 2 + 6
    y0 = MIDI_ROW_Y - KNOB // 2 - 6
    return "%d %d %d %d" % (x0, y0, x1 - x0, KNOB + PILL_DY + VAL_H + 12)


def build_qlinks():
    def qmap_rows(rows):
        m = {}
        for r, params in enumerate(rows):
            for c, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    def qmap_cols(cols):
        """Column c of the 4 x 4 grid, read top to bottom (Q-Links 13, 9, 5, 1 for the first)."""
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    dips = [DIP_BANKS[0][1][0:4], DIP_BANKS[0][1][4:8], DIP_BANKS[1][1][0:4], DIP_BANKS[1][1][4:8]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(MORE_COLS))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(dips))),
               obj(("Tab", 4), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols([["Expression", "Clock Div", "MIDI Ch"]]))),
               obj(("Tab", 5), ("SubTab", 1), ("Bank Direction", "RowTopDown"),
                   ("Q-Links", qmap_rows(bent_board.qlink_rows(bent_spec.SPEC))))]
    prog = qmap_cols([["Volume", "Drive", "Tone", "Rate"], ["Depth", "Sway", "Tap Div", "Shape A"],
                      ["Shape B", "Pan", "Steps", "Smooth"], ["Ramp", "Expression", "Clock Div", "Engage"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Volume": 127, "Drive": 64, "Tone": 76, "Rate": 70, "Depth": 84, "Sway": 64, "Tap Div": 2, "Shape A": 0, "Shape B": 2,
        "Tap": 0, "Preset": 1, "Engage": 1, "Ramp": 64, "Pan": 0, "Steps": 4, "Smooth": 40, "Expression": 0, "Exp Active": 0,
        "MIDI Clock": 1, "Mode": 1, "Ramp Depth": 1, "Bounce": 1, "Clock Div": 6, "MIDI Ch": 2}
KNOB_RANGE = {"MIDI Ch": (1, 16)}
DEMO_TEXT = {"Volume": "0.0 dB", "Drive": "+0.0 dB", "Tone": "Bright 2", "Rate": "2.1 Hz", "Depth": "66 %", "Sway": "Even",
             "Ramp": "1.4 s", "Pan": "Off", "Steps": "Gallop", "Smooth": "2.8 ms", "Clock Div": "16th", "Expression": "0",
             "MIDI Ch": "2"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    lo, hi = KNOB_RANGE.get(p, (0, 127))
    return (v - lo) / (hi - lo)


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=()):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 16)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if skin.baked(wd):
            skin.preview(im, wd, assets, norm_of, DEMO_TEXT.get(p, str(DEMO.get(p, ""))), font(FONT_SEMI, 20), INK)
            continue
        x, y, w, h = widget_box(wd)
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["cx"], y + s + PILL_DY + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(INK), track=0.5)
        elif k == "strip":
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (x, y))
            tracked(d, (x + w / 2, y + wd["h"] + 14), CHOICES["Steps"][int(DEMO.get(p, 0))], font(FONT_SEMI, 20), rgba(LIME), track=1)
        elif k in ("pill", "legend", "icon"):
            on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"] if wd["n"] > 1 else norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (x, y))
        elif k == "dip":
            on = DEMO.get(p, 0)
            up = (on and wd["up_on"]) or (not on and not wd["up_on"])
            im.alpha_composite(assets["dip_up.png" if up else "dip_down.png"], (x, y))
    for qr in qrects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        # Tap Div's label follows the MODE dip (S B H or tap divisions), so only the count must agree there
        n = p["name"]
        if n in CHOICES and p.get("choices"):
            if (p["choices"] != CHOICES[n]) if n != "Tap Div" else (len(p["choices"]) != len(CHOICES[n])):
                sys.exit("make_skin: choices of %s differ: %s" % (n, p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--scene", help="only write the 3D scene for tools/stomp3d/bake.py into this folder")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if a.scene:
        face3d.build(face_widgets(), wordmark).export(a.scene)
        return
    global CH
    CH = stomp3d.Chassis(CHASSIS)
    face = placed(CH)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB))
    skin.save_parts(CH, [w for w in face if w["kind"] != "button"], save,
                    {"chrome": dict(color=(252, 252, 250), width=4.6, edge=(14, 14, 16, 235))}, FONT_SEMI)
    # the preset LED is dark in the middle choice (Live) and lit for both recalled slots
    for w in face:
        if w["kind"] == "led":
            save(w["strip"], led_strip(CH, w, (1, 0, 1) if w["param"] == "Preset" else (0, 1)))
    for w in face:
        if w["kind"] == "button":
            for n, im in zip((w["off"], w["on"]), key_faces(CH, w)):
                save(n, im)
        elif w["kind"] == "icon":
            for on in (0, 1):
                save(w["img"] + ("_on.png" if on else "_off.png"), wave_legend(w, on))
        elif w["kind"] == "strip":
            save(w["strip"], steps_strip(w["w"], w["h"]))
    for wd in midi_widgets():
        if wd["kind"] == "pill":
            momentary = wd["param"] in ("Save Left", "Save Right")
            save(wd["img"] + "_on.png", pill_button(wd["text"], not momentary, wd["w"], wd["h"], LIME, sub=wd.get("sub")))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], LIME, sub=wd.get("sub")))
    save("dip_down.png", dip_switch(True, DIP_W, DIP_H))
    save("dip_up.png", dip_switch(False, DIP_W, DIP_H))

    def pill_img(pw, rgba_):
        big = Image.new("RGBA", (pw * SS, VAL_H * SS), (0, 0, 0, 0))
        ImageDraw.Draw(big).rounded_rectangle([0, 0, pw * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=rgba_)
        return downsample(big, pw, VAL_H)

    bg_pedal = draw_pedal_tab()
    bg_dips, bg_midi = draw_dips_tab(), draw_midi_tab()
    # Value slots are printed into the backgrounds (an Image widget under the value label was not drawn on the MPC):
    # a small engraved window in the paint
    for bg, widgets in ((bg_midi, midi_widgets()),):
        for wd in widgets:
            if wd["kind"] == "knob":
                x = wd["cx"] - PILL_W // 2
                y = wd["cy"] - wd["size"] // 2 + wd["size"] + PILL_DY
                bg.alpha_composite(pill_img(PILL_W, (0, 0, 0, 120)), (x, y))
                ImageDraw.Draw(bg, "RGBA").line([(x + 8, y + VAL_H), (x + PILL_W - 8, y + VAL_H)], fill=(255, 255, 255, 26), width=1)
    for n, im in (("bg_pedal.png", bg_pedal), ("bg_dips.png", bg_dips), ("bg_midi.png", bg_midi)):
        im.convert("RGB").save(os.path.join(a.out, n), optimize=True)

    # BENT page: the circuit-bent board (tools/bent_board.py + tools/bent_spec.py)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in face + midi_widgets():
        if skin.baked(wd):
            continue
        if wd["kind"] == "knob":
            name = "knob_%s_%d" % (wd["strip"].split(".")[0], wd["size"])
            cell_defs.setdefault(name, knob_cell_def(wd["strip"], wd["size"]))
        if wd["kind"] == "strip":
            name = "strip_%s" % wd["strip"].split(".")[0]
            cell_defs.setdefault(name, strip_def(wd["strip"], wd["w"], wd["h"], wd["frames"]))
    cell_defs.update(skin.defs(face, INK))
    tui = build_tui({"face": face, "dips": dips_widgets(), "midi": midi_widgets()}, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, bg, wg, qr in (("PEDAL", bg_pedal, face, pedal_qrects(face)),
                                 ("MORE", bg_pedal, face, more_qrects(face)),
                                 ("DIPS", bg_dips, dips_widgets(), [dip_qrect(0)]),
                                 ("MIDI", bg_midi, midi_widgets(), [midi_qrect()])):
            render_preview(bg, wg, assets, qr).convert("RGB").save(os.path.join(a.preview, "Wobblez - %s.png" % name))
            render_preview(bg, wg, assets).convert("RGB").save(os.path.join(a.preview, "Wobblez - %s (clean).png" % name))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Wobblez - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
