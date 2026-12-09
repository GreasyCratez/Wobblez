// DSP tests for src/wobble_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
#include "wobble_engine.h"
#include "wobble_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <vector>

using namespace wbl;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine() };
    std::vector<float> L, R;
    explicit Run(const Settings& s) { e->set(s); e->prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const Settings& s, const std::function<float(int)>& fr = nullptr)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), b(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) { a[k] = f(i + k); b[k] = fr ? fr(i + k) : a[k]; }
            e->set(s);
            e->process(a.data(), b.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    float rms(const std::vector<float>& x, int from, int to) const
    {
        double s = 0;
        for (int i = from; i < to; ++i) s += (double)x[i] * x[i];
        return (float)std::sqrt(s / std::max(1, to - from));
    }
    float rms(int from, int to) const { return std::sqrt(0.5f * (rms(L, from, to) * rms(L, from, to) + rms(R, from, to) * rms(R, from, to))); }
    bool finite(float lim = 1.0001f) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
    // RMS envelope in windows of w samples
    std::vector<float> env(const std::vector<float>& x, int w) const
    {
        std::vector<float> o;
        for (size_t i = 0; i + (size_t)w <= x.size(); i += (size_t)w) o.push_back(rms(x, (int)i, (int)i + w));
        return o;
    }
};

static float db(float a, float b) { return 20.0f * std::log10(std::max(a, 1e-9f) / std::max(b, 1e-9f)); }
static std::function<float(int)> sine(float hz, float amp = 0.25f) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static std::function<float(int)> noise(float amp = 0.25f)
{
    auto r = std::make_shared<Rng>(77u);
    return [=](int) { return amp * r->next(); };
}
static float corr(const std::vector<float>& a, const std::vector<float>& b, size_t from = 0)
{
    double ma = 0, mb = 0; size_t n = std::min(a.size(), b.size());
    for (size_t i = from; i < n; ++i) { ma += a[i]; mb += b[i]; }
    ma /= (double)(n - from); mb /= (double)(n - from);
    double sab = 0, saa = 0, sbb = 0;
    for (size_t i = from; i < n; ++i) { sab += (a[i] - ma) * (b[i] - mb); saa += (a[i] - ma) * (a[i] - ma); sbb += (b[i] - mb) * (b[i] - mb); }
    return (float)(sab / std::sqrt(std::max(1e-20, saa * sbb)));
}

