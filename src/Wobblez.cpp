// Wobblez.cpp - Wobblez: a standard / harmonic tremolo for standalone MPCs, modelled on the Chase Bliss Gravitas, with
// every face knob on the pedal's own MIDI values, plus our own auto-pan and a tempo-synced stepped gate.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/wobble_engine.h, the parameter list and CC map in src/wobble_params.h (both shared with the
// tests). This file feeds the engine and runs what the pedal's microcontroller does: the MODE dip that turns the
// 1 2 4 toggle into S B H, ramping / bounce on the knobs whose ON/OFF dips are on, expression (including direct
// "whammy" control of the wave), tap tempo with its divisions, MPC tempo sync, and the two preset slots of the preset
// toggle.
//
// Threads: built the MoodRing 0.1.3 / Vinylz way. Wobblez never calls the host (the one exception: after a preset pick, see gc_preset_report.h), never writes its own parameters and
// starts no threads:
//   * LEDs are drawn by the skin straight from the footswitch and preset parameters.
//   * TAP and SAVE L/R act on any change of their parameter (each touch flips it), so nothing has to reset them.
//   * The preset toggle works like the pedal's: recalling a slot changes the sound, not the knobs. Each stored value
//     plays until its control is moved, then the control takes over (updatePresetHold, audio thread only).
//   * prepare()/reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag
//     and the engine is reset at the start of the next block, on the audio thread.
//
// MIDI: the MPC gives effects no MIDI and drops plugin MIDI output (SDK host contract), so there is no MIDI code. The
// knob values are the pedal's CC values; docs/CC-MAP.md shows how to drive the real pedal from an MPC MIDI track.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "wobble_engine.h"
#include "wobble_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>   // std::this_thread::yield only: Wobblez starts no threads
#include <vector>

using namespace wbp;

namespace {
const char* const kStepNames[wbl::kNumPatterns] = { "Off", "Chop", "Offbeat", "Dotted", "Gallop", "Clave", "Tresillo",
                                                    "Half Time", "Random" };
// CLOCK DIV: beats per wave cycle (or per gate step)
const double kDivBeats[9] = { 4.0, 2.0, 1.0, 2.0 / 3.0, 0.5, 1.0 / 3.0, 0.25, 1.0 / 6.0, 0.125 };
}

