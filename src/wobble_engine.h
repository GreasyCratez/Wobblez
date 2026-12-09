// wobble_engine.h - Wobblez DSP: a standard / harmonic tremolo with a two-half "ModuShape"-style wave, modelled on
// the Chase Bliss Gravitas, plus our own auto-pan and tempo-synced stepped gate.
//
// SPDX-License-Identifier: MIT
//
// Header-only and free of the plugin framework so tests/dsp_test.cpp can drive it directly. Knob values are the
// pedal's MIDI values (0..127 floats). All DSP is original.
//
// Signal path, per channel (the pedal is mono; the MPC hands us stereo, so both channels run the same circuit, the
// right one with its wave shifted by PAN):
//
//   in -> x DRIVE (clean boost, -12..+12 dB, a soft class-A-style knee only on hot signals)
//      -> TONE (noon transparent: a complementary 1-pole split at 900 Hz, CCW darker, CW brighter)
//      -> STANDARD: x (1 - DEPTH x (1 - wave))                        ... MODE S
//         HARMONIC: Linkwitz-Riley split at 600 Hz, low band x (1 - DEPTH x (1 - wave)),
//                   high band x (1 - DEPTH x wave): the bands swap places each cycle     ... MODE H
//         BOTH:     the harmonic split and a standard dip at 0.45 x DEPTH, together        ... MODE B
//      -> x level make-up (60 % of the RMS the wave takes away, in dB) -> x VOLUME -> soft ceiling -> BYPASS (10 ms fade)
//
// The wave ("ModuShape"): each cycle is two halves. The first half rises from quiet to loud with SHAPE A (sine,
// triangle or square), the second falls back with SHAPE B (square, triangle or sine: the second toggle's order is
// mirrored on the pedal). SWAY moves the split between the halves: counter-clockwise rises fast and falls slowly,
// noon is symmetric, clockwise rises slowly and falls fast. RATE sets the speed (0.15..18 Hz), unless tap tempo or the
// MPC's tempo sets the period. SMOOTH (ours) rounds the edges: square halves and gate steps never click.
//
// STEPS (ours): a 16-step pattern replaces the wave. One step per wave cycle (so RATE, tap and CLOCK DIV set the step
// length), SWAY sets how long each step stays open, DEPTH how far a closed step dips. With PAN up, the open steps
// ping-pong between the channels.
//
// BENT page: circuit bends (LAMP, BIAS, BLEED, TOUCH, TICK, THROW, CAP). They draw from their own random generator
// and every one of them is skipped while BEND is down (or its knob is at 0), so the stock output never changes
// (tests/dsp_test.cpp checks it bit for bit).

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace wbl {

constexpr float kPi = 3.14159265358979f;
constexpr int kCtl = 16;                            // control-rate block (samples)
constexpr int kNumPatterns = 9;                     // STEPS: Off + 8 patterns

enum Shape { kSine = 0, kTri = 1, kSquare = 2 };
enum Mode { kStandard = 0, kBoth = 1, kHarmonic = 2 };

// ----------------------------------------------------------------------------------------------------------------
// Value maps (the manual gives no numbers; see docs/DESIGN.md "Ranges")
// ----------------------------------------------------------------------------------------------------------------
inline float clamp127(float v) { return std::clamp(v, 0.0f, 127.0f); }
inline float n127(float v) { return clamp127(v) / 127.0f; }
// RATE: 0.15 Hz .. 18 Hz, exponential ("can get super fast").
inline float rateHz(float v) { return 0.15f * std::pow(18.0f / 0.15f, n127(v)); }
inline float rateKnobFor(float hz) { return 127.0f * std::log(std::clamp(hz, 0.15f, 18.0f) / 0.15f) / std::log(18.0f / 0.15f); }
// SWAY: where the rise ends and the fall begins, 0.05 .. 0.95 of the cycle (noon = 0.5, a symmetric wave).
inline float swaySplit(float v) { return 0.5f + 0.45f * (clamp127(v) - 64.0f) / (v < 64.0f ? 64.0f : 63.0f); }
// STEPS: how long an open step stays open, 10 % .. 95 % of the step (SWAY's job in step mode; noon about 53 %).
inline float stepDuty(float v) { return 0.10f + 0.85f * n127(v); }
// RAMP (DRIVE's other job): one ramp / bounce half-cycle from 20 s (0) down to 0.1 s (127), the family's way.
inline double rampSec(float v) { return 20.0 * std::pow(0.1 / 20.0, (double)n127(v)); }
// DRIVE: -12 .. +12 dB of clean boost, noon unity.
inline float driveDb(float v) { return (clamp127(v) - 64.0f) / 64.0f * 12.0f; }
inline float driveGain(float v) { return std::pow(10.0f, driveDb(v) / 20.0f); }
// VOLUME: square-law taper, full = unity (the manual: "it should pretty much always be dimed").
inline float volumeGain(float v) { const float s = n127(v); return s * s; }
// SMOOTH: edge time constant 0.7 ms .. 60 ms.
inline float smoothSec(float v) { return 0.0007f * std::pow(60.0f / 0.7f, n127(v)); }
// BENT LAMP: the slow side of the lamp / LDR, 10 ms .. 600 ms.
inline float lampSec(float v) { return 0.010f * std::pow(60.0f, n127(v)); }

// The 16-step patterns (bit k = step k, step 0 on the downbeat). Pattern 8 (Random) is drawn per step.
inline uint16_t stepMask(int p)
{
    static const uint16_t kMasks[kNumPatterns] = {
        0xFFFF,  // 0 Off (unused)
        0xFFFF,  // 1 Chop       x x x x x x x x x x x x x x x x
        0xAAAA,  // 2 Offbeat    . x . x . x . x ...
        0x4925,  // 3 Dotted     x . . x . . x . . x . . x . x .   (groups of three)
        0xDDDD,  // 4 Gallop     x . x x x . x x ...
        0x1449,  // 5 Clave      x . . x . . x . . . x . x . . .   (3-2 son clave)
        0x4949,  // 6 Tresillo   x . . x . . x . x . . x . . x .
        0x1111,  // 7 Half Time  x . . . x . . . x . . . x . . .
        0xFFFF,  // 8 Random
    };
    return kMasks[std::clamp(p, 0, kNumPatterns - 1)];
}

// ----------------------------------------------------------------------------------------------------------------
// Small helpers
// ----------------------------------------------------------------------------------------------------------------
struct Rng
{
    uint32_t s = 0x9E3779B9u;
    explicit Rng(uint32_t seed = 0x9E3779B9u) : s(seed ? seed : 1u) {}
    float next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s >> 8) * (1.0f / 8388608.0f) - 1.0f; }   // -1..1
    float uni() { return 0.5f * next() + 0.5f; }
};

