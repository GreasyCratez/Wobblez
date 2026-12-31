# Wobblez

![Wobblez](docs/screenshots/wobblez.png)

Wobblez is a harmonic tremolo insert effect for standalone Akai MPCs (Gravitas-style), with our own auto-pan and a
tempo-synced stepped gate.

The PEDAL page shows the pedal face: six knobs, three toggles, two footswitches and a preset toggle. Beside it, our
"outside the box" panel adds PAN (auto-pan), STEPS (a stepped gate, eight patterns and Random), SMOOTH and SYNC (lock
to the MPC's tempo). The other pages hold the 16 dip switches, MIDI and tempo settings, and a BENT page with seven
circuit bends. Every knob value is the 0 to 127 value of the original pedal's knob.

Not affiliated with or endorsed by the makers of the original hardware.

**Status:** 0.2.0 (2026-12-22): new 3D look; sound, parameters and Q-Links unchanged; tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-22. Earlier, 0.1.3 (2026-12-20): BENT page only: the Greasy.wtf mark replaces the old crate logo. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-20: the content is the same as 0.1.2 (skin art on the BENT page only), which was tested on the Key 61 on 2026-12-12. Earlier, 0.1.2 (2026-12-12): picking a preset now moves the on-screen knobs. Earlier, 0.1.1 (2026-12-10): skin only: the status LEDs glow when on and stay dark when off, so a footswitch's state reads at a glance (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged), released on GitHub 2026-12-10; tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.

**Earlier status: 0.1.0, released 2026-12-09.** Tested on the MPC Key 61 (MPC OS 3.10.1.12); the released zips carry the
same bytes as the copy on the Key 61. Not tried on an MPC Sample or a 64-bit MPC yet.

## Requirements

* An MPC with MPC OS 3.10.1 or later.
* On the MPC, set **Preferences > Enhancements (Beta) > Enable Enhancements** and **External Plugin Support**.

## Install

1. Download `Wobblez-<version>-mpc-sdk.zip` from [Releases](https://github.com/GreasyCratez/Wobblez/releases), unzip
   it, and copy the folder `GreasyCratez - VST - Wobblez` into the folder `VST2 Plugins` at the root of an MPC drive.
   (Or install it from the [OpenMPC](https://open-mpc.github.io/) Plugin Manager once it is listed there.)
2. Restart the MPC.
3. Add Wobblez as an insert effect: **External VST Plugins > GreasyCratez > Wobblez**.

To remove Wobblez, delete the folder.

## MPC Sample (Knob FX)

Wobblez also runs on the MPC Sample as a Knob FX. You need firmware 1.4.0 or later. Set **MIDI Config > Dev
Enhancements (Beta) > Custom Plug-In Support**. Install Wobblez through the microSD card in SD Card Access mode. The
MPC Sample shows no plugin pages. The other controls keep the values of the loaded program.

| Knob | Without Shift | With Shift |
|---|---|---|
| 1 | Depth | Sway |
| 2 | Rate | S B H (mode) |
| 3 | Tone | Steps |

## The controls

| Control | What it does |
|---|---|
| DRIVE (RAMP) | Clean boost, -12 to +12 dB, noon = unity. |
| VOLUME | Output level; full = unity. |
| TONE | Noon flat, left darker, right brighter. |
| RATE | 0.15 to 18 Hz. TAP sets it too. |
| DEPTH | How far the wave dips. Full = silence (S) or one band fully gone (H). |
| SWAY | Where the rise ends: left = fast rise, slow fall; right = the reverse. In STEPS mode: how long each step is open. |
| 1 2 4 / S B H | With the MODE dip on (out of the box): S standard, B both, H harmonic. With it off: taps per cycle. |
| Shape toggles | The rise (sine, triangle, square) and the fall (square, triangle, sine). |
| TAP, BYPASS | The footswitches. The preset toggle recalls the L or R slot (save them on the MIDI page). |
| PAN (ours) | The right side runs up to half a cycle late: full = auto-pan. With STEPS, open steps ping-pong. |
| STEPS (ours) | Off (the wave), Chop, Offbeat, Dotted, Gallop, Clave, Tresillo, Half Time, Random. One step per cycle. |
| SMOOTH (ours) | Edge softness, 0.7 to 60 ms. |
| SYNC (ours) | MPC: the wave locks to the song position at CLOCK DIV while the MPC plays. |
| Dip switches | Ramp / expression targets, Bounce, Mode, MoToByp; rise / fall per target, tap control, division, sweep. |

23 programs, from Init through harmonic, choppy, panned and synced gates to five Bent programs. Every program is
level-matched to the dry signal (-4.2 to -0.6 dB).

## Pages and Q-Links

Touch a control to put its Q-Link bank on the four Q-Link knobs. Each bank is one column of the screen, top to bottom.

| Page | Bank 1 | Bank 2 | Bank 3 | Bank 4 |
|---|---|---|---|---|
| PEDAL | Drive, Rate, 1 2 4 | Volume, Depth, Shape A | Tone, Sway, Shape B | Pan, Steps, Smooth, Sync |
| MORE | Ramp, Clock Div, Expression, Exp | Tap, Preset, Bypass | | |
| DIPS | Sweep, Division, Control, Sway | Depth, Rate, Tone, Volume (rise / fall) | MoToByp, Mode, Bounce, Sway | Depth, Rate, Tone, Volume (on / off) |
| MIDI | Expression, Clock Div, MIDI Ch | | | |
| BENT | Lamp, Bias, Bleed, Touch | Tick, Throw, Cap, Bend | | |

DIPS banks read left to right along the strip; BENT banks are its two rows of four.

| PEDAL | MORE | DIPS |
|---|---|---|
| ![PEDAL](docs/skin-preview/Wobblez%20-%20PEDAL.png) | ![MORE](docs/skin-preview/Wobblez%20-%20MORE.png) | ![DIPS](docs/skin-preview/Wobblez%20-%20DIPS.png) |

| MIDI | BENT |
|---|---|
| ![MIDI](docs/skin-preview/Wobblez%20-%20MIDI.png) | ![BENT](docs/skin-preview/Wobblez%20-%20BENT.png) |

## What works, what does not

* Heard on an MPC Key 61 (MPC OS 3.10.1.12, 2026-12-09). The feature-by-feature checks were done on the computer.
* Works (tested on the computer): all three modes, both shape halves, sway, tap, ramping and bounce, expression,
  preset slots, MPC tempo lock, steps, pan, every bend; bit-exact bypass; state round trip.
* MoToByp is stored but does nothing: a touch screen has no momentary footswitch hold.
* The CC map on the MIDI page is our reading, not checked against the pedal's MIDI manual ([docs/CC-MAP.md](docs/CC-MAP.md)).
  An MPC effect gets no MIDI, so the map is for copying settings to a real pedal.
* CPU: about 0.3 % of one desktop core per instance. Not measured on an MPC yet.

## Build from source

Put this folder in `plugins/Wobblez` of [Akai's MPC Plugin SDK](https://github.com/inmusic-software/mpc-plugin-builder-sdk).
Run `python tools/build_all.py` (Python with Pillow and numpy).

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT, see [LICENSE](LICENSE). All DSP is original. The skin uses Barlow Semi Condensed, Montserrat and Sedgwick Ave
(SIL Open Font License, [tools/fonts/](tools/fonts/)). Engineering notes: [docs/DESIGN.md](docs/DESIGN.md).

## Changes

* **0.2.0** (2026-12-22): the PEDAL and MORE pages in 3D: the pedal and its outboard panel on a wooden desk, spun-metal knobs, bigger print, glass value windows. Sound, parameters, Q-Links unchanged. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-22.
* **0.1.3** (2026-12-20): BENT page: the Greasy.wtf mark replaces the old crate logo. Sound, parameters, Q-Links unchanged.
* **0.1.2** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-10): The status LED now glows when the pedal is on and stays dark when it is off, so the
  footswitch's state reads at a glance on the MPC screen. Skin only: sound, parameters and Q-Links unchanged.
* **0.1.0** (2026-12-09): First release: pedal face, harmonic / standard / both, auto-pan, stepped gate with MPC tempo
  lock, 16 dip switches, preset slots, tap, ramping, expression, BENT page, 23 programs.
