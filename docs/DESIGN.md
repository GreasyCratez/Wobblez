# Wobblez engineering notes

Sources: the Gravitas user manual (Chase Bliss Audio, the pedal manual PDF), and product photos of the pedal (front,
angled, back edge with the dip switches). Only facts come from them: controls, toggles, dip functions, layout,
colours. The pedal's MIDI manual was not read: the CC map is our own reading (see [CC-MAP.md](CC-MAP.md)). All code
and art are original. Wobblez adds three things the pedal does not have: auto-pan (PAN), a stepped gate (STEPS) and a
lock to the MPC's tempo (SYNC).

## Files

| File | Contents |
|---|---|
| `src/wobble_engine.h` | The DSP, with no framework: two-half wave, S / B / H gain cells, tone, boost, steps, pan, ramper, bends. |
| `src/wobble_params.h` | The parameter order (47 parameters, frozen once released) and the CC map. |
| `src/Wobblez.cpp` | Parameters, tap, ramping and expression, MPC tempo, preset slots, 23 programs, value text. |
| `tests/dsp_test.cpp` | 13 DSP checks (`python tools/build_all.py test`). |
| `tools/make_skin.py` | The skin from code. One layout table makes TUI.json, Q-Links.json and the previews. |
| `tools/bent_board.py` | The family's shared BENT board drawer, identical to the master copy. Do not edit it here. |
| `tools/bent_spec.py` | This plugin's board: parts, wires, notes, the mocha mask and the metronome mascot. |

## Engine

