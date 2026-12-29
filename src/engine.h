// The 4222 - converter engine.
//
// Signal path, in the order the real part does it:
//   host PCM -> reconstruction to "analog" -> [optional JUGGERNAUT stage] -> [optional Pure 2 front end] -> input pins
//   -> 6-bit delta-sigma modulator at 5.6/6.1 MHz -> decimation filter / DSD engine / modulator port
//   -> high-pass -> digital clip + OVF flag -> word length reduction.
#pragma once
#include <atomic>
#include <cstdint>
#include <vector>

namespace t4222 {

typedef double d2 __attribute__((vector_size(16)));   // left, right

enum Tap { kPcm = 0, kDsd64, kDsd128, kMbm };
enum Filter { kClassic = 0, kLowGroupDelay };
enum WordLength { k24 = 0, k20, k18, k16 };

struct Settings {
    double driveDb = 0.0;       // level into the input pins
    double outputDb = 0.0;      // trim after the converter
    bool link = false;          // take the drive back off after the converter
    int tap = kPcm;
    int filter = kClassic;
    int word = k24;
    bool hpfL = true, hpfR = true;
    bool nuke = false;
    double yield = 0.5, weight = 0.5, punch = 0.5, density = 0.5;
    bool pure2 = false;         // Antelope Pure2: its input stage and mains supply ahead of the same chip
    bool bypass = false;
};

struct Meters {
    std::atomic<float> in[2]{}, out[2]{};
    std::atomic<uint32_t> overflow[2]{};
    std::atomic<int> effectiveTap{0}, effectiveFilter{0};
    std::atomic<double> modRate{0};
};

struct Rng {
    uint64_t s[2] = {0x9E3779B97F4A7C15ull, 0xD1B54A32D192ED03ull};
    uint64_t next() {
        uint64_t a = s[0], b = s[1], r = a + b;
        b ^= a;
        s[0] = ((a << 24) | (a >> 40)) ^ b ^ (b << 16);
        s[1] = (b << 37) | (b >> 27);
        return r;
    }
    double uni() { return double(int64_t(next())) * 5.421010862427522e-20; }     // -0.5..0.5
    double gauss() {                                                             // unit variance
        uint64_t r = next();
        int32_t t = int32_t(r & 0xffff) + int32_t((r >> 16) & 0xffff) + int32_t((r >> 32) & 0xffff) + int32_t(r >> 48);
        return (t - 131070) * (1.7320508075688772 / 65536.0);
    }
};

class HalfUp {
public:
    void init(const double* side, int m, int maxIn);
    void reset();
    void run(const d2* in, int n, d2* out);
    int centre() const { return 2 * m_ - 1; }
private:
    int m_ = 0, hist_ = 0;
    std::vector<double> c_;
    std::vector<d2> buf_;
};

class HalfDown {
public:
    void init(const double* side, int m, int maxIn);
    void reset();
    void run(const d2* in, int n, d2* out);           // n must be even
    int centre() const { return 2 * m_ - 1; }
private:
    int m_ = 0, hist_ = 0;
    std::vector<double> c_;
    std::vector<d2> even_, odd_;
};

struct Biquad {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0;
    d2 z1{}, z2{};
    void lowpass(double f, double q, double fs);
    d2 tick(d2 x) {
        d2 y = x * d2{b0, b0} + z1;
        z1 = x * d2{b1, b1} - y * d2{a1, a1} + z2;
        z2 = x * d2{b2, b2} - y * d2{a2, a2};
        return y;
    }
};

class Juggernaut {
public:
    void init(double rate);
    void reset();
    void run(d2* x, int n, const Settings& s);
private:
    struct Svf { double a1 = 0, a2 = 0, a3 = 0; d2 ic1{}, ic2{}; void set(double f, double q, double fs); void tick(d2 v, d2& bp, d2& lp); };
    double fs_ = 384000, mix_ = 0, y_ = 0, w_ = 0, p_ = 0, d_ = 0, smooth_ = 0;
    double fast_ = 0, slow_ = 0, comp_ = 0, hp_ = 0;
    double fastA_ = 0, fastR_ = 0, slowA_ = 0, slowR_ = 0, compA_ = 0, compR_ = 0, hpK_ = 0;
    Svf shelf_, bell_;
};

// What the Antelope Pure2 puts around the PCM4222, fitted to Antelope's published figures.
class Pure2Front {
public:
    void init(double rate);
    void reset(bool on);
    void seed(uint32_t s);
    void run(d2* x, int n, bool on);
private:
    double mix_ = 0, smooth_ = 0, noise_ = 0;
    double c_ = 1, s_ = 0, cr_ = 1, sr_ = 0;            // supply ripple oscillator
    Rng rng_{{0x9FB21C651E98DF25ull, 0xC2B2AE3D27D4EB4Full}};
};

class Engine {
public:
    static const int kChunk = 16;
    explicit Engine(uint32_t seed = 0) {                 // each channel pair gets its own noise
        rng_.s[0] ^= seed * 0x9E3779B97F4A7C15ull; dith_.s[1] ^= seed * 0xBF58476D1CE4E5B9ull; outRng_.s[0] ^= seed * 0x94D049BB133111EBull;
        for (int i = 0; i < 32; ++i) { rng_.next(); dith_.next(); outRng_.next(); }
        pure_.seed(seed);
    }
    void prepare(double fs);
    void reset();
    void configure(const Settings& s) { s_ = s; }        // call before reset() to start settled
    int latency() const { return latency_; }
    // In place, any block length. Channel pointers may be equal for mono.
    void process(double* l, double* r, int n, const Settings& s);
    Meters meters;

private:
    void chunk(double* l, double* r, int n);
    void analog(d2* x, int n);
    void modulator(const d2* x, int n, d2* v);
    void oneBit(d2* v, int n, bool dsd128);
    void want(int tap, int filter);
    void selectTap(int tap, int filter);

    Settings s_;
    double fs_ = 48000, ra_ = 384000;
    int osrLog_ = 7, preUp_ = 3, latency_ = 0;
    int tap_ = kPcm, filter_ = kClassic, wantTap_ = kPcm, wantFilter_ = kClassic;

    std::vector<HalfUp> up_;
    std::vector<HalfDown> down_[3];         // classic, low group delay, external (DSD / modulator port)
    std::vector<d2> pad_;                   // aligns every path to the same latency
    int padLen_[3] = {0, 0, 0}, padPos_ = 0;
    std::vector<d2> a_, b_;

    Juggernaut nuke_;
    Pure2Front pure_;
    Rng rng_, dith_, outRng_{{0x2545F4914F6CDD1Dull, 0xA0761D6478BD642Full}};
    double drive_ = 1, trim_ = 1, smooth_ = 0, trimSmooth_ = 0;
    double thermal_ = 0, refSigma_ = 0, pcmSigma_ = 0, dsdSigma_ = 0;
    double flickK_[6] = {}, flickG_[6] = {};
    d2 flick_[6] = {};
    d2 ref_{}, refN_{}, xt_{};
    double refNk_ = 0;
    double refK_ = 0, xtBase_ = 0, xtSlope_ = 0;

    d2 ms_[5] = {}, ds_[5] = {};            // modulator and DSD engine integrators
    d2 hpx_{}, hpy_{};
    Biquad lp_[2];
    double hpR_ = 0, hpExt_ = 0;
    double fade_ = 1, fadeStep_ = 0;
    std::vector<double> dry_[2];
    int dryPos_ = 0;
    double byp_ = 0;
    float peak_[4] = {};
    double peakDecay_ = 0;
};

} // namespace t4222
