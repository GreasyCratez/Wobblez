"""bent_spec.py - Wobblez's BENT page: the tremolo pedal's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Wobblez's board).

The board is an analog tremolo with a digital brain: the class-A boost transistor (Q1) and its bias trim, the tone /
harmonic crossover caps (C7, C8), the LFO op-amp (U1) on its timing cap (C5), the gain cell that does the dipping
(U2) and the microcontroller that runs the knobs (U3). The bends:
  LAMP    a grain-of-wheat bulb taped face-to-face with an LDR    -> the wave dips at once and comes back slowly
  BIAS    a trimpot on Q1's bias                                  -> the boost starved and lopsided: fuzz, sputter
  BLEED   a pot swapped in for the crossover cap                  -> a resonant peak that rides the wave (a wah)
  TOUCH   two brass body contacts on the LFO timing cap           -> the rate wanders and follows you, mains hum gets in
  TICK    a bodge wire from the LFO straight to the output         -> the old tremolo "tick": a thump on every edge
  THROW   the LFO op-amp's gain cranked into the rails             -> every shape squares off
  CAP     three timing caps taped above the switch                 -> the LFO's cap: Stock, Slow (x 1/8), Audio (AM)
  BEND    the toggle that switches all of it in (down = the stock pedal)
Mocha solder mask (the pedal's warm charcoal paint), a swinging metronome in the copper, REV GC-51.

The mocha mask and the metronome are registered here, not in bent_board.py, so that file stays identical in every
plugin (MoodRing's copy is the master).
"""

import math

import bent_board as bb

# ---- Wobblez's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("mocha", dict(sub=(30, 24, 20), pour=(70, 56, 46), hi=(86, 70, 58), hi2=(114, 94, 78),
                                  hatch=(108, 88, 72), panel=(18, 14, 12), line=(228, 218, 204),
                                  dim=(208, 196, 180), edge=(16, 12, 10), bevel=(102, 84, 70)))

_mascot_mask = bb.mascot_mask


def _metronome_mask(kind, x, y, s=1.0):
    """A pyramid metronome, its arm swung out mid-tick, with the swing's arcs beside it (Wobblez's mascot)."""
    if kind != "metronome":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    body = [T(70, 10), T(130, 10), T(168, 150), T(32, 150)]
    d.polygon(bb.pts(body), fill=255)                                                    # the case
    d.polygon(bb.pts([T(84, 28), T(116, 28), T(128, 100), T(72, 100)]), fill=0)          # the window
    d.rectangle(bb.pts([T(24, 150), T(176, 164)]), fill=255)                             # the base
    for k in range(5):                                                                   # the scale in the window
        yy = 38 + k * 13
        d.line(bb.pts([T(98, yy), T(104, yy)]), fill=255, width=bb.PW(2.0 * s))
    # the arm, swung right, with its sliding weight (gold), and the swing arcs (gold)
    piv = T(100, 118)
    a = math.radians(-62)
    tip = (piv[0] + math.cos(a) * 128 * s, piv[1] + math.sin(a) * 128 * s)
    extras.append(([piv, tip], 5.0))
    wx, wy = piv[0] + math.cos(a) * 82 * s, piv[1] + math.sin(a) * 82 * s
    dots.append((wx, wy, 11 * s))
    dots.append((piv[0], piv[1], 6 * s))
    for r, a0, a1 in ((150, -124, -56), (172, -118, -62)):
        arc = [(piv[0] + math.cos(math.radians(t)) * r * s, piv[1] + math.sin(math.radians(t)) * r * s)
               for t in range(a0, a1 + 1, 4)]
        extras.append((arc, 2.0))
    return m, extras, dots


bb.mascot_mask = _metronome_mask

Q1 = (250, 282)       # class-A boost transistor (TO-92)
BIAS = (470, 200)     # bias pot (BIAS)
U2 = (566, 282)       # the gain cell / digital pot that dips the signal
BLEED = (872, 236)    # the pot in place of the crossover cap (BLEED)
TOUCH = (1040, 214)   # the two brass body contacts (TOUCH), wired back to the LFO cap
TICKP = (130, 404)    # where the TICK bodge wire lands (output jack pad)
C5 = (250, 410)       # LFO timing cap
U1 = (420, 410)       # LFO op-amp
GAIN = (540, 432)     # LFO gain trimpot (THROW)
U3 = (904, 300)       # microcontroller (the "digital brain")
LAMP = (112, 226)     # the bulb taped to the LDR (LAMP)