// sin(pi/2 x) for x in 0..1 (polynomial, < 1e-5 error): no transcendental calls in the sample loop.
inline float sinQ(float x)
{
    const float x2 = x * x;
    return x * (1.5707963f - x2 * (0.6459640f - x2 * (0.0796926f - 0.0046817f * x2)));
}

// tanh-like saturation, rational: exact 0, slope 1 at 0, never above 1.
inline float satR(float x)
{
    x = std::clamp(x, -3.0f, 3.0f);
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}

// Linear below 0.8, then rounds off to a ceiling of 1 (the output's safety; transparent at normal levels).
inline float ceilClip(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.8f) return x;
    const float y = 0.8f + 0.2f * satR((a - 0.8f) * 5.0f);
    return x < 0.0f ? -y : y;
}

// The clean boost's knee: linear up to 0.7 (positive) / 0.6 (negative), then a soft, slightly asymmetric round-off
// (a class-A stage gives a little even-order warmth when pushed). Ceiling 1.0 / 0.95.
inline float boostSat(float x)
{
    if (x >= 0.0f) return x <= 0.7f ? x : 0.7f + 0.3f * satR((x - 0.7f) * 3.3f);
    return x >= -0.6f ? x : -0.6f - 0.35f * satR((-x - 0.6f) * 2.9f);
}

