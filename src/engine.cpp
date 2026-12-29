#include "engine.h"
#include "coeffs.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <emmintrin.h>
#include <smmintrin.h>

namespace t4222 {

static const double kPi = 3.14159265358979323846;

// Full scale sits 27 steps up a 64-level (+/-31.5) quantizer. TI does not publish this figure;
// it leaves the modulator linear to about 1 dB over full scale so the digital clip acts first.
static const double kFullScaleSteps = 27.0;
static const double kMaxCode = 31.5;
// Pins idle at 1.95 V and swing +/-1.4 V at full scale. Below -0.3 V the protection conducts.
static const double kPinClamp = (1.95 + 0.3) / 1.4;
static const double kOffset = 3.0e-3 / 2.8;                  // 3 mV output offset, 2.8 V peak full scale
static const double kDsdIndex = 0.5;                         // full scale = 50% modulation (0 dB SACD)

static inline d2 both(double v) { return d2{v, v}; }
static inline d2 clampd(d2 v, double lim) {
    return (d2)_mm_max_pd(_mm_min_pd((__m128d)v, _mm_set1_pd(lim)), _mm_set1_pd(-lim));
}
static inline d2 absd(d2 v) { return (d2)_mm_andnot_pd(_mm_set1_pd(-0.0), (__m128d)v); }

// ------------------------------------------------------------------ half-band stages
void HalfUp::init(const double* side, int m, int maxIn) {
    m_ = m; hist_ = 2 * m - 1;
    c_.assign(side, side + m);
    for (auto& c : c_) c *= 2.0;
    buf_.assign(hist_ + maxIn, d2{});
}
void HalfUp::reset() { std::fill(buf_.begin(), buf_.end(), d2{}); }
void HalfUp::run(const d2* in, int n, d2* out) {
    std::memcpy(&buf_[hist_], in, n * sizeof(d2));
    const double* c = c_.data();
    const int m = m_;
    for (int i = 0; i < n; ++i) {
        const d2* x = &buf_[hist_ + i];
        d2 acc{};
        for (int k = 0; k < m; ++k) acc += (x[-(m - 1 - k)] + x[-(m + k)]) * both(c[k]);
        out[2 * i] = acc;
        out[2 * i + 1] = x[-(m - 1)];
    }
    std::memmove(&buf_[0], &buf_[n], hist_ * sizeof(d2));
}

void HalfDown::init(const double* side, int m, int maxIn) {
    m_ = m; hist_ = 2 * m - 1;
    c_.assign(side, side + m);
    even_.assign(hist_ + maxIn / 2, d2{});
    odd_.assign(hist_ + maxIn / 2, d2{});
}
void HalfDown::reset() {
    std::fill(even_.begin(), even_.end(), d2{});
    std::fill(odd_.begin(), odd_.end(), d2{});
}
void HalfDown::run(const d2* in, int n, d2* out) {
    const int h = n / 2, m = m_;
    for (int i = 0; i < h; ++i) { even_[hist_ + i] = in[2 * i]; odd_[hist_ + i] = in[2 * i + 1]; }
    const double* c = c_.data();
    for (int i = 0; i < h; ++i) {
        const d2* x = &odd_[hist_ + i];
        d2 acc = even_[hist_ + i - (m - 1)] * both(0.5);
        for (int k = 0; k < m; ++k) acc += (x[-(m - 1 - k)] + x[-(m + k)]) * both(c[k]);
        out[i] = acc;
    }
    std::memmove(&even_[0], &even_[h], hist_ * sizeof(d2));
    std::memmove(&odd_[0], &odd_[h], hist_ * sizeof(d2));
}

// ------------------------------------------------------------------ JUGGERNAUT (not part of the chip)
void Juggernaut::Svf::set(double f, double q, double fs) {
    double g = std::tan(kPi * f / fs), k = 1.0 / q;
    a1 = 1.0 / (1.0 + g * (g + k)); a2 = g * a1; a3 = g * a2;
}
inline void Juggernaut::Svf::tick(d2 v, d2& bp, d2& lp) {
    d2 v3 = v - ic2;
    bp = both(a1) * ic1 + both(a2) * v3;
    lp = ic2 + both(a2) * ic1 + both(a3) * v3;
    ic1 = bp + bp - ic1;
    ic2 = lp + lp - ic2;
}
void Juggernaut::init(double rate) {
    fs_ = rate;
    auto k = [&](double sec) { return 1.0 - std::exp(-1.0 / (sec * rate)); };
    smooth_ = k(0.02);
    fastA_ = k(0.0007); fastR_ = k(0.060);
    slowA_ = k(0.022); slowR_ = k(0.090);
    compA_ = k(0.006); compR_ = k(0.140);
    hpK_ = 1.0 - std::exp(-2 * kPi * 45.0 / rate);
    shelf_.set(78.0, 0.80, rate);
    bell_.set(290.0, 0.70, rate);
    reset();
}
void Juggernaut::reset() {
    shelf_.ic1 = shelf_.ic2 = bell_.ic1 = bell_.ic2 = d2{};
    fast_ = slow_ = comp_ = hp_ = 0;
    mix_ = 0;
}
void Juggernaut::run(d2* x, int n, const Settings& s) {
    const double target = s.nuke ? 1.0 : 0.0;
    if (target == 0.0 && mix_ < 1e-6) { mix_ = 0; return; }      // out of circuit: bit-exact pass
    for (int i = 0; i < n; ++i) {
        mix_ += smooth_ * (target - mix_);
        y_ += smooth_ * (s.yield - y_);
        w_ += smooth_ * (s.weight * s.yield - w_);
        p_ += smooth_ * (s.punch * s.yield - p_);
        d_ += smooth_ * (s.density * s.yield - d_);
        const d2 in = x[i];
        d2 bp, lp, v = in;

        // WEIGHT: push the bottom octave, clear the mud above it
        shelf_.tick(v, bp, lp);
        v += both(1.05 * w_) * lp;
        bell_.tick(v, bp, lp);
        v -= both(0.32 * w_) * bp;

        // linked detector
        d2 a = absd(v);
        double pk = std::max(a[0], a[1]) + 1e-9;
        fast_ += (pk > fast_ ? fastA_ : fastR_) * (pk - fast_);
        slow_ += (pk > slow_ ? slowA_ : slowR_) * (pk - slow_);

        // PUNCH: lift whatever arrives faster than the slow follower can track
        double tr = std::min(std::max(fast_ / (slow_ + 1e-4) - 1.0, 0.0), 1.5);
        double gain = 1.0 + 0.45 * p_ * tr;

        // DENSITY: parallel compression, 5:1 over -22 dBFS, lifted and folded back under
        comp_ += (pk > comp_ ? compA_ : compR_) * (pk - comp_);
        double over = comp_ * 12.6;
        double cg = over > 1.0 ? std::pow(over, -0.8) : 1.0;
        gain *= 1.0 + d_ * 1.6 * cg;

        // YIELD: hot into an asymmetric soft ceiling that tops out just above converter full scale
        v *= both(gain * (1.0 + 0.9 * y_));
        v += both(0.05 * y_) * v * v;
        const double t = 0.80 - 0.42 * y_, c = 1.16;
        double o[2];
        for (int ch = 0; ch < 2; ++ch) {
            double m = std::fabs(v[ch]);
            o[ch] = m <= t ? v[ch] : std::copysign(t + (c - t) * std::tanh((m - t) / (c - t)), v[ch]);
        }
        x[i] = in + both(mix_) * (d2{o[0], o[1]} - in);
    }
}

// ------------------------------------------------------------------ Antelope Pure2 front end
// Published by Antelope: PCM4222, "multi-stage linear power supply", an analog driver stage that "gently handles
// overloads", +20 dBu full scale, dynamic range 122 dB, THD+N -105 dB. No schematic is public, so the harmonic mix and the
// shape of the overload knee are this model's own. Its oven clock needs nothing here: the clock is already ideal.
static const double kPureNoise = -125.6;                     // dB re full scale in 20 kHz; brings the chip to 122 dB(A)
static const double kPureC2 = 2.6e-6, kPureC3 = 0.98e-5;      // 2nd and 3rd harmonic; bring THD+N to -105 dB at -1 dBFS
static const double kPureKnee = 0.8913, kPureTop = 0.998;    // straight up to -1 dBFS, then bends into a ceiling at full scale
// Supply ripple: about 1.1 Vpp on the reservoir, two regulators in a row at 65 dB each leave 0.1 uV on a 2 Vrms full scale.
// Taken with no rejection at all in the chip, which is the worst case, that is -146 dB, on the signal and on the reference.
static const double kPureRipple = 5.0e-8, kPureRippleHz = 120.0;

void Pure2Front::init(double rate) {
    smooth_ = 1.0 - std::exp(-1.0 / (0.005 * rate));
    noise_ = std::sqrt(0.5 * std::pow(10, kPureNoise / 10) / 20000.0 * rate / 2);
    cr_ = std::cos(2 * kPi * kPureRippleHz / rate);
    sr_ = std::sin(2 * kPi * kPureRippleHz / rate);
}
void Pure2Front::reset(bool on) { mix_ = on ? 1 : 0; c_ = 1; s_ = 0; }
void Pure2Front::seed(uint32_t s) { rng_.s[0] ^= s * 0xD6E8FEB86659FD93ull; for (int i = 0; i < 32; ++i) rng_.next(); }
void Pure2Front::run(d2* x, int n, bool on) {
    const double target = on ? 1.0 : 0.0;
    if (!on && mix_ < 1e-6) { mix_ = 0; return; }            // out of circuit: bit-exact pass
    for (int i = 0; i < n; ++i) {
        mix_ += smooth_ * (target - mix_);
        const double c = c_ * cr_ - s_ * sr_;
        s_ = s_ * cr_ + c_ * sr_;
        c_ = c;
        const double ripple = kPureRipple * (s_ + s_ * c_);  // twice the mains and its octave, close to a sawtooth
        d2 y;
        for (int ch = 0; ch < 2; ++ch) {
            const double v = x[i][ch], m = std::fabs(v);
            double o = m <= kPureKnee ? v : std::copysign(kPureKnee + (kPureTop - kPureKnee) * std::tanh((m - kPureKnee) / (kPureTop - kPureKnee)), v);
            o += o * o * (kPureC2 + kPureC3 * o);
            y[ch] = o * (1.0 + ripple) + ripple + noise_ * rng_.gauss();
        }
        x[i] += both(mix_) * (y - x[i]);
    }
    const double r = 1.5 - 0.5 * (c_ * c_ + s_ * s_);        // hold the oscillator at unit size
    c_ *= r; s_ *= r;
}

// ------------------------------------------------------------------ engine
void Biquad::lowpass(double f, double q, double fs) {
    const double w = 2 * kPi * std::min(f, 0.45 * fs) / fs, al = std::sin(w) / (2 * q), c = std::cos(w), g = 1 / (1 + al);
    b0 = (1 - c) / 2 * g; b1 = (1 - c) * g; b2 = b0; a1 = -2 * c * g; a2 = (1 - al) * g;
}
#define SIDE(a) a, int(sizeof(a) / sizeof(a[0]))

void Engine::prepare(double fs) {
    fs_ = fs;
    osrLog_ = fs <= 54000 ? 7 : fs <= 108000 ? 6 : fs <= 216000 ? 5 : 4;
    preUp_ = osrLog_ - 4;
    const int osr = 1 << osrLog_;
    ra_ = fs * (1 << preUp_);
    meters.modRate = fs * osr;

    up_.assign(osrLog_, HalfUp());
    double pos = 0;                                     // where input sample 0 has got to
    for (int i = 0; i < osrLog_; ++i) {
        int mx = kChunk << i;
        if (i == 0) up_[i].init(SIDE(kUpA), mx);
        else if (i == 1) up_[i].init(SIDE(kUpB), mx);
        else if (i == 2) up_[i].init(SIDE(kUpC), mx);
        else up_[i].init(SIDE(kUpD), mx);
        pos = 2 * pos + up_[i].centre();
    }
    latency_ = int(std::ceil(pos / osr)) + 39;          // 39/fs is the chip's own Classic delay
    int padMax = 0;
    for (int f = 0; f < 3; ++f) {
        auto& d = down_[f];
        d.assign(osrLog_, HalfDown());
        for (int i = 0; i < osrLog_; ++i) {
            int fromEnd = osrLog_ - 1 - i, mx = (kChunk * osr) >> i;
            if (fromEnd == 0) f == 0 ? d[i].init(SIDE(kClassicA), mx) : f == 1 ? d[i].init(SIDE(kLowGdA), mx) : d[i].init(SIDE(kMbmA), mx);
            else if (fromEnd == 1) f == 0 ? d[i].init(SIDE(kClassicB), mx) : f == 1 ? d[i].init(SIDE(kLowGdB), mx) : d[i].init(SIDE(kMbmB), mx);
            else if (fromEnd == 2) f == 0 ? d[i].init(SIDE(kClassicC), mx) : f == 1 ? d[i].init(SIDE(kLowGdC), mx) : d[i].init(SIDE(kMbmC), mx);
            else f < 2 ? d[i].init(SIDE(kChipD), mx) : d[i].init(SIDE(kMbmD), mx);
        }
        long need = latency_;
        for (int i = osrLog_ - 1; i >= 0; --i) need = 2 * need + 1 - d[i].centre();
        padLen_[f] = int(need - long(pos));
        padMax = std::max(padMax, padLen_[f]);
    }
    pad_.assign(padMax + kChunk * osr + 1, d2{});
    a_.assign(kChunk * osr, d2{});
    b_.assign(kChunk * osr, d2{});

    nuke_.init(ra_);
    pure_.init(ra_);
    smooth_ = 1.0 - std::exp(-1.0 / (0.01 * ra_));
    trimSmooth_ = 1.0 - std::exp(-1.0 / (0.01 * fs));
    fadeStep_ = 1.0 / (0.004 * fs);
    peakDecay_ = std::exp(-1.0 / (0.30 * fs));

    // Noise budget: 122 dB at the modulator port, 121 dB at the PCM port (20 kHz, unweighted),
    // with the low-frequency rise of figures 5 and 6 (about 400 Hz corner).
    const double fc = 400.0, band = 20000.0, fsPower = 0.5;
    double psd = fsPower * std::pow(10, -12.2) / (band + fc * std::log(band / 22.0));
    thermal_ = std::sqrt(psd * ra_ / 2);
    const double ratio = 4.0;
    for (int i = 0; i < 6; ++i) {
        double f = 4.0 * std::pow(ratio, i);
        double p = fc * psd * std::log(ratio) * 2 / kPi / f;
        flickK_[i] = 1.0 - std::exp(-2 * kPi * f / ra_);
        flickG_[i] = std::sqrt(p * ra_ / 2);
    }
    refNk_ = 1.0 - std::exp(-2 * kPi * 7000.0 / ra_);        // the reservoir caps roll the reference noise off
    refSigma_ = kRefNoise * std::sqrt((2.0 - refNk_) / refNk_);
    pcmSigma_ = std::sqrt(fsPower * (std::pow(10, -12.1) - std::pow(10, -12.2)) / band * fs / 2);
    dsdSigma_ = pcmSigma_ * std::sqrt(double(1 << osrLog_));
    refK_ = 1.0 - std::exp(-2 * kPi * 30.0 / ra_);
    xtBase_ = 1.0e-7;                                    // -140 dB floor rising to -130 dB at 20 kHz
    xtSlope_ = 3.0e-7 * ra_ / (2 * kPi * 20000.0);
    hpR_ = 1.0 - 2 * kPi * (fs / 48000.0) / fs;          // -3 dB at fs/48000

    hpExt_ = 1.0 - 2 * kPi / fs;                         // 1 Hz, outside the chip

    const double qs[2] = {0.54119610, 1.30656296};
    for (int i = 0; i < 2; ++i) lp_[i].lowpass(50000.0, qs[i], fs);

    dry_[0].assign(latency_, 0.0);
    dry_[1].assign(latency_, 0.0);
    reset();
}

void Engine::reset() {
    for (auto& u : up_) u.reset();
    for (auto& f : down_) for (auto& d : f) d.reset();
    std::fill(pad_.begin(), pad_.end(), d2{});
    for (auto& d : dry_) std::fill(d.begin(), d.end(), 0.0);
    padPos_ = dryPos_ = 0;
    for (auto& v : ms_) v = d2{};
    for (auto& v : ds_) v = d2{};
    for (auto& v : flick_) v = d2{};
    ref_ = refN_ = xt_ = hpx_ = hpy_ = d2{};
    for (auto& q : lp_) q.z1 = q.z2 = d2{};
    nuke_.reset();
    pure_.reset(s_.pure2);
    want(s_.tap, s_.filter);
    selectTap(wantTap_, wantFilter_);
    drive_ = std::pow(10, s_.driveDb / 20);
    trim_ = std::pow(10, (s_.outputDb - (s_.link ? s_.driveDb : 0)) / 20);
    byp_ = s_.bypass ? 1 : 0;
    fade_ = 1;
    // Power up on silence so the offset has settled out of the high-pass before audio arrives.
    double z[2][kChunk];
    for (int i = 0; i < 2 * latency_; i += kChunk) {
        std::memset(z, 0, sizeof z);
        chunk(z[0], z[1], kChunk);
    }
    hpx_ = both(kOffset);
    hpy_ = d2{};
    fade_ = 1;
    for (auto& p : peak_) p = 0;
}

void Engine::want(int tap, int filter) {
    // Above 216 kHz the chip has no PCM output, so DXD sessions run from its modulator port.
    if (fs_ > 216000 && tap == kPcm) tap = kMbm;
    // In Quad Speed only the Low Group Delay filter exists.
    if (fs_ > 108000 && fs_ <= 216000) filter = kLowGroupDelay;
    wantTap_ = tap; wantFilter_ = filter;
}

void Engine::selectTap(int tap, int filter) {
    tap_ = tap; filter_ = filter;
    meters.effectiveTap = tap_;
    meters.effectiveFilter = filter_;
    for (auto& v : ds_) v = d2{};
    for (auto& f : down_) for (auto& d : f) d.reset();
    std::fill(pad_.begin(), pad_.end(), d2{});
}

void Engine::analog(d2* x, int n) {
    const double tgt = std::pow(10, s_.driveDb / 20);
    for (int i = 0; i < n; ++i) { drive_ += smooth_ * (tgt - drive_); x[i] *= both(drive_); }
    nuke_.run(x, n, s_);
    pure_.run(x, n, s_.pure2);
    for (int i = 0; i < n; ++i) {
        d2 v = clampd(x[i], kPinClamp);
        // interchannel leakage
        d2 dv = v - xt_;
        xt_ = v;
        d2 leak = both(xtBase_) * v + both(xtSlope_) * dv;
        // reference: thermal droop across the 100 uF reservoir, plus reference noise
        ref_ += both(refK_) * (v * v - ref_);
        refN_ += both(refNk_) * (both(refSigma_) * d2{rng_.gauss(), rng_.gauss()} - refN_);
        d2 y = v * (both(1.0) - both(5.2e-5) * ref_ + refN_);
        // element mismatch
        d2 v2 = v * v, t = v2 * v * both(1.0 / (kInlWidth * kInlWidth * kInlWidth));
        y += both(kInlStep) * t / (both(1.0) + absd(t)) + v2 * v * (both(kInlC3) + both(kInlC5) * v2);
        y += (d2)_mm_shuffle_pd((__m128d)leak, (__m128d)leak, 1);
        // thermal and flicker noise
        d2 w = {rng_.gauss(), rng_.gauss()};
        d2 q = {rng_.gauss(), rng_.gauss()};
        d2 nse = both(thermal_) * w;
        for (int k = 0; k < 6; ++k) {
            d2 src = (k & 1) ? d2{q[1], q[0]} : q;
            if (k & 2) src = d2{-src[0], src[1]};
            flick_[k] += both(flickK_[k]) * (both(flickG_[k]) * src - flick_[k]);
            nse += flick_[k];
        }
        x[i] = y + nse + both(kOffset);
    }
}

// 6-bit, 5th-order loop. The quantizer error is fed back through NTF(z) - 1.
void Engine::modulator(const d2* x, int n, d2* out) {
    d2 s0 = ms_[0], s1 = ms_[1], s2 = ms_[2], s3 = ms_[3], s4 = ms_[4];
    const d2 c1 = both(kNtfB[1] - kNtfA[1]), c2 = both(kNtfB[2] - kNtfA[2]), c3 = both(kNtfB[3] - kNtfA[3]),
             c4 = both(kNtfB[4] - kNtfA[4]), c5 = both(kNtfB[5] - kNtfA[5]);
    const d2 a1 = both(kNtfA[1]), a2 = both(kNtfA[2]), a3 = both(kNtfA[3]), a4 = both(kNtfA[4]), a5 = both(kNtfA[5]);
    const d2 fs = both(kFullScaleSteps), inv = both(1.0 / kFullScaleSteps), half = both(0.5);
    for (int i = 0; i < n; ++i) {
        d2 w = s0;
        d2 u = x[i] * fs + w;
        d2 d = {dith_.uni(), dith_.uni()};
        d2 v = (d2)_mm_floor_pd((__m128d)(u + d)) + half;
        v = clampd(v, kMaxCode);
        d2 e = clampd(v - u, 2.0);                       // integrators saturate, then recover
        s0 = c1 * e - a1 * w + s1;
        s1 = c2 * e - a2 * w + s2;
        s2 = c3 * e - a3 * w + s3;
        s3 = c4 * e - a4 * w + s4;
        s4 = c5 * e - a5 * w;
        out[i] = v * inv;
    }
    ms_[0] = s0; ms_[1] = s1; ms_[2] = s2; ms_[3] = s3; ms_[4] = s4;
}

void Engine::oneBit(d2* v, int n, bool fast) {
    const double* B = fast ? kDsd128B : kDsd64B;
    const double* A = fast ? kDsd128A : kDsd64A;
    double c[6];
    for (int k = 1; k < 6; ++k) c[k] = B[k] - A[k];
    const double extra = fast ? dsdSigma_ : 0.0;             // 121 dB at 128x; at 64x the loop itself sets 118 dB
    for (int ch = 0; ch < 2; ++ch) {
        double s0 = ds_[0][ch], s1 = ds_[1][ch], s2 = ds_[2][ch], s3 = ds_[3][ch], s4 = ds_[4][ch];
        for (int i = 0; i < n; ++i) {
            double x = std::min(std::max((v[i][ch] + extra * dith_.gauss()) * kDsdIndex, -0.50), 0.50);
            double w = s0, u = x + w;
            double y = u + 0.25 * dith_.uni() >= 0 ? 1.0 : -1.0;
            double e = y - u;
            if (e > 2.0 || e < -2.0) {                               // overload: drain the integrators
                s1 *= 0.5; s2 *= 0.5; s3 *= 0.5; s4 *= 0.5; w *= 0.5;
                e = std::min(std::max(e, -1.5), 1.5);
            }
            s0 = c[1] * e - A[1] * w + s1;
            s1 = c[2] * e - A[2] * w + s2;
            s2 = c[3] * e - A[3] * w + s3;
            s3 = c[4] * e - A[4] * w + s4;
            s4 = c[5] * e - A[5] * w;
            v[i][ch] = y * (1.0 / kDsdIndex);
        }
        ds_[0][ch] = s0; ds_[1][ch] = s1; ds_[2][ch] = s2; ds_[3][ch] = s3; ds_[4][ch] = s4;
    }
}

void Engine::chunk(double* l, double* r, int n) {
    const int osr = 1 << osrLog_;
    d2 *a = a_.data(), *b = b_.data();
    for (int i = 0; i < n; ++i) a[i] = d2{l[i], r[i]};

    int len = n;
    for (int i = 0; i < osrLog_; ++i) {
        if (i == preUp_) analog(a, len);
        up_[i].run(a, len, b);
        std::swap(a, b);
        len *= 2;
    }
    modulator(a, len, b);
    std::swap(a, b);

    const int path = (tap_ == kPcm) ? filter_ : 2;
    const int size = int(pad_.size()), pl = padLen_[path];
    int w = padPos_;
    for (int i = 0; i < len; ++i) {
        pad_[w] = a[i];
        int rd = w - pl;
        a[i] = pad_[rd < 0 ? rd + size : rd];
        if (++w == size) w = 0;
    }
    padPos_ = w;

    if (tap_ == kDsd128) oneBit(a, len, true);
    for (int i = 0; i < osrLog_; ++i) {
        if (i == 1 && tap_ == kDsd64) oneBit(a, len, false);
        down_[path][i].run(a, len, b);
        std::swap(a, b);
        len /= 2;
    }
    (void)osr;

    static const double bits[4] = {8388608.0, 524288.0, 131072.0, 32768.0};
    const double q = bits[s_.word & 3];
    const double trim = std::pow(10, (s_.outputDb - (s_.link ? s_.driveDb : 0)) / 20);
    const bool change = tap_ != wantTap_ || filter_ != wantFilter_;
    for (int i = 0; i < n; ++i) {
        d2 y = a[i];
        if (tap_ == kPcm) {
            d2 g = {outRng_.gauss(), outRng_.gauss()};
            y += both(pcmSigma_) * g;
            d2 h = y - hpx_ + both(hpR_) * hpy_;
            hpx_ = y; hpy_ = h;
            if (s_.hpfL) y[0] = h[0];
            if (s_.hpfR) y[1] = h[1];
            for (int ch = 0; ch < 2; ++ch) {
                double c = y[ch] * q;
                if (s_.word) c += outRng_.uni() + outRng_.uni();                    // triangular PDF
                c = std::floor(c + 0.5);
                if (c > q - 1) { c = q - 1; meters.overflow[ch].fetch_add(1, std::memory_order_relaxed); }
                else if (c < -q) { c = -q; meters.overflow[ch].fetch_add(1, std::memory_order_relaxed); }
                y[ch] = c / q;
            }
        } else {
            // The offset would sit in the DSD or modulator stream; take it off as the next box would.
            d2 h = y - hpx_ + both(hpExt_) * hpy_;
            hpx_ = y; hpy_ = h;
            y = h;
            if (tap_ != kMbm && fs_ > 170000)                                    // the 50 kHz filter DSD playback calls for
                for (auto& q : lp_) y = q.tick(y);
            for (int ch = 0; ch < 2; ++ch)
                if (tap_ == kMbm && std::fabs(y[ch]) > 1.0) meters.overflow[ch].fetch_add(1, std::memory_order_relaxed);
        }
        trim_ += trimSmooth_ * (trim - trim_);
        fade_ = change ? std::max(std::min(fade_, 0.0), fade_ - fadeStep_) : std::min(1.0, fade_ + fadeStep_);
        y *= both(trim_ * std::max(fade_, 0.0));
        l[i] = y[0];
        r[i] = y[1];
    }
    if (change && fade_ <= 0.0) {
        selectTap(wantTap_, wantFilter_);
        fade_ = -latency_ * fadeStep_;                   // stay shut until the new path has filled
    }
}

void Engine::process(double* l, double* r, int n, const Settings& s) {
    const unsigned csr = _mm_getcsr();
    _mm_setcsr(csr | 0x8040);                            // no denormals
    s_ = s;
    want(s.tap, s.filter);

    double drySeg[2][kChunk];
    for (int p = 0; p < n; p += kChunk) {
        const int m = std::min(int(kChunk), n - p);
        double *x[2] = {l + p, r + p};
        int pos = dryPos_;
        for (int i = 0; i < m; ++i) {
            for (int ch = 0; ch < 2; ++ch) {
                double v = x[ch][i];
                if (!std::isfinite(v)) x[ch][i] = v = 0.0;
                peak_[ch] = std::max(float(std::fabs(v)), peak_[ch] * float(peakDecay_));
                drySeg[ch][i] = dry_[ch][pos];
                dry_[ch][pos] = v;
            }
            if (++pos == latency_) pos = 0;
        }
        dryPos_ = pos;
        double wet[2][kChunk];
        std::memcpy(wet[0], x[0], m * sizeof(double));
        std::memcpy(wet[1], x[1], m * sizeof(double));
        chunk(wet[0], wet[1], m);
        const double bt = s.bypass ? 1.0 : 0.0;
        for (int i = 0; i < m; ++i) {
            byp_ += fadeStep_ * (bt > byp_ ? 1 : bt < byp_ ? -1 : 0);
            byp_ = std::min(1.0, std::max(0.0, byp_));
            for (int ch = 0; ch < 2; ++ch) {
                double y = byp_ == 0.0 ? wet[ch][i] : byp_ == 1.0 ? drySeg[ch][i]
                         : wet[ch][i] + byp_ * (drySeg[ch][i] - wet[ch][i]);
                x[ch][i] = y;
                peak_[2 + ch] = std::max(float(std::fabs(y)), peak_[2 + ch] * float(peakDecay_));
            }
        }
    }
    for (int ch = 0; ch < 2; ++ch) { meters.in[ch] = peak_[ch]; meters.out[ch] = peak_[2 + ch]; }
    _mm_setcsr(csr);
}

} // namespace t4222