int main()
{
    const int N = (int)FS * 4;

    // --- 1. Bypass: the input, bit for bit, once the 10 ms fade is over --------------------------------------------
    {
        Settings s; s.engage = false; s.depth = 127; s.drive = 100; s.tone = 20; s.mode = kHarmonic;
        Run r(s); r.feed(N, noise(), s);
        int diff = 0;
        auto in = noise();
        for (int i = 0; i < N; ++i) { const float x = in(i); if (r.L[(size_t)i] != x || r.R[(size_t)i] != x) ++diff; }
        CHECK(diff == 0, "bypass not bit-exact: %d samples differ", diff);
    }

    // --- 2. Depth 0, standard, noon tone, unity: transparent -------------------------------------------------------
    {
        Settings s; s.depth = 0; s.mode = kStandard; s.tone = 64;
        Run r(s); r.feed(N, noise(), s);
        auto in = noise();
        float maxd = 0;
        for (int i = 0; i < N; ++i) { const float x = in(i); if (i >= 4800) maxd = std::max(maxd, std::fabs(r.L[(size_t)i] - x)); }
        CHECK(maxd < 1e-5f, "depth 0 not transparent: max diff %g", (double)maxd);
        std::printf("depth 0 / noon tone: max deviation from the input %.2g\n", (double)maxd);
    }

    // --- 3. Standard depth 127 sine: dips to silence, rate matches the knob -----------------------------------------
    for (float knob : { 30.0f, 70.0f, 110.0f })
    {
        Settings s; s.depth = 127; s.rate = knob; s.mode = kStandard; s.smooth = 0;
        Run r(s); r.feed(N * 2, [](int) { return 0.5f; }, s);       // DC in: the output is the gain
        float mn = 9, mx = 0; int ups = 0; bool hi = false;
        for (int i = 9600; i < N * 2; ++i)
        {
            const float g = r.L[(size_t)i];
            mn = std::min(mn, g); mx = std::max(mx, g);
            if (!hi && g > 0.4f) { hi = true; ++ups; }
            if (hi && g < 0.1f) hi = false;
        }
        const float sec = (float)(N * 2 - 9600) / FS;
        const float hz = (float)ups / sec;
        const float want = rateHz(knob);
        CHECK(mn < 0.002f, "depth 127 does not reach silence: min %g", (double)mn);
        CHECK(std::fabs(hz - want) <= std::max(0.15f, 0.04f * want) + 1.0f / sec, "rate %g Hz, knob says %g Hz", (double)hz, (double)want);
        std::printf("rate knob %.0f: %.3f Hz measured, %.3f Hz expected; gain %.4f .. %.3f\n", (double)knob, (double)hz, (double)want, (double)mn, (double)mx);
    }

    // --- 4. Harmonic: low and high bands move in opposite directions; at depth 0 the split sums flat ------------------
    {
        Settings s; s.depth = 110; s.rate = 50; s.mode = kHarmonic; s.tone = 64;
        Run lo(s); lo.feed(N, sine(120.0f), s);
        Run hi(s); hi.feed(N, sine(5000.0f), s);
        const auto el = lo.env(lo.L, 960), eh = hi.env(hi.L, 960);
        const float c = corr(el, eh, 10);
        CHECK(c < -0.8f, "harmonic bands not in anti-phase: envelope correlation %.3f", (double)c);
        std::printf("harmonic: low / high band envelope correlation %.3f (anti-phase = -1)\n", (double)c);
        Settings z = s; z.depth = 0;
        for (float f : { 80.0f, 600.0f, 2500.0f, 9000.0f })
        {
            Run r(z); r.feed(N / 2, sine(f), z);
            const float g = db(r.rms(r.L, 9600, N / 2), 0.25f / std::sqrt(2.0f));
            CHECK(std::fabs(g) < 0.1f, "harmonic depth 0 not flat at %g Hz: %+.2f dB", (double)f, (double)g);
        }
    }

    // --- 5. Sway: the rise takes the split of the cycle ---------------------------------------------------------------
    for (float sway : { 10.0f, 64.0f, 118.0f })
    {
        Settings s; s.depth = 127; s.rate = 40; s.sway = sway; s.mode = kStandard; s.smooth = 0; s.shapeA = kTri; s.shapeB = kTri;
        Run r(s); r.feed(N * 2, [](int) { return 0.5f; }, s);
        int rising = 0, total = 0;
        for (int i = 9600; i < N * 2; ++i) { const float d = r.L[(size_t)i] - r.L[(size_t)i - 1]; if (d > 0) ++rising; if (d != 0) ++total; }
        const float frac = (float)rising / (float)std::max(1, total);
        CHECK(std::fabs(frac - swaySplit(sway)) < 0.03f, "sway %g: rise %.3f of the cycle, expected %.3f", (double)sway, (double)frac, (double)swaySplit(sway));
        std::printf("sway %.0f: rising %.3f of the cycle (expected %.3f)\n", (double)sway, (double)frac, (double)swaySplit(sway));
    }

    // --- 6. Square halves and gate steps never click: the gain moves at most ~3 %% per sample -------------------------
    for (int steps : { 0, 1, 8 })
    {
        Settings s; s.depth = 127; s.rate = 120; s.shapeA = kSquare; s.shapeB = wbl::kSquare; s.smooth = 0; s.steps = steps; s.pan = 127;
        Run r(s); r.feed(N, [](int) { return 0.5f; }, s);
        float md = 0;
        for (int i = 1; i < N; ++i) md = std::max({ md, std::fabs(r.L[(size_t)i] - r.L[(size_t)i - 1]), std::fabs(r.R[(size_t)i] - r.R[(size_t)i - 1]) });
        CHECK(md < 0.05f, "steps %d: gain jumps %.3f in one sample", steps, (double)md);
        std::printf("square / steps %d at SMOOTH 0: largest one-sample gain step %.4f\n", steps, (double)md);
    }

    // --- 7. Auto-pan: PAN 127 puts the two sides in anti-phase; PAN 0 keeps them identical ----------------------------
    {
        Settings s; s.depth = 127; s.rate = 50; s.mode = kStandard; s.pan = 127;
        Run r(s); r.feed(N, sine(440.0f), s);
        const float c = corr(r.env(r.L, 480), r.env(r.R, 480), 10);
        CHECK(c < -0.9f, "auto-pan not in anti-phase: %.3f", (double)c);
        std::printf("auto-pan 127: L / R envelope correlation %.3f\n", (double)c);
        s.pan = 0;
        Run m(s); m.feed(N, sine(440.0f), s);
        int diff = 0;
        for (int i = 0; i < N; ++i) if (m.L[(size_t)i] != m.R[(size_t)i]) ++diff;
        CHECK(diff == 0, "pan 0: L and R differ on %d samples", diff);
    }

    // --- 8. Steps: the Offbeat pattern opens only the odd steps; locked to the song position ------------------------
    {
        Settings s; s.depth = 127; s.steps = 2; s.sway = 127; s.smooth = 0; s.periodSec = 0.125; s.lockCycles = 0.0;
        Run r(s);
        Settings s2 = s; s2.lockCycles = -1.0;                       // lock once at the start, then run free
        r.e->set(s); r.e->prepare(FS);
        r.feed(N, [](int) { return 0.5f; }, s2);
        const int per = (int)(0.125f * FS);
        int bad = 0;
        for (int k = 0; k < 16; ++k)
        {
            const float g = r.L[(size_t)(k * per + per / 2)];
            const bool open = g > 0.25f;
            if (open != ((k & 1) == 1)) ++bad;
        }
        CHECK(bad == 0, "offbeat pattern wrong on %d of 16 steps", bad);
        // ping-pong: with PAN 127 an open odd step is loud on the right only
        Settings p = s2; p.pan = 127; p.steps = 1;
        Run q(p); q.feed(N, [](int) { return 0.5f; }, p);
        const float lEven = q.L[(size_t)(2 * per + per / 2)], rEven = q.R[(size_t)(2 * per + per / 2)];
        const float lOdd = q.L[(size_t)(3 * per + per / 2)], rOdd = q.R[(size_t)(3 * per + per / 2)];
        CHECK(lEven > 0.25f && rEven < 0.02f && rOdd > 0.25f && lOdd < 0.02f, "ping-pong: even L %.3f R %.3f, odd L %.3f R %.3f",
              (double)lEven, (double)rEven, (double)lOdd, (double)rOdd);
        std::printf("steps: offbeat pattern right on all 16 steps; ping-pong even L %.2f / R %.2f, odd L %.2f / R %.2f\n",
                    (double)lEven, (double)rEven, (double)lOdd, (double)rOdd);
    }

    // --- 9. Bend down: bit-identical to the stock path, whatever the bend knobs say --------------------------------
    for (int base = 0; base < 3; ++base)
    {
        Settings s; s.depth = 90; s.mode = base; s.rate = 60 + 20 * base; s.shapeA = base; s.pan = 40.0f * base;
        Settings b = s; b.bLamp = 100; b.bBias = 100; b.bBleed = 100; b.bTouch = 100; b.bTick = 100; b.bThrow = 100; b.bCap = 2;
        b.bend = false;
        Run r1(s); r1.feed(N, noise(), s);
        Run r2(b); r2.feed(N, noise(), b);
        int diff = 0;
        for (int i = 0; i < N; ++i) if (r1.L[(size_t)i] != r2.L[(size_t)i] || r1.R[(size_t)i] != r2.R[(size_t)i]) ++diff;
        CHECK(diff == 0, "bend down not bit-identical (base %d): %d samples differ", base, diff);
    }

    // --- 10. Every bend at full, every cap: finite and bounded ------------------------------------------------------
    for (int cap = 0; cap < 3; ++cap)
        for (int mode = 0; mode < 3; ++mode)
        {
            Settings s; s.depth = 127; s.mode = mode; s.rate = 90; s.bend = true; s.bCap = cap; s.drive = 127;
            s.bLamp = 127; s.bBias = 127; s.bBleed = 127; s.bTouch = 127; s.bTick = 127; s.bThrow = 127; s.shapeA = kSquare;
            Run r(s); r.feed(N, noise(0.9f), s);
            CHECK(r.finite(), "bends at full, cap %d mode %d: not finite or over 1", cap, mode);
        }

    // --- 11. Fuzz: random settings every block, 20 s ----------------------------------------------------------------
    {
        Rng rr(4242u);
        Settings s; Run r(s);
        const int n = (int)FS * 20;
        std::vector<float> a(B), bb(B), oa(B), ob(B);
        bool ok = true;
        auto in = noise(0.8f);
        for (int i = 0; i < n; i += B)
        {
            auto u = [&] { return rr.uni() * 127.0f; };
            if (rr.uni() < 0.3f)
            {
                s.volume = u(); s.drive = u(); s.tone = u(); s.rate = u(); s.depth = u(); s.sway = u(); s.pan = u(); s.smooth = u();
                s.shapeA = (int)(rr.uni() * 2.99f); s.shapeB = (int)(rr.uni() * 2.99f); s.mode = (int)(rr.uni() * 2.99f);
                s.steps = (int)(rr.uni() * 8.99f); s.engage = rr.uni() < 0.85f; s.bend = rr.uni() < 0.5f;
                s.bLamp = u(); s.bBias = u(); s.bBleed = u(); s.bTouch = u(); s.bTick = u(); s.bThrow = u(); s.bCap = (int)(rr.uni() * 2.99f);
                s.periodSec = rr.uni() < 0.3f ? 0.02 + rr.uni() : 0.0;
                s.lockCycles = rr.uni() < 0.2f ? rr.uni() * 1000.0 : -1.0;
                s.direct = rr.uni() < 0.1f; s.directPos = rr.uni();
            }
            for (int k = 0; k < B; ++k) { a[k] = in(i + k); bb[k] = in(i + k + 7); }
            r.e->set(s);
            r.e->process(a.data(), bb.data(), oa.data(), ob.data(), B);
            for (int k = 0; k < B; ++k) if (!std::isfinite(oa[k]) || !std::isfinite(ob[k]) || std::fabs(oa[k]) > 1.0001f || std::fabs(ob[k]) > 1.0001f) ok = false;
        }
        CHECK(ok, "fuzz: output not finite or over 1");
    }

    // --- 12. Level: the defaults against bypass (noise) ---------------------------------------------------------------
    {
        Settings s; s.depth = 84; s.rate = 70; s.tone = 76; s.mode = kHarmonic;
        Run r(s); r.feed(N, noise(), s);
        const float g = db(r.rms(9600, N), 0.25f / std::sqrt(3.0f));
        std::printf("Init (harmonic, depth 84, tone 76) vs bypass: %+.2f dB\n", (double)g);
        CHECK(g > -2.0f && g < 2.5f, "Init level %+.2f dB", (double)g);
        for (int mode = 0; mode < 3; ++mode)
            for (float d : { 64.0f, 127.0f })
            {
                Settings m; m.depth = d; m.mode = mode;
                Run q(m); q.feed(N, noise(), m);
                std::printf("  mode %c depth %3.0f: %+.2f dB vs bypass\n", "SBH"[mode], (double)d, (double)db(q.rms(9600, N), 0.25f / std::sqrt(3.0f)));
            }
    }

    // --- 13. CPU ------------------------------------------------------------------------------------------------------
    {
        Settings s; s.mode = kBoth; s.pan = 64; s.bend = true; s.bBleed = 60; s.bTouch = 30;
        Run r(s);
        const int n = (int)FS * 30;
        std::vector<float> a(B, 0.1f), bb(B, 0.1f), oa(B), ob(B);
        const auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < n; i += B) r.e->process(a.data(), bb.data(), oa.data(), ob.data(), B);
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("CPU: %.2f %% of one core (mode B, pan, two bends) on this computer\n", 100.0 * sec / 30.0);
    }

    std::printf(fails ? "\n%d FAILED\n" : "\nall DSP tests passed\n", fails);
    return fails ? 1 : 0;
}