class Wobblez : public mpc::Plugin
{
public:
    Wobblez() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 127.0f, def, "", 0)); };
        auto tri = [&](const char* id, const char* name, std::vector<std::string> c, int def) { addParam(choiceParam(id, name, std::move(c), def)); };
        // param 0: VOLUME (the pedal's own knob; full = unity)
        knob("volume", "Volume", 127);      // output level; the pedal wants it dimed and the level set with DRIVE (CC 15)
        // pedal face
        knob("drive", "Drive", 64);         // clean boost -12 .. +12 dB, noon unity; also the RAMP knob on the pedal (CC 14)
        knob("tone", "Tone", 76);           // noon transparent, CCW darker, CW brighter; the top end of harmonic mode (CC 16)
        knob("rate", "Rate", 70);           // 0.15 .. 18 Hz (CC 17)
        knob("depth", "Depth", 84);         // how far the wave dips: full = silence (S) or fully dark / thin (H) (CC 18)
        knob("sway", "Sway", 64);           // where the rise ends: CCW fast rise / slow fall, CW the reverse (CC 19)
        tri("tapdiv", "Tap Div", { "1 / 3 / S", "2 / 6 / B", "4 / 8 / H" }, 2);   // tap divisions, or S B H with MODE
        tri("shapea", "Shape A", { "Sine", "Tri", "Square" }, 0);      // first half of the wave (the rise)
        tri("shapeb", "Shape B", { "Square", "Tri", "Sine" }, 2);      // second half (the fall), mirrored like the pedal
        { Param p = boolParam("tap", "Tap", false); p.automatable = false; addParam(p); }   // TAP footswitch (CC 93)
        tri("preset", "Preset", { "Left", "Live", "Right" }, 1);
        addParam(boolParam("engage", "Engage", true));                 // BYPASS footswitch (CC 102)
        // outside the box (ours)
        knob("ramp", "Ramp", 64);           // ramp / bounce time: 20 s .. 0.1 s (DRIVE's other job on the pedal, CC 20)
        knob("pan", "Pan", 0);              // auto-pan: 0 = the same wave both sides .. 127 = opposite (full auto-pan)
        tri("steps", "Steps", std::vector<std::string>(kStepNames, kStepNames + wbl::kNumPatterns), 0);   // stepped gate pattern (Off = the wave)
        knob("smooth", "Smooth", 40);       // edge softness, 0.7 .. 60 ms
        knob("expr", "Expression", 0);      // the virtual expression pedal (CC 100)
        addParam(boolParam("expactive", "Exp Active", false));         // an expression pedal is plugged in
        tri("midiclock", "MIDI Clock", { "Ignore", "Follow" }, 0);     // follow the MPC's tempo (CC 51)
        // dip switches: ON/OFF bank (ramp / expression targets + modes), RISE/FALL bank
        addParam(boolParam("dip_volume", "Ramp Volume", false));
        addParam(boolParam("dip_tone", "Ramp Tone", false));
        addParam(boolParam("dip_rate", "Ramp Rate", false));
        addParam(boolParam("dip_depth", "Ramp Depth", false));
        addParam(boolParam("dip_sway", "Ramp Sway", false));
        addParam(boolParam("dip_bounce", "Bounce", false));
        addParam(boolParam("dip_mode", "Mode", true));                 // on: the 1 2 4 toggle picks S / B / H
        addParam(boolParam("dip_motobyp", "MoToByp", false));
        tri("dir_volume", "Dir Volume", { "Rise", "Fall" }, 0);
        tri("dir_tone", "Dir Tone", { "Rise", "Fall" }, 0);
        tri("dir_rate", "Dir Rate", { "Rise", "Fall" }, 0);
        tri("dir_depth", "Dir Depth", { "Rise", "Fall" }, 0);
        tri("dir_sway", "Dir Sway", { "Rise", "Fall" }, 0);
        tri("dip_tapctl", "Tap Ctl", { "Rate", "Ramp" }, 0);
        tri("dip_tapdiv3", "Tap Div 3", { "1 2 4", "3 6 8" }, 0);
        tri("dip_sweep", "Sweep", { "Bottom", "Top" }, 0);
        // MIDI / misc
        tri("clockdiv", "Clock Div", { "Whole", "Half", "Quarter", "Q Trip", "Eighth", "8th Trip", "16th", "16th Trip", "32nd" }, 4);   // CC 21
        addParam(intParam("midich", "MIDI Ch", 1, 16, 2));
        { Param p = boolParam("savel", "Save Left", false); p.automatable = false; addParam(p); }
        { Param p = boolParam("saver", "Save Right", false); p.automatable = false; addParam(p); }
        // BENT page: circuit bends on the tremolo board. Plugin-only (no pedal CC); every one is inert while Bend is
        // down (the stock pedal, bit for bit).
        knob("b_lamp", "Lamp", 0);          // a slow lamp / LDR on the wave: quick to dip, slow to recover
        knob("b_bias", "Bias", 0);          // the clean boost starved and biased cold: lopsided fuzz, sputter
        knob("b_bleed", "Bleed", 0);        // the crossover cap bleeding: a resonant peak that rides the wave
        knob("b_touch", "Touch", 0);        // body contacts on the LFO: the rate wanders and follows you, hum
        knob("b_tick", "Tick", 0);          // the wave leaks into the audio: the old trem "tick", a thump per edge
        knob("b_throw", "Throw", 0);        // the LFO overdriven into its rails: every shape squares off
        tri("b_cap", "Cap", { "Stock", "Slow", "Audio" }, 0);   // the LFO's timing cap: x 1/8, or audio rate (AM)
        addParam(boolParam("b_bend", "Bend", false));           // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Wobblez: parameter count mismatch");

        addPrograms();
        for (int i = 0; i < kNumParams; ++i) { eff_[i].store(getNormalised(i)); held_[i].store(false); }
        for (auto& sl : slots_) { sl.valid.store(false); for (auto& v : sl.v) v.store(0.0f); }
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) audioReset();
        int ready = kStageReady;
        if (stage_.compare_exchange_strong(ready, kStageReading, std::memory_order_acq_rel))
        {
            applyStaged();
            stage_.store(kStageIdle, std::memory_order_release);
        }
        updatePresetHold();

        const int n = ctx.numFrames;
        const double dt = (double)n / fs_;
        sampleCount_ += n;
        wbl::Settings s;
        static const int kShapeBMap[3] = { wbl::kSquare, wbl::kTri, wbl::kSine };
        s.shapeA = std::clamp(effInt(kShapeA), 0, 2);
        s.shapeB = kShapeBMap[std::clamp(effInt(kShapeB), 0, 2)];
        s.engage = getBool(kEngage);
        const int toggle = std::clamp(effInt(kTapDiv), 0, 2);
        s.mode = effBool(kDipMode) ? toggle : wbl::kStandard;       // MODE dip: the toggle is S / B / H
        s.drive = eff(kDrive);
        s.pan = eff(kPan); s.smooth = eff(kSmooth);
        s.steps = std::clamp(effInt(kSteps), 0, wbl::kNumPatterns - 1);
        s.bend = effBool(kBend);
        s.bLamp = eff(kBLamp); s.bBias = eff(kBBias); s.bBleed = eff(kBBleed); s.bTouch = eff(kBTouch);
        s.bTick = eff(kBTick); s.bThrow = eff(kBThrow); s.bCap = effInt(kBCap);

        // --- TAP footswitch: every change of Tap is a stomp ---
        const float tapN = getNormalised(kTap);
        if (tapN != lastTapN_) { lastTapN_ = tapN; onTap(); }

        // --- ramping / expression on the knobs whose ON/OFF dips are on ---
        float volume = eff(kVolume), tone = eff(kTone), rate = eff(kRate), depth = eff(kDepth), sway = eff(kSway);
        const bool bounce = effBool(kDipBounce);
        if (s.engage && !prevEngage_) ramper_.trigger();               // engaging starts the ramp again
        if (!s.engage && prevEngage_) ramper_.reset();                 // bypass always resets ramping
        prevEngage_ = s.engage;
        const bool targets = effBool(kDipVolume) || effBool(kDipTone) || effBool(kDipRate) || effBool(kDipDepth) || effBool(kDipSway);
        const bool top = effInt(kDipSweep) == 1;
        // tap tempo: the RATE knob, or the ramp time with the TAP CTL dip on R; a knob move takes over again
        if (rateTapSec_ > 0.0 && eff(kRate) != rateAtTap_) rateTapSec_ = 0.0;
        if (rampTapSec_ > 0.0 && eff(kRamp) != rampAtTap_) rampTapSec_ = 0.0;
        if (effBool(kExpActive))
        {
            const float w = eff(kExpression) / 127.0f;
            if (targets) applyTargets(w, top, volume, tone, rate, depth, sway);
            else { s.direct = true; s.directPos = w; }                 // no dips: the pedal moves the wave directly
        }
        else if (targets)
        {
            const float rampKnob = rampTapSec_ > 0.0 ? rampKnobFor(rampTapSec_) : eff(kRamp);
            const float w = ramper_.advance(dt, rampKnob, bounce, s.engage);
            applyTargets(w, top, volume, tone, rate, depth, sway);
        }
        s.volume = volume; s.tone = tone; s.rate = rate; s.depth = depth; s.sway = sway;

        // --- wave period: MPC tempo (MIDI Clock Follow), else tap tempo, else the RATE knob ---
        const mpc::Transport& tr = ctx.transport;
        if (effInt(kMidiClock) == 1 && tr.valid && tr.tempoValid && tr.bpm > 20.0 && tr.bpm < 1000.0)
        {
            const double beats = kDivBeats[std::clamp(effInt(kClockDiv), 0, 8)];
            s.periodSec = beats * 60.0 / tr.bpm;
            if (tr.playing && tr.ppqValid && tr.ppqPos >= 0.0) s.lockCycles = tr.ppqPos / beats;   // steps land on the grid
        }
        else if (rateTapSec_ > 0.0 && !(targets && effBool(kDipRate)))
            s.periodSec = rateTapSec_;

        engine_.set(s);
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        switch (index)
        {
            case kVolume:
            {
                const float g = wbl::volumeGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%.1f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kDrive:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)wbl::driveDb(v));
                out = buf; return true;
            case kTone:
            {
                const float t = (wbl::clamp127(v) - 64.0f) / 63.0f;
                const int n = (int)std::lround(std::fabs(t) * 10.0f);
                if (n == 0) { out = "Flat"; return true; }
                std::snprintf(buf, sizeof buf, t < 0.0f ? "Dark %d" : "Bright %d", n);
                out = buf; return true;
            }
            case kRate:
            {
                const float f = wbl::rateHz(v);
                std::snprintf(buf, sizeof buf, f < 1.0f ? "%.2f Hz" : "%.1f Hz", (double)f);
                out = buf; return true;
            }
            case kDepth: case kPan: out = iv <= 0 ? "Off" : pct(v); return true;
            case kSway:
            {
                const int r = (int)std::lround(wbl::swaySplit(v) * 100.0f);
                if (r == 50) out = "Even";
                else { std::snprintf(buf, sizeof buf, "%d / %d", r, 100 - r); out = buf; }
                return true;
            }
            case kTapDiv:
            {
                static const char* const kMode[3] = { "S  Standard", "B  Both", "H  Harmonic" };
                static const char* const kDiv[2][3] = { { "1", "2", "4" }, { "3", "6", "8" } };
                const int k = std::clamp(iv, 0, 2);
                if (effBool(kDipMode)) out = kMode[k];
                else { std::snprintf(buf, sizeof buf, "Tap / %s", kDiv[effInt(kDipTapDiv3) == 1 ? 1 : 0][k]); out = buf; }
                return true;
            }
            case kRamp:
            {
                const double sec = wbl::rampSec(v);
                std::snprintf(buf, sizeof buf, sec < 1.0 ? "%.2f s" : "%.1f s", sec);
                out = buf; return true;
            }
            case kSmooth:
            {
                const double ms = wbl::smoothSec(v) * 1000.0;
                std::snprintf(buf, sizeof buf, ms < 10.0 ? "%.1f ms" : "%.0f ms", ms);
                out = buf; return true;
            }
            case kBLamp: case kBBias: case kBBleed: case kBTouch: case kBTick: case kBThrow:
                out = iv <= 0 ? "Off" : pct(v); return true;
            case kTap: case kSaveL: case kSaveR: out = ""; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

    // ----- preset slots: saved with the project ---------------------------------------------------------------
    // "WBZ1" | u32 nParams | slot L {u8 valid, f32 x n} | slot R {...} | held {u8 x n} | held values {f32 x n}
    void saveExtraState(std::vector<uint8_t>& out) override
    {
        out.clear();
        auto put = [&](const void* p, size_t n) { const uint8_t* b = (const uint8_t*)p; out.insert(out.end(), b, b + n); };
        const uint32_t magic = kMagic, np = kNumParams;
        put(&magic, 4); put(&np, 4);
        for (const SlotA& sl : slots_)
        {
            const uint8_t valid = sl.valid.load() ? 1 : 0;
            put(&valid, 1);
            for (const auto& v : sl.v) { const float f = v.load(); put(&f, 4); }
        }
        for (const auto& h : held_) { const uint8_t b = h.load() ? 1 : 0; put(&b, 1); }
        for (const auto& e : eff_) { const float f = e.load(); put(&f, 4); }
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        uint32_t magic = 0, np = 0;
        if (data == nullptr || size < 8) return;
        std::memcpy(&magic, data, 4); std::memcpy(&np, data + 4, 4);
        // A state from an older version holds fewer parameters (they are only ever appended): the rest keep theirs.
        if (magic != kMagic || np == 0 || np > (uint32_t)kNumParams) return;
        const size_t slotBytes = 1 + sizeof(float) * np;
        if (size < 8 + 2 * slotBytes + np * (1 + sizeof(float))) return;
        // Take the staging buffer: wait (UI thread, microseconds) while the audio thread is reading a previous one.
        for (;;)
        {
            int st = stage_.load(std::memory_order_acquire);
            if (st != kStageReading && stage_.compare_exchange_weak(st, kStageWriting, std::memory_order_acq_rel)) break;
            std::this_thread::yield();
        }
        size_t pos = 8;
        for (int k = 0; k < 2; ++k)
        {
            staged_.valid[k] = data[pos] != 0; pos += 1;
            for (int i = (int)np; i < kNumParams; ++i) staged_.v[k][i] = getNormalised(i);
            std::memcpy(staged_.v[k], data + pos, sizeof(float) * np); pos += sizeof(float) * np;
        }
        for (int i = 0; i < kNumParams; ++i) staged_.held[i] = i < (int)np && data[pos + i] != 0;
        pos += np;
        for (int i = (int)np; i < kNumParams; ++i) staged_.heldV[i] = getNormalised(i);
        std::memcpy(staged_.heldV, data + pos, sizeof(float) * np);
        stage_.store(kStageReady, std::memory_order_release);   // taken over by the audio thread (applyStaged)
    }

