// wobble_params.h - Wobblez parameter list and its map onto the tremolo pedal's MIDI CCs.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// Every knob parameter holds the pedal's own MIDI value (0..127). The Gravitas MIDI manual was not available when
// this was written: the CC numbers below follow the family's MIDI charts (the Warped Vinyl HiFi chart: the six face
// knobs on CC 14-19 top-left to bottom-right, ramp 20, clock division 21, MIDI clock 51, tap 93, expression 100,
// bypass 102). Marked "our reading" in docs/CC-MAP.md until checked against the pedal's own chart.

#pragma once

namespace wbp {

enum P
{
    // --- param 0: the VOLUME knob (the host nudges parameter 0 on every load: a level knob is harmless) ---------
    kVolume,
    // --- the pedal face, top to bottom, left to right (the knob rows of the real panel) ------------------------
    kDrive, kTone,                             // top row: DRIVE (RAMP), [VOLUME above], TONE
    kRate, kDepth, kSway,                      // second row: RATE, DEPTH, SWAY
    kTapDiv, kShapeA, kShapeB,                 // toggles: 1 2 4 (3 6 8) (S B H), the two ModuShape-style wave halves
    kTap, kPreset, kEngage,                    // bottom: TAP footswitch, preset toggle, BYPASS footswitch
    // --- outside the box (ours): movement and the hidden functions -------------------------------------------------
    kRamp,                                     // DRIVE's other job: ramp / bounce time (CC 20)
    kPan,                                      // auto-pan: the right channel's wave runs up to half a cycle behind
    kSteps,                                    // the stepped gate: a 16-step pattern replaces the wave
    kSmooth,                                   // edge softness of the square halves and the gate steps
    kExpression, kExpActive,                   // the virtual expression pedal (CC 100); plugged in or not
    kMidiClock,                                // follow the MPC's tempo (CC 51)
    // --- dip switches: ON/OFF bank (ramp / expression targets + modes), RISE/FALL bank -----------------------------
    kDipVolume, kDipTone, kDipRate, kDipDepth, kDipSway, kDipBounce, kDipMode, kDipMoToByp,
    kDirVolume, kDirTone, kDirRate, kDirDepth, kDirSway, kDipTapCtl, kDipTapDiv3, kDipSweep,
    // --- MIDI / misc --------------------------------------------------------------------------------------------
    kClockDiv, kMidiCh, kSaveL, kSaveR,
    // --- BENT page: circuit bends, all inert while Bend is down -----------------------------------------------------
    kBLamp, kBBias, kBBleed, kBTouch, kBTick, kBThrow, kBCap, kBend,
    kNumParams
};

// CC number per parameter (-1 = plugin only, no pedal CC). Our reading, see the header comment.
constexpr int kCC[kNumParams] = {
    15,                 // Volume
    14, 16,             // Drive, Tone
    17, 18, 19,         // Rate, Depth, Sway
    -1, -1, -1,
    93, -1, 102,
    20,
    -1, -1, -1,
    100, -1,
    51,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    21, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
};

}  // namespace wbp
