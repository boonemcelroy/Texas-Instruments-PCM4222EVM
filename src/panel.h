// The 4222 - panel drawing and hit testing. No platform code, so tests can render it anywhere.
#pragma once
#include "params.h"
#include <cstdint>
#include <vector>

namespace t4222 {

struct PanelState {
    double norm[kNumParams] = {};
    bool ovf[2] = {};
    int focus = -1;             // switch under the mouse
};

class Panel {
public:
    static const int kW = 1180, kH = 760;
    Panel();
    ~Panel();
    void setSize(int w, int h);
    int width() const { return w_; }
    int height() const { return h_; }
    int hit(int x, int y) const;                    // ParamId or -1
    const uint32_t* draw(const PanelState& s);      // BGRA, top-down
private:
    struct Image { int w = 0, h = 0; std::vector<uint32_t> px; };
    void compose(const PanelState& s);
    void rect(double x, double y, double w, double h, uint32_t rgb, double a);
    void glow(double x, double y, double r, uint32_t rgb, double a);
    double text(double x, double y, double size, const char* t, uint32_t rgb, double a = 1.0, int align = 0);
    void blend(int x, int y, uint32_t rgb, double a);

    Image src_[2], art_[2];                         // every switch down, every switch up
    std::vector<uint32_t> base_, out_;
    int w_ = 0, h_ = 0;
    double k_ = 1;
    unsigned sw_ = ~0u;
    void* font_ = nullptr;
};

} // namespace t4222
