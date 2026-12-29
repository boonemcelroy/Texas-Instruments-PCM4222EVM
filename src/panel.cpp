#include "panel.h"
#include "layout.h"
#include <algorithm>
#include <cstring>

#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_STATIC
#define STBI_ONLY_JPEG
#define STBI_NO_STDIO
#include "../third_party/stb_image.h"
#define STB_TRUETYPE_IMPLEMENTATION
#define STBTT_STATIC
#include "../third_party/stb_truetype.h"

extern "C" {
extern const unsigned char kArt00[], kArt01[], kFont[];
extern const unsigned int kArt00Size, kArt01Size;
}

namespace t4222 {

// The evaluation module's own DIP switches, and the Pure 2 button on the floor of the box. r = x, y, width, height.
struct Spot { int id; const float* r; };
static const Spot kSwitches[] = {{pDf, L_df}, {pHpfL, L_hpfl}, {pHpfR, L_hpfr}, {pOwl0, L_owl0},
                                 {pOwl1, L_owl1}, {pDsdEn, L_dsden}, {pDsdMode, L_dsdmode}, {pModEn, L_moden}, {pPure2, L_pure2}};

static inline uint32_t mix(uint32_t a, uint32_t b, int t) {  // t 0..256
    uint32_t rb = (((a & 0xff00ff) * (256 - t) + (b & 0xff00ff) * t) >> 8) & 0xff00ff;
    uint32_t g = (((a & 0x00ff00) * (256 - t) + (b & 0x00ff00) * t) >> 8) & 0x00ff00;
    return 0xff000000u | rb | g;
}

Panel::Panel() {
    const unsigned char* d[2] = {kArt00, kArt01};
    const unsigned int n[2] = {kArt00Size, kArt01Size};
    for (int i = 0; i < 2; ++i) {
        int c;
        unsigned char* p = stbi_load_from_memory(d[i], int(n[i]), &src_[i].w, &src_[i].h, &c, 3);
        if (!p) continue;
        src_[i].px.resize(size_t(src_[i].w) * src_[i].h);
        for (size_t k = 0; k < src_[i].px.size(); ++k)
            src_[i].px[k] = 0xff000000u | (p[3 * k] << 16) | (p[3 * k + 1] << 8) | p[3 * k + 2];
        stbi_image_free(p);
    }
    auto* f = new stbtt_fontinfo;
    stbtt_InitFont(f, kFont, 0);
    font_ = f;
}
Panel::~Panel() { delete static_cast<stbtt_fontinfo*>(font_); }

void Panel::setSize(int w, int h) {
    if (w < 64 || h < 64 || (w == w_ && h == h_)) return;
    w_ = w; h_ = h;
    k_ = double(w) / kW;
    // separable resample with a triangle filter that widens when shrinking
    auto weights = [](int from, int to) {
        struct Tap { int first; std::vector<float> w; };
        std::vector<Tap> t(to);
        double s = double(from) / to, r = std::max(1.0, s);
        for (int i = 0; i < to; ++i) {
            double c = (i + 0.5) * s - 0.5;
            int a = std::max(0, int(std::ceil(c - r))), b = std::min(from - 1, int(std::floor(c + r)));
            double sum = 0;
            t[i].first = a;
            for (int k = a; k <= b; ++k) { double v = std::max(0.0, 1.0 - std::fabs(k - c) / r) + 1e-6; t[i].w.push_back(float(v)); sum += v; }
            for (auto& v : t[i].w) v = float(v / sum);
        }
        return t;
    };
    for (int n = 0; n < 2; ++n) {
        const Image& s = src_[n];
        Image& o = art_[n];
        o.w = w; o.h = h;
        o.px.assign(size_t(w) * h, 0xff000000u);
        if (s.px.empty()) continue;
        auto wx = weights(s.w, w), wy = weights(s.h, h);
        std::vector<float> tmp(size_t(w) * s.h * 3);
        for (int y = 0; y < s.h; ++y) {
            const uint32_t* row = &s.px[size_t(y) * s.w];
            float* q = &tmp[size_t(y) * w * 3];
            for (int x = 0; x < w; ++x, q += 3) {
                float r = 0, g = 0, b = 0;
                const uint32_t* p = row + wx[x].first;
                for (float v : wx[x].w) { uint32_t c = *p++; r += v * ((c >> 16) & 255); g += v * ((c >> 8) & 255); b += v * (c & 255); }
                q[0] = r; q[1] = g; q[2] = b;
            }
        }
        std::vector<float> acc(size_t(w) * 3);
        for (int y = 0; y < h; ++y) {
            std::fill(acc.begin(), acc.end(), 0.5f);
            int sy = wy[y].first;
            for (float v : wy[y].w) { const float* q = &tmp[size_t(sy++) * w * 3]; for (int i = 0; i < w * 3; ++i) acc[i] += v * q[i]; }
            uint32_t* d = &o.px[size_t(y) * w];
            for (int x = 0; x < w; ++x) d[x] = 0xff000000u | (uint32_t(acc[3 * x]) << 16) | (uint32_t(acc[3 * x + 1]) << 8) | uint32_t(acc[3 * x + 2]);
        }
    }
    base_.assign(size_t(w) * h, 0);
    out_.assign(size_t(w) * h, 0);
    sw_ = ~0u;
}

int Panel::hit(int px, int py) const {
    double x = px / k_, y = py / k_;
    int best = -1;                                          // small levers: allow a near miss, nearest one wins
    double nearest = 1e9;
    for (auto& s : kSwitches) {
        const double dx = std::fabs(x - s.r[0]), dy = std::fabs(y - s.r[1]);
        if (dx > s.r[2] / 2 + 6 || dy > s.r[3] / 2 + 6 || dx + dy >= nearest) continue;
        best = s.id;
        nearest = dx + dy;
    }
    return best;
}

void Panel::blend(int x, int y, uint32_t rgb, double a) {
    if (x < 0 || y < 0 || x >= w_ || y >= h_ || a <= 0) return;
    uint32_t& d = out_[size_t(y) * w_ + x];
    d = mix(d, rgb, int(std::min(1.0, a) * 256));
}
void Panel::rect(double x, double y, double w, double h, uint32_t rgb, double a) {
    int x0 = int(std::lround(x * k_)), x1 = int(std::lround((x + w) * k_)), y0 = int(std::lround(y * k_)), y1 = int(std::lround((y + h) * k_));
    for (int j = y0; j < std::max(y1, y0 + 1); ++j) for (int i = x0; i < x1; ++i) blend(i, j, rgb, a);
}
void Panel::glow(double cx, double cy, double r, uint32_t rgb, double a) {
    cx *= k_; cy *= k_; r *= k_;
    for (int y = int(cy - r); y <= int(cy + r); ++y)
        for (int x = int(cx - r); x <= int(cx + r); ++x) {
            if (x < 0 || y < 0 || x >= w_ || y >= h_) continue;
            double d = std::hypot(x - cx, y - cy) / r;
            if (d >= 1) continue;
            double v = a * (1 - d) * (1 - d);
            uint32_t& p = out_[size_t(y) * w_ + x];
            int c[3];
            for (int i = 0; i < 3; ++i) c[i] = std::min(255, int(((p >> (16 - 8 * i)) & 255) + v * ((rgb >> (16 - 8 * i)) & 255)));
            p = 0xff000000u | (c[0] << 16) | (c[1] << 8) | c[2];
        }
}
double Panel::text(double x, double y, double size, const char* t, uint32_t rgb, double a, int align) {
    auto* f = static_cast<stbtt_fontinfo*>(font_);
    float s = stbtt_ScaleForPixelHeight(f, float(size * k_));
    double w = 0;
    for (const char* c = t; *c; ++c) { int adv, lsb; stbtt_GetCodepointHMetrics(f, *c, &adv, &lsb); w += adv * s; }
    double px = x * k_ - (align == 2 ? w : align == 1 ? w / 2 : 0), py = y * k_;
    unsigned char bm[96 * 96];
    for (const char* c = t; *c; ++c) {
        int adv, lsb, x0, y0, x1, y1;
        stbtt_GetCodepointHMetrics(f, *c, &adv, &lsb);
        float fx = float(px - std::floor(px));
        stbtt_GetCodepointBitmapBoxSubpixel(f, *c, s, s, fx, 0, &x0, &y0, &x1, &y1);
        int gw = std::min(96, x1 - x0), gh = std::min(96, y1 - y0);
        if (gw > 0 && gh > 0) {
            stbtt_MakeCodepointBitmapSubpixel(f, bm, gw, gh, gw, s, s, fx, 0, *c);
            for (int j = 0; j < gh; ++j) for (int i = 0; i < gw; ++i)
                if (bm[j * gw + i]) blend(int(std::floor(px)) + x0 + i, int(std::lround(py)) + y0 + j, rgb, a * bm[j * gw + i] / 255.0);
        }
        px += adv * s;
    }
    return w / k_;
}

void Panel::compose(const PanelState& s) {
    unsigned sw = 0;
    for (auto& q : kSwitches) sw = sw * 2 + (s.norm[q.id] >= 0.5);
    if (sw == sw_) return;
    sw_ = sw;
    base_ = art_[0].px;
    for (auto& q : kSwitches) {                             // take each raised switch from the second picture
        if (s.norm[q.id] < 0.5) continue;
        const int x0 = std::max(0, int(std::lround((q.r[0] - q.r[2] / 2) * k_))), x1 = std::min(w_, int(std::lround((q.r[0] + q.r[2] / 2) * k_)));
        const int y0 = std::max(0, int(std::lround((q.r[1] - q.r[3] / 2) * k_))), y1 = std::min(h_, int(std::lround((q.r[1] + q.r[3] / 2) * k_)));
        for (int y = y0; y < y1; ++y)
            std::copy(&art_[1].px[size_t(y) * w_ + x0], &art_[1].px[size_t(y) * w_ + x0] + (x1 - x0), &base_[size_t(y) * w_ + x0]);
    }
}

const uint32_t* Panel::draw(const PanelState& s) {
    if (!w_) return nullptr;
    compose(s);
    std::memcpy(out_.data(), base_.data(), out_.size() * 4);

    // the module's two overflow LEDs
    const float* led[2] = {L_ovfl, L_ovfr};
    for (int i = 0; i < 2; ++i) if (s.ovf[i]) {
        glow(led[i][0], led[i][1], 34, 0xff2010, 0.85);
        glow(led[i][0], led[i][1], 11, 0xffd0b0, 1.6);
    }

    if (s.norm[pPure2] >= 0.5) glow(L_pure2[0], L_pure2[1], 95, 0xbcd8ff, 0.30);     // light from the button ring

    // name and state of the switch under the mouse
    for (auto& q : kSwitches) {
        if (q.id != s.focus) continue;
        const bool wordPin = q.id == pOwl0 || q.id == pOwl1;
        static const char* word[4] = {"24-bit", "20-bit", "18-bit", "16-bit"};
        char t[96];
        std::snprintf(t, sizeof t, "%s: %s", kParams[q.id].help,
                      wordPin ? word[wordFrom(s.norm[pOwl1] >= .5, s.norm[pOwl0] >= .5)] : paramText(q.id, s.norm[q.id]).c_str());
        const double size = 17, w = 16 + 0.45 * size * std::strlen(t), h = 24;
        const bool below = q.r[1] > kH / 2;                 // stay clear of the printed pin names
        const double x = std::min(kW - w - 8, std::max(8.0, q.r[0] - w / 2)), y = below ? q.r[1] + q.r[3] / 2 + 5 : q.r[1] - q.r[3] / 2 - h - 5;
        rect(x, y, w, h, 0x0c0a08, 0.90);
        text(x + w / 2, y + 17, size, t, 0xf0e6d2, 1, 1);
    }
    return out_.data();
}

} // namespace t4222