struct BqC { float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f, a1 = 0.0f, a2 = 0.0f; };
struct Bq
{
    float z1 = 0.0f, z2 = 0.0f;
    float run(float x, const BqC& c)
    {
        const float y = c.b0 * x + z1;
        z1 = c.b1 * x - c.a1 * y + z2;
        z2 = c.b2 * x - c.a2 * y;
        return y;
    }
    void clear() { z1 = z2 = 0.0f; }
};

// RBJ cookbook
inline BqC bqLowpass(float f, float q, float fs)
{
    f = std::clamp(f, 10.0f, 0.45f * fs);
    const float w = 2.0f * kPi * f / fs, c = std::cos(w), al = std::sin(w) / (2.0f * q), a0 = 1.0f + al;
    BqC r; r.b0 = 0.5f * (1.0f - c) / a0; r.b1 = (1.0f - c) / a0; r.b2 = r.b0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al) / a0;
    return r;
}
inline BqC bqHighpass(float f, float q, float fs)
{
    f = std::clamp(f, 5.0f, 0.45f * fs);
    const float w = 2.0f * kPi * f / fs, c = std::cos(w), al = std::sin(w) / (2.0f * q), a0 = 1.0f + al;
    BqC r; r.b0 = 0.5f * (1.0f + c) / a0; r.b1 = -(1.0f + c) / a0; r.b2 = r.b0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al) / a0;
    return r;
}
inline BqC bqPeak(float f, float q, float gainDb, float fs)
{
    f = std::clamp(f, 20.0f, 0.45f * fs);
    const float A = std::pow(10.0f, gainDb / 40.0f);
    const float w = 2.0f * kPi * f / fs, c = std::cos(w), al = std::sin(w) / (2.0f * q), a0 = 1.0f + al / A;
    BqC r; r.b0 = (1.0f + al * A) / a0; r.b1 = -2.0f * c / a0; r.b2 = (1.0f - al * A) / a0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al / A) / a0;
    return r;
}

// Smooth random: smoothstep glides between random points at random intervals. -1..1
struct SmoothRnd
{
    float a = 0.0f, b = 0.0f, ph = 1.0f, inc = 0.0f;
    float step(Rng& r, float lenMin, float lenMax, float rate)
    {
        ph += inc;
        if (ph >= 1.0f)
        {
            ph = std::min(ph - 1.0f, 0.999f);
            a = b; b = r.next();
            inc = 1.0f / (std::max(0.001f, lenMin + (lenMax - lenMin) * r.uni()) * rate);
        }
        const float t = ph;
        return a + (b - a) * t * t * (3.0f - 2.0f * t);
    }
    void reset() { a = b = 0.0f; ph = 1.0f; inc = 0.0f; }
};

// Quadrature sine oscillator (no sin() per sample): the TOUCH hum.
struct QuadOsc
{
    float c = 1.0f, s = 0.0f, k1 = 1.0f, k2 = 0.0f;
    void setHz(float hz, float fs) { const float w = 2.0f * kPi * hz / fs; k1 = std::cos(w); k2 = std::sin(w); }
    float run()
    {
        const float nc = c * k1 - s * k2, ns = c * k2 + s * k1;
        const float g = 1.5f - 0.5f * (nc * nc + ns * ns);   // keep the amplitude at 1
        c = nc * g; s = ns * g;
        return s;
    }
};

// One half of the wave: progress u 0..1 -> 0..1 with the given shape.
inline float halfShape(int shape, float u)
{
    if (shape == kSquare) return 1.0f;                       // straight to the far end (SMOOTH rounds the edge)
    if (shape == kTri) return u;
    const float s = sinQ(u);                                 // sine: (1 - cos(pi u)) / 2 = sin^2(pi u / 2)
    return s * s;
}

// The wave at phase 0..1: 0 (quiet) .. 1 (loud). Rises over [0, split) with shape A, falls over [split, 1) with B.
inline float waveAt(float ph, float split, int shapeA, int shapeB)
{
    if (ph < split) return halfShape(shapeA, ph / split);
    return 1.0f - halfShape(shapeB, (ph - split) / (1.0f - split));
}