* **Wave.** Each cycle has two halves: the rise with SHAPE A (sine, triangle, square) and the fall with SHAPE B
  (square, triangle, sine, mirrored like the pedal's right toggle). SWAY moves the split between 0.05 and 0.95 of the
  cycle. The sine is a polynomial. There is no transcendental call per sample.
* **Modes** (the 1 2 4 toggle with the MODE dip on, as on the pedal):
  * **S** standard: one gain cell on the whole signal.
  * **H** harmonic: a Linkwitz-Riley crossover at 600 Hz (low + high sum back to an all-pass), the two bands
    modulated in anti-phase (tested: envelope correlation -1.000).
  * **B** both: harmonic, with a standard cell at 0.45 x DEPTH on top.
* **TONE.** A complementary 1-pole split at 900 Hz. Noon is transparent, left is darker, right is brighter.
* **DRIVE.** A clean boost of -12 to +12 dB with a soft, slightly asymmetric knee. Noon is unity.
* **VOLUME.** Square-law taper, full = unity (the pedal wants it dimed).
* **SMOOTH** (ours). The wave is slewed by 0.7 to 60 ms, so squares and steps do not click (tested: the largest
  one-sample gain step at SMOOTH 0 is under 0.02).
* **Level make-up.** The wave takes away RMS. Wobblez gives back 72 % of the loss (in dB), from the wave as drawn
  (depth, shapes, sway, mode, steps, pan ping-pong). It is recomputed only when those change, never per sample.
* **STEPS** (ours). Eight 16-step patterns plus Random. One step per wave cycle; SWAY sets the open part of each
  step (10 to 95 %). With PAN up, the open steps ping-pong between the sides (every other *open* step, so offbeat
  patterns still alternate).
* **PAN** (ours). The right channel's wave runs up to half a cycle late. Full = auto-pan (tested: correlation -1.000).
* **SYNC** (ours, "MIDI Clock: Follow"). The wave's phase is set from the MPC song position at CLOCK DIV beats per
  cycle while the transport plays, so steps land on the grid. Free running otherwise.
* **Bypass.** The engage gain moves smoothly and then snaps to exactly 0 or 1. Bypass is bit-exact (tested).

## Ranges

The manual gives no numbers. Wobblez uses these values:

| Control | Range | Note |
|---|---|---|
| RATE | 0.15 Hz to 18 Hz, exponential | |
| DEPTH | 0 to full | Full = silence at the dip (S), or one band fully gone (H). |
| SWAY | split 0.05 to 0.95 | Noon = even rise and fall. |
| DRIVE | -12 dB to +12 dB | Noon unity. |
| RAMP | 20 s to 0.1 s | The same range as the other GreasyCratez pedals. |
| Tap | 1, 2 or 4 (3, 6 or 8) cycles per tap | With the MODE dip on, taps count 1 (or 3), as the manual says. |
| MoToByp | stored, no effect | A touch screen has no momentary footswitch hold. BYPASS latches. |

## Threads and realtime

* Wobblez never calls the host, never writes its own parameters and starts no threads.
* `prepare()` and `reset()` only set a flag. The engine resets at the start of the next block, on the audio thread.
* TAP and SAVE L / SAVE R act on each change of their parameter. Nothing has to reset them.
* The preset toggle plays the stored values until their control moves (held values, audio thread only).
* No allocation, lock or I/O in `process()`.

## BENT page

Seven bends and the Bend toggle. Each operates only when `bend && knob > 0`; with Bend down the output is bit for bit
the stock one (tested at three base settings). All bends at full stay bounded (tested).

| Bend | Algorithm |
|---|---|
| Lamp | A slow lamp / LDR on the wave: quick to dip, slow to recover (10 to 600 ms). |
| Bias | The clean boost starved and biased cold: lopsided rails, sputter. |
| Bleed | The crossover cap bleeding: a resonant peak that rides the wave. |
| Touch | Body contacts on the LFO: the rate wanders and follows the input level, a little hum. |
| Tick | The wave leaks into the audio: the old tremolo "tick", a thump on every edge. |
| Throw | The LFO overdriven into its rails: every shape squares off. |
| Cap | The LFO's timing cap: Stock, Slow (x 1/8) or Audio rate (amplitude modulation). |

## Face

Photo vs ours, from `briefs/Wobblez-ref/photo_front.jpg` (studio) and `cme1.jpg` (natural light), checked with
`face_compare.py` over four look-and-fix rounds.

| Part | Real pedal | Wobblez |
|---|---|---|
| Enclosure | Upright 1590B-size box, warm charcoal powder coat, red dip banks peeking over the top edge | The same, with a fine grain. Colour is between the studio shot (~58,54,49) and natural light (~88,84,82). |
| Proportions | About 0.52 wide : 1 tall | 0.60 : 1. The MPC screen is 628 px tall, and the value readouts under each knob need room. |
| Knobs | Knurled chrome skirt, bright bevel, dark spun conic top, a white pointer in a slot from the rim to near the centre | Drawn the same way, 300 degree sweep. |
| Knob labels | White grotesque, small, DRIVE (RAMP) on two lines | White Barlow Semi Condensed 17 px (house minimum), DRIVE (RAMP) on one line. Value pills under each knob (ours). |
| Toggles | Mini toggles on knurled ring nuts over hex nuts; legend printed below | The same; the legend (1 2 4 / (3 6 8) / (S B H) and the wave icons) is part of each toggle's cell, so the Q-Link frame never cuts it. |
| Shape box | A pale lime outline round DEPTH, SWAY and the two shape toggles, titled with the maker's trademark | The same box and colour; the title is ours ("Wobble" "Shape", one word per column so no frame crosses it). |
| Jacks | Large nuts standing out of both sides, rotated labels TAP/MIDI, EXP/CV, OUT, IN | The same. |
| Wordmark | The maker's 70s lowercase display wordmark, cool white, with "analog tremolo" under it in lime | **The spin:** our lowercase "wobblez", drawn from geometry in the same weight and contrast, each letter riding a tremolo wave. "harmonic tremolo" under it in lime. |
| LEDs | Three LEDs in dark bezels above TAP / centre / BYPASS | The same; TAP amber, centre amber when a preset slot is recalled, BYPASS red. |
| Footswitches | Two chrome footswitches with big hex nuts, a preset toggle between them | The same. |
| Maker's mark | A thin lime line with a small waveform burst between the footswitches | Our record crate on a wobbling lime line, GREASYCRATEZ under it. |

What still differs: the box is wider for its height (screen height), and the labels are a little larger (the house
minimum for text read while playing).

## Skin

* PEDAL and MORE share one screen: the face on the left, our "outside the box" panel on the right (MOVE: pan, steps,
  smooth, sync; HIDDEN: ramp, clock div, expression; the MODE pills; the STEPS display; a one-cycle diagram).
* Q-Link banks, `"Bank Direction": "Column"` everywhere but BENT:
  * PEDAL: A Drive / Rate / 1 2 4, B Volume / Depth / Shape A, C Tone / Sway / Shape B, D Pan / Steps / Smooth / Sync.
  * MORE: E Ramp / Clock Div / Expression / Exp; F Tap / Preset / Bypass (the footswitch strip).
  * DIPS: four banks of four adjacent switches, left to right as on the back edge.
  * MIDI: one bank (Expression, Clock Div, MIDI Ch).
  * BENT: the family's shared board, two rows of four, `"RowTopDown"`.
* No Q-Link frame crosses baked lettering (checked in the framed previews).

## 3D face (0.2.0, 2026-12-22)

Skin only; `skins/Q-Links.json` is byte-identical to 0.1.3's. PEDAL and MORE are now one baked page (`bg_pedal.png`; the old
second background only dimmed one of the words Move / Hidden): `tools/face3d.py` holds the artwork and the flat positions,
`tools/stomp3d/` is the family kit (its README has the loop), `tools/chassis/` the checked-in results. Re-bake with
`python tools/stomp3d/bake.py` (Blender 5.1); `build_all.py` never needs Blender. The current choice under each toggle
(1 2 4, the wave icons, FREE / MPC) lights up as a pill and can be touched; (3 6 8) and (S B H) are printed in the same three
columns, because the MODE and tap dips decide which row counts. Each knob pointer ends inside the cap. The baked LEDs glow by themselves, so `build_all.py` no longer runs `led_glow.py`.
The S / B / H keys are real keys, the STEPS lamps sit behind baked glass. Kit additions (this copy): knob styles take `lip`
(a bright ring round the cap; the pointer then stays on the cap) and `spin` (lathe-turned sheen), keys take `pure`, `skin.preview` knows one-key-per-choice sets.

## CPU

About 0.3 % of one desktop core per stereo instance (host simulator and DSP test; mode B, pan and two bends).
Not measured on an MPC.