private:
    static constexpr uint32_t kMagic = 0x315A4257;   // "WBZ1"
    struct SlotA { std::atomic<bool> valid; std::atomic<float> v[kNumParams]; };
    struct Staged { bool valid[2]; float v[2][kNumParams]; bool held[kNumParams]; float heldV[kNumParams]; };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Wobblez";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('W', 'b', 'l', 'z');   // == "uid" in plugin.json
        i.version = 1030;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // the MPC drops plugin MIDI output and gives effects no MIDI (host contract)
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    // RAMP knob value whose ramp time is sec (inverse of wbl::rampSec), for the tapped ramp time.
    static float rampKnobFor(double sec)
    {
        const double v = 127.0 * std::log(std::clamp(sec, 0.1, 20.0) / 20.0) / std::log(0.1 / 20.0);
        return (float)std::clamp(v, 0.0, 127.0);
    }

    // One stomp on TAP: the last two set the time. 1 / 2 / 4 (or 3 / 6 / 8 with the TAP DIV dip) cycles per tap; with
    // the MODE dip on the toggle picks S / B / H instead, so taps count 1 (or 3). The ramp time (TAP CTL dip on R) runs
    // at half that speed ("divisions are 2x slower for ramping").
    void onTap()
    {
        const double now = (double)sampleCount_ / fs_;
        const double gap = now - lastTapTime_;
        lastTapTime_ = now;
        if (gap < 0.05 || gap > 4.0) return;                          // the first tap of a new tempo
        static const int kN[2][3] = { { 1, 2, 4 }, { 3, 6, 8 } };
        const int row = effInt(kDipTapDiv3) == 1 ? 1 : 0;
        const int n = effBool(kDipMode) ? kN[row][0] : kN[row][std::clamp(effInt(kTapDiv), 0, 2)];
        if (effInt(kDipTapCtl) == 1) { rampTapSec_ = 2.0 * gap / n; rampAtTap_ = eff(kRamp); }
        else { rateTapSec_ = gap / n; rateAtTap_ = eff(kRate); }
    }

    void applyTargets(float w, bool top, float& volume, float& tone, float& rate, float& depth, float& sway)
    {
        if (effBool(kDipVolume)) volume = wbl::Ramper::apply(volume, w, top, effInt(kDirVolume) == 0);
        if (effBool(kDipTone)) tone = wbl::Ramper::apply(tone, w, top, effInt(kDirTone) == 0);
        if (effBool(kDipRate)) rate = wbl::Ramper::apply(rate, w, top, effInt(kDirRate) == 0);
        if (effBool(kDipDepth)) depth = wbl::Ramper::apply(depth, w, top, effInt(kDirDepth) == 0);
        if (effBool(kDipSway)) sway = wbl::Ramper::apply(sway, w, top, effInt(kDirSway) == 0);
    }

    // Parameters that a preset slot stores: everything that shapes the sound, not the footswitches, the toggle itself,
    // the save buttons or the MIDI channel.
    static bool inPreset(int i)
    {
        return i != kTap && i != kEngage && i != kPreset && i != kMidiCh && i != kSaveL && i != kSaveR;
    }

    // ----- effective values: the parameters, except where a recalled preset slot still holds them -------------
    float eff(int i) const { return param(i).toPlain(eff_[i].load(std::memory_order_relaxed)); }
    int effInt(int i) const { return (int)std::lround(eff(i)); }
    bool effBool(int i) const { return eff(i) >= 0.5f; }

    // Audio thread only. The preset toggle, the pedal's way: moving it to L or R plays that slot's values without
    // moving any control; each held value is released as soon as its own control is touched. LIVE releases them all.
    void updatePresetHold()
    {
        for (int k = 0; k < 2; ++k)
        {
            const int p = k == 0 ? kSaveL : kSaveR;
            const float sv = getNormalised(p);
            if (sv == lastSave_[k]) continue;
            lastSave_[k] = sv;
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(inPreset(i) ? eff_[i].load() : 0.0f);
            slots_[k].valid.store(true);
        }
        const int pr = getInt(kPreset);
        if (pr != lastPreset_)
        {
            lastPreset_ = pr;
            const bool recall = pr != 1 && slots_[pr == 0 ? 0 : 1].valid.load();
            for (int i = 0; i < kNumParams; ++i)
            {
                const bool hold = recall && inPreset(i);
                held_[i].store(hold);
                if (hold) { eff_[i].store(slots_[pr == 0 ? 0 : 1].v[i].load()); heldAt_[i] = getNormalised(i); }
            }
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const float cur = getNormalised(i);
            if (held_[i].load(std::memory_order_relaxed))
            {
                if (cur == heldAt_[i]) continue;          // control untouched: the slot keeps playing
                held_[i].store(false, std::memory_order_relaxed);
            }
            eff_[i].store(cur, std::memory_order_relaxed);
        }
    }

    void audioReset()
    {
        engine_.reset();
        ramper_.reset();
        prevEngage_ = getBool(kEngage);
        if (prevEngage_) ramper_.trigger();
        lastTapN_ = getNormalised(kTap);
        lastTapTime_ = -10.0;
        rateTapSec_ = rampTapSec_ = 0.0;
        lastSave_[0] = getNormalised(kSaveL); lastSave_[1] = getNormalised(kSaveR);
        lastPreset_ = getInt(kPreset);           // a loaded or restored toggle position recalls nothing by itself
        for (int i = 0; i < kNumParams; ++i) { held_[i].store(false); eff_[i].store(getNormalised(i)); }
    }

    void applyStaged()
    {
        for (int k = 0; k < 2; ++k)
        {
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(staged_.v[k][i]);
            slots_[k].valid.store(staged_.valid[k]);
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const bool hold = staged_.held[i] && inPreset(i);
            held_[i].store(hold);
            if (hold) { eff_[i].store(staged_.heldV[i]); heldAt_[i] = getNormalised(i); }
        }
    }

    // ----- factory programs ------------------------------------------------------------------------------------
    // Shape B indices: 0 Square, 1 Tri, 2 Sine. Tap Div with the MODE dip: 0 S, 1 B, 2 H.
    void addPrograms()
    {
        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        struct KV { int p; float v; };
        auto prog = [&](const char* name, std::initializer_list<KV> kv) {
            std::vector<float> v = def;
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            addProgram(name, v);
        };
        prog("Init", {});                                                       // harmonic, sine, 2 Hz: plays with 6 knobs
        prog("Brownface Swim", { { kTapDiv, 2 }, { kRate, 58 }, { kDepth, 100 }, { kTone, 92 } });
        prog("Surf Shimmer", { { kTapDiv, 0 }, { kRate, 86 }, { kDepth, 70 }, { kTone, 80 } });
        prog("Both Worlds", { { kTapDiv, 1 }, { kRate, 64 }, { kDepth, 96 }, { kTone, 86 } });
        prog("Slow Breath", { { kTapDiv, 0 }, { kRate, 30 }, { kDepth, 90 }, { kSway, 100 }, { kShapeA, 0 }, { kShapeB, 2 } });
        prog("Choppy Square", { { kTapDiv, 0 }, { kRate, 80 }, { kDepth, 120 }, { kShapeA, 2 }, { kShapeB, 0 }, { kSmooth, 30 } });
        prog("Reverse Swell", { { kTapDiv, 0 }, { kRate, 52 }, { kDepth, 110 }, { kSway, 118 }, { kShapeA, 1 }, { kShapeB, 0 } });
        prog("Helicopter", { { kTapDiv, 0 }, { kRate, 118 }, { kDepth, 127 }, { kShapeA, 2 }, { kShapeB, 0 }, { kSmooth, 18 } });
        prog("Ping Pong Pan", { { kTapDiv, 0 }, { kRate, 62 }, { kDepth, 110 }, { kPan, 127 } });
        prog("Wide Harmonic", { { kTapDiv, 2 }, { kRate, 54 }, { kDepth, 96 }, { kTone, 90 }, { kPan, 80 } });
        prog("16th Chop (Sync)", { { kTapDiv, 0 }, { kSteps, 1 }, { kDepth, 120 }, { kSway, 70 }, { kMidiClock, 1 }, { kClockDiv, 6 },
                                   { kRate, 104 } });
        prog("Clave Gate (Sync)", { { kTapDiv, 0 }, { kSteps, 5 }, { kDepth, 127 }, { kSway, 90 }, { kMidiClock, 1 }, { kClockDiv, 6 },
                                    { kRate, 104 }, { kPan, 50 } });
        prog("Gallop Gate (Sync)", { { kTapDiv, 2 }, { kSteps, 4 }, { kDepth, 110 }, { kSway, 76 }, { kMidiClock, 1 }, { kClockDiv, 6 },
                                     { kRate, 104 }, { kTone, 88 } });
        prog("Stereo Stutter (Sync)", { { kTapDiv, 0 }, { kSteps, 1 }, { kDepth, 127 }, { kSway, 84 }, { kPan, 127 }, { kMidiClock, 1 },
                                        { kClockDiv, 6 }, { kRate, 104 }, { kSmooth, 24 } });
        prog("Random Gate", { { kTapDiv, 0 }, { kSteps, 8 }, { kDepth, 120 }, { kSway, 84 }, { kRate, 96 }, { kPan, 64 } });
        prog("Bounce Depth", { { kTapDiv, 2 }, { kRate, 72 }, { kDepth, 110 }, { kDipDepth, 1 }, { kDipBounce, 1 }, { kRamp, 44 } });
        prog("Speeding Up", { { kTapDiv, 0 }, { kRate, 30 }, { kDepth, 100 }, { kDipRate, 1 }, { kDipSweep, 1 }, { kRamp, 40 } });
        prog("Volume Pedal", { { kTapDiv, 0 }, { kDepth, 127 }, { kExpActive, 1 }, { kExpression, 127 } });
        // the BENT page
        prog("Bent: Hot Lamp", { { kTapDiv, 0 }, { kRate, 84 }, { kDepth, 110 }, { kShapeA, 2 }, { kShapeB, 0 }, { kBend, 1 },
                                 { kBLamp, 90 }, { kDrive, 90 } });
        prog("Bent: Starved Boost", { { kTapDiv, 2 }, { kRate, 60 }, { kDepth, 90 }, { kBend, 1 }, { kBBias, 80 }, { kVolume, 112 } });
        prog("Bent: Wah Bleed", { { kTapDiv, 1 }, { kRate, 50 }, { kDepth, 80 }, { kBend, 1 }, { kBBleed, 90 }, { kVolume, 110 } });
        prog("Bent: Ring Cap", { { kTapDiv, 0 }, { kRate, 40 }, { kDepth, 90 }, { kBend, 1 }, { kBCap, 2 }, { kBThrow, 30 } });
        prog("Bent: Tick Tock", { { kTapDiv, 0 }, { kRate, 52 }, { kDepth, 100 }, { kShapeA, 2 }, { kShapeB, 0 }, { kBend, 1 },
                                  { kBTick, 70 }, { kBTouch, 40 } });
    }

    wbl::Engine engine_;
    wbl::Ramper ramper_;
    double fs_ = 48000.0;
    bool prevEngage_ = true;
    // tap tempo
    int64_t sampleCount_ = 0;
    float lastTapN_ = 0.0f;
    double lastTapTime_ = -10.0, rateTapSec_ = 0.0, rampTapSec_ = 0.0;
    float rateAtTap_ = 0.0f, rampAtTap_ = 0.0f;
    // deferred prepare / reset (set from any thread, done on the audio thread)
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    // preset slots: written by the audio thread, read by saveExtraState (UI thread)
    SlotA slots_[2];
    std::atomic<float> eff_[kNumParams];
    std::atomic<bool> held_[kNumParams];
    float heldAt_[kNumParams] = {};
    float lastSave_[2] = { 0.0f, 0.0f };
    int lastPreset_ = 1;
    // a loaded state, handed from loadExtraState (UI thread) to the audio thread
    enum { kStageIdle, kStageWriting, kStageReady, kStageReading };
    Staged staged_{};
    std::atomic<int> stage_{ kStageIdle };
};

GC_PLUGIN_ENTRY(Wobblez)