// ----------------------------------------------------------------------------------------------------------------
// Settings for one block (host rate). Knobs are 0..127 pedal values, after ramping / expression.
// ----------------------------------------------------------------------------------------------------------------
struct Settings
{
    float volume = 127, drive = 64, tone = 64, rate = 64, depth = 64, sway = 64;
    int shapeA = kSine, shapeB = kSine;                     // per half: kSine / kTri / kSquare
    int mode = kStandard;                                   // kStandard / kBoth / kHarmonic
    bool engage = true;
    float pan = 0, smooth = 40;
    int steps = 0;                                          // 0 = the wave, 1..8 = a step pattern
    double periodSec = 0.0;                                 // > 0: tap tempo / MPC tempo sets the cycle (step) length
    double lockCycles = -1.0;                               // >= 0: the MPC's song position, in cycles (steps)
    bool direct = false;                                    // expression sets the wave position directly ("whammy")
    float directPos = 0.0f;                                 // 0..1
    // BENT page
    bool bend = false;
    float bLamp = 0, bBias = 0, bBleed = 0, bTouch = 0, bTick = 0, bThrow = 0;
    int bCap = 0;                                           // 0 Stock, 1 Slow (x 1/8), 2 Audio
};

// ----------------------------------------------------------------------------------------------------------------
// Engine
// ----------------------------------------------------------------------------------------------------------------
class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        // fixed filters: the TONE split and the harmonic crossover (Linkwitz-Riley 4th order = two Butterworths)
        toneA_ = 1.0f - std::exp(-2.0f * kPi * 900.0f / fs_);
        xLp_ = bqLowpass(600.0f, 0.70710678f, fs_);
        xHp_ = bqHighpass(600.0f, 0.70710678f, fs_);
        tickA_ = 1.0f - std::exp(-2.0f * kPi * 90.0f / fs_);
        dcA_ = 1.0f - std::exp(-2.0f * kPi * 12.0f / fs_);
        reset();
    }

    void reset()
    {
        phase_ = 0.0;
        cyc_ = 0;
        for (Ch& c : ch_) c = Ch{};
        lockPending_ = false;
        engageG_ = s_.engage ? 1.0f : 0.0f;
        hm_ = s_.mode == kStandard ? 0.0f : 1.0f;
        dStd_ = stdDepthFor(s_);
        directSm_ = s_.directPos;
        stepRng_ = Rng(0x5EED5u);
        stepOpen_ = true;
        lastStep_ = -1;
        sideStep_ = -1;
        sideR_ = true;
        compKey_ = -1.0f;
        // BENT state (own generator: the stock path never touches it)
        brng_ = Rng(0xB0BB1E5u);
        touchRnd_.reset();
        hum_ = QuadOsc{};
    }

    void set(const Settings& s)
    {
        s_ = s;
        lockPending_ = s.lockCycles >= 0.0;
    }

    // For tests and the skin
    double phase() const { return phase_; }
    float rateHzNow() const { return rate_; }
    float makeup() const { return comp_; }
    float wave(int c) const { return ch_[c].v; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kCtl, n - i);
            control();
            for (int k = 0; k < m; ++k, ++i)
            {
                const float xl = inL[i], xr = inR[i];
                float vl, vr;
                nextWave(vl, vr);
                hm_ += (hmT_ - hm_) * modeCoef_;
                dStd_ += (dStdT_ - dStd_) * modeCoef_;
                const float yl = channel(0, xl, vl);
                const float yr = channel(1, xr, vr);
                engageG_ += (engageT_ - engageG_) * engageCoef_;
                if (engageT_ == 0.0f && engageG_ < 1e-5f) engageG_ = 0.0f;   // bypass is the input, bit for bit
                if (engageT_ == 1.0f && engageG_ > 0.99999f) engageG_ = 1.0f;
                outL[i] = engageG_ == 0.0f ? xl : xl + engageG_ * (yl - xl);
                outR[i] = engageG_ == 0.0f ? xr : xr + engageG_ * (yr - xr);
            }
        }
    }

