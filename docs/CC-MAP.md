# Wobblez CC map

**Our reading, unverified.** The pedal's MIDI manual was not read. These numbers follow the layout the same maker uses
on its other pedals (knobs on CC 14 to 21 in panel order, tap 93, expression 100, bypass 102). Check them against the
pedal's own MIDI manual before you drive a real pedal with them. The map is in `src/wobble_params.h` (`kCC`) and on
the MIDI page of the skin.

Each knob value in Wobblez is the 0 to 127 value the pedal would read, so a setting can be copied by hand. An MPC
effect plugin gets no MIDI, so Wobblez itself does not respond to these CCs: on the MPC, use Q-Links or automation.

| Plugin parameter | CC | Values | Note |
|---|---|---|---|
| Drive | 14 | 0-127 | RAMP is its second function on the pedal. |
| Volume | 15 | 0-127 | |
| Tone | 16 | 0-127 | |
| Rate | 17 | 0-127 | |
| Depth | 18 | 0-127 | |
| Sway | 19 | 0-127 | |
| Ramp (hidden) | 20 | 0-127 | |
| Clock Div | 21 | 0-8 | The plugin's choice index. |
| MIDI Clock | 51 | 0 ignore, 127 follow | |
| Tap | 93 | any value | One tap per message. |
| Expression | 100 | 0-127 | |
| Engage (BYPASS) | 102 | 0 bypass, 127 on | |

No CCs for the toggles, the preset toggle or the dip switches in this reading. Default MIDI channel 2 (also unverified).