def film_cap(d, x, y, label, w=40, h=22, col=(196, 120, 40)):
    """A boxy film cap, the LFO timing cap."""
    d.rounded_rectangle([bb.P(x - w / 2), bb.P(y - h / 2), bb.P(x + w / 2), bb.P(y + h / 2)], radius=bb.P(4),
                        fill=col, outline=tuple(int(c * 0.5) for c in col), width=bb.PW(1))
    d.line(bb.pts([(x - w / 2 + 4, y - h / 2 + 4), (x + w / 2 - 4, y - h / 2 + 4)]),
           fill=tuple(min(255, c + 60) for c in col), width=bb.PW(1.5))
    d.text((bb.P(x), bb.P(y + 1)), label, font=bb.sys_font("consolab.ttf", 11), fill=(40, 24, 10), anchor="mm")


def to92(d, x, y, label):
    """A TO-92 transistor from above: a half-round black body and three legs."""
    d.chord([bb.P(x - 16), bb.P(y - 16), bb.P(x + 16), bb.P(y + 16)], 180, 360, fill=(24, 22, 24), outline=(70, 68, 72),
            width=bb.PW(1))
    d.rectangle([bb.P(x - 16), bb.P(y - 1), bb.P(x + 16), bb.P(y + 6)], fill=(24, 22, 24))
    for k in (-9, 0, 9):
        bb.leads(d, (x + k, y + 6), (x + k, y + 20), 2)
    d.text((bb.P(x), bb.P(y - 5)), label, font=bb.sys_font("consolab.ttf", 9), fill=(190, 190, 190), anchor="mm")


def parts(d, lyr):
    _ = lyr
    # BIAS: the trimpot on the boost transistor's bias
    bb.pot(d, BIAS[0], BIAS[1], 24, "BIAS")
    to92(d, Q1[0], Q1[1], "2N5089")
    bb.silk_text(d, (Q1[0] - 40, Q1[1] - 34), "Q1", 14)
    bb.electrolytic(d, 340, 226, 13, "C2 10u")
    # the gain cell that dips the signal, and its crossover caps
    bb.dip(d, U2[0], U2[1], 14, 150, 52, ["GAIN CELL", "TREM / HARMONIC"], print_size=13)
    bb.silk_text(d, (U2[0] - 98, U2[1] + 36), "U2", 14)
    bb.film_box(d, 410, 262, 40, 20, "C7")
    bb.film_box(d, 640, 206, 40, 20, "C8")
    # LAMP: a bulb taped to an LDR
    bb.ldr(d, LAMP[0] + 22, LAMP[1], 13)
    bb.led(d, LAMP[0] - 12, LAMP[1], 10, (250, 214, 120))
    # TOUCH: two brass body contacts by the LFO cap
    bb.body_contact(d, TOUCH[0], TOUCH[1])
    bb.body_contact(d, TOUCH[0] + 50, TOUCH[1])
    # BLEED pot in the crossover, TICK landing pad
    bb.trimpot(d, BLEED[0], BLEED[1], 26, 120)
    bb.silk_text(d, (BLEED[0] - 24, BLEED[1] + 20), "BLEED", 12)
    bb.solder_joint(d, TICKP[0], TICKP[1], 8)
    bb.silk_text(d, (TICKP[0] - 16, TICKP[1] + 14), "OUT", 12)
    # the LFO: op-amp, timing cap, gain trim (THROW)
    film_cap(d, C5[0], C5[1], "1u")
    bb.silk_text(d, (C5[0] - 14, C5[1] - 30), "C5", 13)
    bb.dip(d, U1[0], U1[1], 8, 90, 40, ["LFO", "TL072"], print_size=13)
    bb.silk_text(d, (U1[0] - 70, U1[1] - 4), "U1", 14)
    bb.trimpot(d, GAIN[0], GAIN[1], 24, 10)
    bb.silk_text(d, (GAIN[0] - 18, GAIN[1] + 18), "GAIN", 12)
    # the digital brain
    bb.dip(d, U3[0], U3[1], 20, 110, 40, ["MCU", "8-BIT"], print_size=13)
    bb.silk_text(d, (U3[0] + 62, U3[1] - 6), "U3", 14)


def on_tape(d, lyr):
    _ = lyr
    # CAP: three timing caps taped above the switch (Stock, Slow, Audio)
    for x, label, col in ((717, "1u", (196, 120, 40)), (801, "10u", (40, 60, 150)), (885, "1n", (200, 60, 50))):
        film_cap(d, x, 446, label, w=46, h=24, col=col)
        bb.leads(d, (x - 12, 458), (x - 16, 470), 2)
        bb.leads(d, (x + 12, 458), (x + 16, 470), 2)


