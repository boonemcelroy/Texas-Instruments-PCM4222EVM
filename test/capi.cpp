// C interface so the measurement scripts can drive the engine directly.
#include "../src/engine.h"
#include <algorithm>
using namespace t4222;
extern "C" {
Engine* e_new(double fs) { auto* e = new Engine; e->prepare(fs); return e; }
void e_free(Engine* e) { delete e; }
int e_latency(Engine* e) { return e->latency(); }
void e_seed(Engine*) {}
unsigned e_ovf(Engine* e, int ch) { return e->meters.overflow[ch]; }
int e_tap(Engine* e) { return e->meters.effectiveTap; }
// p: drive, out, link, tap, filter, word, hpfL, hpfR, nuke, yield, weight, punch, density, bypass, pure2
void e_run(Engine* e, double* l, double* r, int n, const double* p, int block) {
    Settings s;
    s.driveDb = p[0]; s.outputDb = p[1]; s.link = p[2] > 0; s.tap = int(p[3]); s.filter = int(p[4]); s.word = int(p[5]);
    s.hpfL = p[6] > 0; s.hpfR = p[7] > 0; s.nuke = p[8] > 0; s.yield = p[9]; s.weight = p[10]; s.punch = p[11];
    s.density = p[12]; s.bypass = p[13] > 0; s.pure2 = p[14] > 0;
    for (int i = 0; i < n; i += block) e->process(l + i, r + i, std::min(block, n - i), s);
}
}