private:
    struct Ch
    {
        float v = 1.0f;                    // the smoothed wave (0 quiet .. 1 loud)
        float toneLp = 0.0f;
        Bq l1, l2, h1, h2;                 // the harmonic crossover
        Bq bleed;                          // BENT BLEED
        float env = 0.0f;                  // input envelope (BENT TOUCH)
        float tickLp = 0.0f, tickPrev = 1.0f, dc = 0.0f;
    };

    static double wrap1(double p) { return p - std::floor(p); }
    static float stdDepthFor(const Settings& s)
    {
        const float d = n127(s.depth);
        return s.mode == kStandard ? d : (s.mode == kBoth ? 0.45f * d : 0.0f);
    }

    // The raw wave at phase ph for the stock settings (no smoothing), 0..1.
    float rawWave(float ph) const
    {
        float v = waveAt(ph, split_, s_.shapeA, s_.shapeB);
        if (throwOn_) v = 0.5f + 0.5f * satR((2.0f * v - 1.0f) * throwDrive_) * throwNorm_;   // BENT THROW
        return v;
    }

    // Is step k of the pattern open? (Random draws one per step, from its own generator.)
    bool stepOn(int64_t k)
    {
        if (s_.steps == 8)
        {
            if (k != lastStep_) { lastStep_ = k; stepOpen_ = (k & 15) == 0 || stepRng_.uni() < 0.62f; }
            return stepOpen_;
        }
        return (stepMask(s_.steps) >> (int)(k & 15)) & 1u;
    }

    void nextWave(float& vl, float& vr)
    {
        phase_ += phInc_;
        if (phase_ >= 1.0)
        {
            const double f = std::floor(phase_);
            phase_ -= f;
            cyc_ += (int64_t)f;
        }
        float tl, tr;
        if (s_.direct)
        {
            directSm_ += (s_.directPos - directSm_) * 0.002f;
            tl = tr = directSm_;
        }
        else if (s_.steps > 0)
        {
            const bool on = stepOn(cyc_);
            if (cyc_ != sideStep_) { sideStep_ = cyc_; if (on) sideR_ = !sideR_; }
            const bool open = on && phase_ < duty_;
            tl = open ? (sideR_ ? 1.0f - pan_ : 1.0f) : 0.0f;       // PAN: open steps ping-pong between the sides
            tr = open ? (sideR_ ? 1.0f : 1.0f - pan_) : 0.0f;       // (every other OPEN step, so offbeats still alternate)
        }
        else
        {
            tl = rawWave((float)phase_);
            tr = panOn_ ? rawWave((float)wrap1(phase_ + panPh_)) : tl;
        }
        vl = smoothTo(ch_[0], tl);
        vr = smoothTo(ch_[1], tr);
    }

    float smoothTo(Ch& h, float t)
    {
        if (lampOn_)                                               // BENT LAMP: quick to dip, slow to come back
            h.v += (t - h.v) * (t < h.v ? smCoef_ : lampCoef_);
        else
            h.v += (t - h.v) * smCoef_;
        return h.v;
    }

    // ---- control rate: rate, phase lock, shape split, smoothing, level make-up -----------------------------------
    void control()
    {
        const Settings& s = s_;
        const bool b = s.bend;
        double hz = s.periodSec > 0.0 ? 1.0 / s.periodSec : (double)rateHz(s.rate);
        if (b && s.bCap == 1) hz *= 0.125;
        if (b && s.bCap == 2) hz = std::min(2400.0, 40.0 + hz * 120.0);   // audio-rate: AM sidebands, ring-mod-ish
        if (b && s.bTouch > 0.0f)
        {
            const float x = n127(s.bTouch);
            const float wander = touchRnd_.step(brng_, 0.15f, 0.9f, fs_ / (float)kCtl);
            const float env = 0.5f * (ch_[0].env + ch_[1].env);
            hz *= (double)std::max(0.05f, 1.0f + 0.6f * x * wander + 4.0f * x * env);
        }
        rate_ = (float)hz;
        phInc_ = hz / (double)fs_;
        if (lockPending_)                                          // MPC song position, once per block
        {
            const double c = std::max(0.0, s.lockCycles);
            cyc_ = (int64_t)std::floor(c);
            phase_ = c - std::floor(c);
            lockPending_ = false;
        }
        split_ = swaySplit(s.sway);
        duty_ = stepDuty(s.sway);
        pan_ = n127(s.pan);
        panOn_ = s.pan > 0.0f;
        panPh_ = 0.5 * (double)pan_;
        throwOn_ = b && s.bThrow > 0.0f;
        if (throwOn_)
        {
            throwDrive_ = 1.0f + 10.0f * n127(s.bThrow);
            throwNorm_ = 1.0f / satR(throwDrive_);
        }
        // edges: SMOOTH, never faster than 0.7 ms; at audio rate (CAP bend) the smoothing would eat the AM, so it
        // follows the cycle instead
        float tau = smoothSec(s.smooth);
        if (b && s.bCap == 2) tau = std::min(tau, 0.08f / std::max(1.0f, rate_));
        smCoef_ = 1.0f - std::exp(-1.0f / (tau * fs_));
        lampOn_ = b && s.bLamp > 0.0f;
        if (lampOn_) lampCoef_ = 1.0f - std::exp(-1.0f / ((tau + lampSec(s.bLamp)) * fs_));
        // mode and depth (smoothed per sample, so a mode change glides over ~20 ms)
        hmT_ = s.mode == kStandard ? 0.0f : 1.0f;
        dStdT_ = stdDepthFor(s);
        depth_ = n127(s.depth);
        modeCoef_ = 1.0f - std::exp(-1.0f / (0.020f * fs_));
        engageT_ = s.engage ? 1.0f : 0.0f;
        engageCoef_ = 1.0f - std::exp(-1.0f / (0.010f * fs_));
        // levels
        drive_ = driveGain(s.drive);
        vol_ = volumeGain(s.volume);
        const float t = (clamp127(s.tone) - 64.0f) / 63.0f;       // TONE: -1 dark .. +1 bright, 0 transparent
        toneL_ = t > 0.0f ? std::pow(10.0f, -9.0f * t / 20.0f) : 1.0f;
        toneH_ = t < 0.0f ? std::pow(10.0f, 20.0f * t / 20.0f) : std::pow(10.0f, 6.0f * t / 20.0f);
        updateMakeup();
        // BENT
        bias_ = b && s.bBias > 0.0f ? n127(s.bBias) : 0.0f;
        tick_ = b && s.bTick > 0.0f ? n127(s.bTick) : 0.0f;
        touch_ = b && s.bTouch > 0.0f ? n127(s.bTouch) : 0.0f;
        if (touch_ > 0.0f) hum_.setHz(60.0f, fs_);
        envA_ = 1.0f - std::exp(-1.0f / (0.004f * fs_));
        envR_ = 1.0f - std::exp(-1.0f / (0.120f * fs_));
        bleed_ = b && s.bBleed > 0.0f ? n127(s.bBleed) : 0.0f;
        if (bleed_ > 0.0f)                                         // a resonant peak that rides the wave
            for (int c = 0; c < 2; ++c)
            {
                const float f = 280.0f * std::pow(11.0f, ch_[c].v);
                bleedC_[c] = bqPeak(f, 1.4f + 3.0f * bleed_, 15.0f * bleed_, fs_);
            }
    }

    // Level make-up: the wave takes away RMS; give back 72 % of it (in dB), from the wave as it is now drawn.
    // Recomputed only when the depth, shape, sway, mode or pattern change.
    void updateMakeup()
    {
        const float key = s_.depth + 131.0f * (float)s_.shapeA + 17.0f * (float)s_.shapeB + 0.37f * s_.sway
                          + 1000.0f * (float)s_.mode + 5000.0f * (float)s_.steps + (s_.direct ? 99999.0f : 0.0f)
                          + 7.0f * (float)(s_.bend && s_.bThrow > 0.0f ? s_.bThrow : 0.0f)
                          + (s_.steps > 0 ? 0.013f * s_.pan : 0.0f);
        if (key == compKey_) return;
        compKey_ = key;
        if (s_.direct) { comp_ = 1.0f; return; }
        const float d = n127(s_.depth);
        const float ds = stdDepthFor(s_);
        double e = 0.0;
        const int N = 128;
        for (int k = 0; k < N; ++k)
        {
            float v;
            if (s_.steps > 0)
            {
                const int step = k / 8;
                const float u = (float)(k % 8) / 8.0f;
                const bool on = s_.steps == 8 ? (step % 8) < 5 : ((stepMask(s_.steps) >> step) & 1u) != 0;
                v = on && u < duty_ ? 1.0f : 0.0f;
            }
            else
                v = rawWave((float)k / (float)N);
            const float gs = 1.0f - ds * (1.0f - v);
            float g2;
            if (s_.mode == kStandard)
                g2 = gs * gs;
            else
            {
                const float gl = 1.0f - d * (1.0f - v), gh = 1.0f - d * v;
                g2 = gs * gs * 0.5f * (gl * gl + gh * gh);          // two bands of about equal weight
            }
            e += g2;
        }
        e /= N;
        if (s_.steps > 0)                                       // PAN ping-pong: each side gets every other step
        {
            const double q = 1.0 - (double)n127(s_.pan);
            e *= 0.5 * (1.0 + q * q);
        }
        e = std::max(e, 0.02);
        comp_ = (float)std::min(2.5, std::pow(e, -0.36));
    }

    // ---- one channel, one sample -----------------------------------------------------------------------------------
    float channel(int c, float in, float v)
    {
        Ch& h = ch_[c];
        float x = in * drive_;
        if (touch_ > 0.0f || bleed_ > 0.0f)
        {
            const float ax = std::fabs(in);
            h.env += (ax - h.env) * (ax > h.env ? envA_ : envR_);
        }
        if (bias_ > 0.0f)                                          // BENT BIAS: the boost starved and biased cold
        {
            const float th = 0.32f * (1.0f - 0.85f * bias_);
            float y = x * (1.0f + 5.0f * bias_);
            y = y > th ? th + 0.25f * satR((y - th) * 4.0f) : (y < -1.6f * th ? -1.6f * th : y);   // lopsided rails
            if (std::fabs(x) < 0.015f * bias_) y *= 0.15f;           // sputter: small signals fall through the gap
            h.dc += (y - h.dc) * dcA_;
            x = (y - h.dc) * (1.0f - 0.45f * bias_);
        }
        x = boostSat(x);
        // TONE: complementary split (noon gives the input back)
        h.toneLp += (x - h.toneLp) * toneA_;
        const float lo = h.toneLp, hi = x - h.toneLp;
        const float t = lo * toneL_ + hi * toneH_;
        // the tremolo
        const float gStd = 1.0f - dStd_ * (1.0f - v);
        float y;
        if (hm_ > 0.0f || hmT_ > 0.0f)
        {
            const float bl = h.l2.run(h.l1.run(t, xLp_), xLp_);
            const float bh = h.h2.run(h.h1.run(t, xHp_), xHp_);    // LR4: low + high sum to an all-pass (flat)
            const float harm = bl * (1.0f - depth_ * (1.0f - v)) + bh * (1.0f - depth_ * v);
            y = (t + hm_ * (harm - t)) * gStd;
        }
        else
        {
            y = t * gStd;
            h.l1.clear(); h.l2.clear(); h.h1.clear(); h.h2.clear();
        }
        if (bleed_ > 0.0f) y = h.bleed.run(y, bleedC_[c]);          // BENT BLEED
        if (tick_ > 0.0f)                                          // BENT TICK: the wave leaks into the audio
        {
            const float dv = (v - h.tickPrev) * 400.0f;
            h.tickPrev = v;
            h.tickLp += (dv - h.tickLp) * tickA_;
            y += tick_ * 0.35f * satR(h.tickLp);
        }
        if (touch_ > 0.0f) y += touch_ * 0.015f * hum_.run();      // BENT TOUCH: mains hum through your body
        return ceilClip(y * comp_ * vol_);
    }

    float fs_ = 48000.0f;
    Settings s_;
    Ch ch_[2];
    double phase_ = 0.0, phInc_ = 0.0, panPh_ = 0.0;
    int64_t cyc_ = 0;
    float rate_ = 1.0f, split_ = 0.5f, duty_ = 0.5f, pan_ = 0.0f;
    bool panOn_ = false, lockPending_ = false;
    float smCoef_ = 0.01f, lampCoef_ = 0.01f;
    bool lampOn_ = false;
    float hm_ = 0.0f, hmT_ = 0.0f, dStd_ = 0.0f, dStdT_ = 0.0f, depth_ = 0.5f, modeCoef_ = 0.001f;
    float engageG_ = 1.0f, engageT_ = 1.0f, engageCoef_ = 0.002f;
    float drive_ = 1.0f, vol_ = 1.0f, toneL_ = 1.0f, toneH_ = 1.0f, toneA_ = 0.1f, comp_ = 1.0f, compKey_ = -1.0f;
    float directSm_ = 0.0f;
    BqC xLp_, xHp_;
    Rng stepRng_{ 0x5EED5u };
    bool stepOpen_ = true;
    int64_t lastStep_ = -1;
    int64_t sideStep_ = -1;     // PAN ping-pong: the step the side was last chosen for
    bool sideR_ = true;         // the side the current open step plays on (flips on every open step)
    // BENT
    Rng brng_{ 0xB0BB1E5u };
    SmoothRnd touchRnd_;
    QuadOsc hum_;
    bool throwOn_ = false;
    float throwDrive_ = 1.0f, throwNorm_ = 1.0f;
    float bias_ = 0.0f, tick_ = 0.0f, touch_ = 0.0f, bleed_ = 0.0f;
    float envA_ = 0.01f, envR_ = 0.001f, tickA_ = 0.01f, dcA_ = 0.001f;
    BqC bleedC_[2];
};