PRODUCT = "Wobblez"
TABS = ["PEDAL", "MORE", "DIPS", "MIDI", "BENT"]
ACTIVE = 4
DEMO = {"Lamp": (0.45, "45 %"), "Bias": (0.3, "30 %"), "Bleed": (0.0, "Off"), "Touch": (0.25, "25 %"),
        "Tick": (0.35, "35 %"), "Throw": (0.55, "55 %"), "Cap": (0, ""), "Bend": (1, "")}

SPEC = dict(
    mask="mocha",
    title="WOBBLEZ",
    rev="REV GC-51",
    mascot=("metronome", 1046, 300, 0.60),
    seed=51,
    top=[
        dict(kind="knob", param="Lamp", name="Lamp", to=(LAMP[0], 206), pad_dx=LAMP[0] - 23),
        dict(kind="knob", param="Bias", name="Bias", to=(BIAS[0], 176), pad_dx=BIAS[0] - 343),
        dict(kind="knob", param="Bleed", name="Bleed", to=(BLEED[0], 222), pad_dx=BLEED[0] - 663),
        dict(kind="knob", param="Touch", name="Touch", to=(TOUCH[0], 200), pad_dx=TOUCH[0] - 983),
    ],
    bottom=[
        dict(kind="knob", param="Tick", name="Tick", to=(TICKP[0], 396), pad_dx=TICKP[0] - 23),
        dict(kind="knob", param="Throw", name="Throw", to=(GAIN[0], 446), pad_dx=GAIN[0] - 343),
        dict(kind="seg", param="Cap", name="LFO Cap", options=["Stock", "Slow", "Audio"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(BIAS[0] - 20, BIAS[1] + 18), (Q1[0] + 20, Q1[1] - 14)],                         # bias -> Q1
        [(Q1[0] + 20, Q1[1]), (U2[0] - 82, Q1[1])],                                      # Q1 -> gain cell
        [(U2[0] + 82, 270), (640, 270), (660, 250), (BLEED[0] - 14, 250)],              # gain cell -> crossover pot
        [(U2[0] + 82, 296), (U3[0] - 60, 296)],                                          # gain cell <- MCU
        [(C5[0] + 20, C5[1]), (U1[0] - 46, C5[1])],                                      # cap -> LFO
        [(U1[0] + 46, U1[1] - 8), (480, 360), (500, 340), (U2[0] - 40, 340), (U2[0] - 40, U2[1] + 30)],   # LFO -> cell
        [(LAMP[0] + 30, LAMP[1] + 10), (Q1[0] - 24, Q1[1] - 4)],                         # lamp / LDR -> Q1
    ],
    parts=parts,
    tape=[(801, 450, 262, 46, 0.8, 41), (LAMP[0] + 5, LAMP[1], 26, 30, -6.0, 17)],
    on_tape=on_tape,
    wires=[
        ((BIAS[0] + 10, BIAS[1] + 30), (440, 330), (300, 330), (Q1[0] + 4, Q1[1] + 22), (240, 200, 40)),     # bias pot -> Q1 base
        ((TOUCH[0], TOUCH[1] + 12), (900, 320), (500, 320), (C5[0] + 8, C5[1] - 12), (236, 236, 236)),     # touch -> LFO cap
        ((TOUCH[0] + 50, TOUCH[1] + 12), (960, 312), (600, 326), (U1[0] + 30, U1[1] + 22), (236, 236, 236)),   # touch -> LFO
        ((U1[0] - 40, U1[1] + 14), (330, 470), (200, 450), (TICKP[0] + 8, TICKP[1] + 4), (226, 60, 60)),    # TICK: LFO -> out
        ((LAMP[0] + 4, LAMP[1] - 14), (200, 160), (480, 150), (U2[0] - 30, U2[1] - 26), (60, 160, 236)),    # lamp -> gain cell
        ((BLEED[0] - 10, BLEED[1] - 8), (820, 180), (650, 182), (610, 196), (250, 200, 60)),              # bleed -> C8
    ],
    leads=[],
    glue=[(BIAS[0], BIAS[1] + 4, 30, 24)],
    kapton=[(472, 226, 40, 16, -10, 23)],
    sticker=(1210, 252),
    notes=[
        (90, 150, "hot lamp", 19, -3),
        (500, 140, "starve it", 20, 3),
        (838, 160, "make it wah", 19, -2),
        (1090, 160, "touch here", 20, 4),
        (40, 450, "tick tock", 21, -6),
        (434, 458, "throw it", 20, -3),
        (690, 390, "swing speed", 19, -4, bb.PAINT_RED),
        (1120, 448, "flip it", 20, -5),
    ],
    arrows=[[(112, 440), (130, 428), (150, 420)]],
    circles=[(U2[0], U2[1], 100, 48)],
    skulls=[(1222, 172, 10)],
    stars=[(40, 186), (1244, 446)],
    tag=(980, 420),
    legend=(604, 352),
)