// ----------------------------------------------------------------------------------------------------------------
// Ramping (BOUNCE) and expression: moves the knobs whose ON/OFF dip switches are on, in the direction their
// RISE/FALL dip says, over the range SWEEP picks.
// ----------------------------------------------------------------------------------------------------------------
class Ramper
{
public:
    void trigger() { rampPos_ = 0.0; phase_ = 0.0; }     // the pedal was engaged: ramp again from the start
    void reset() { phase_ = 0.0; rampPos_ = 0.0; }

    // Advances by dt seconds and returns the modulation position 0..1. Bounce: back and forth (a second, slow LFO);
    // otherwise one ramp from 0 to 1 that then holds.
    float advance(double dt, float rampKnob, bool bounce, bool running)
    {
        const double half = rampSec(rampKnob);
        if (!bounce)
        {
            if (running && rampPos_ < 1.0) rampPos_ = std::min(1.0, rampPos_ + dt / half);
            return (float)rampPos_;
        }
        if (running)
        {
            phase_ += dt / (2.0 * half);
            phase_ -= std::floor(phase_);
        }
        const float ph = (float)phase_;
        return ph < 0.5f ? 2.0f * ph : 2.0f - 2.0f * ph;   // triangle
    }

    // Where a knob sits for position w. SWEEP T: the range is knob..127, SWEEP B: 0..knob. RISE moves clockwise
    // through it as w goes 0 -> 1, FALL counter-clockwise. The knob is where the ramp starts or stops.
    static float apply(float knob, float w, bool sweepTop, bool rise)
    {
        const float lo = sweepTop ? knob : 0.0f, hi = sweepTop ? 127.0f : knob;
        return rise ? lo + (hi - lo) * w : hi - (hi - lo) * w;
    }

private:
    double phase_ = 0.0, rampPos_ = 0.0;
};

}  // namespace wbl
