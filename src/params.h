// Parameters shared by the processor, the panel and the tests.
#pragma once
#include "engine.h"
#include <cmath>
#include <cstdio>
#include <string>

namespace t4222 {

enum ParamId {
    pDrive = 0, pOutput, pLink, pBypass, pNuke, pYield, pWeight, pPunch, pDensity,
    pDf, pHpfL, pHpfR, pOwl0, pOwl1, pDsdEn, pDsdMode, pModEn, pPure2, kNumParams
};

struct ParamInfo {
    const char* name;
    const char* unit;
    double lo, hi, def;         // plain range; switches are 0..1
    bool isSwitch;
    const char* off;
    const char* on;
    const char* help;           // shown beside the switch
};

static const ParamInfo kParams[kNumParams] = {
    {"Drive", "dB", -12, 24, 0, false, "", "", "level into the pins"},
    {"Output", "dB", -24, 12, 0, false, "", "", "trim after the chip"},
    {"Link", "", 0, 1, 0, true, "Off", "On", "output follows drive"},
    {"Bypass", "", 0, 1, 0, true, "Off", "On", "latency matched"},
    {"Juggernaut", "", 0, 1, 0, true, "Safe", "Armed", "not part of the chip"},
    {"Yield", "%", 0, 100, 50, false, "", "", "how hard it hits"},
    {"Weight", "%", 0, 100, 50, false, "", "", "bottom octave"},
    {"Punch", "%", 0, 100, 50, false, "", "", "transient lift"},
    {"Density", "%", 0, 100, 50, false, "", "", "parallel squeeze"},
    {"DF Filter", "", 0, 1, 0, true, "Classic", "Low Delay", "decimation filter"},
    {"HPFDL", "", 0, 1, 0, true, "On", "Off", "left high-pass"},
    {"HPFDR", "", 0, 1, 0, true, "On", "Off", "right high-pass"},
    {"OWL0", "", 0, 1, 0, true, "LO", "HI", "word length"},
    {"OWL1", "", 0, 1, 0, true, "LO", "HI", "word length"},
    {"DSDEN", "", 0, 1, 0, true, "PCM", "DSD", "listen to"},
    {"DSD Rate", "", 0, 1, 0, true, "64x", "128x", "DSD rate"},
    {"MODEN", "", 0, 1, 0, true, "Off", "On", "raw 6-bit output"},
    {"Pure 2", "", 0, 1, 0, true, "Off", "On", "Antelope Pure 2"},
};

inline double toPlain(int id, double n) { return kParams[id].lo + n * (kParams[id].hi - kParams[id].lo); }
inline double toNorm(int id, double v) { return (v - kParams[id].lo) / (kParams[id].hi - kParams[id].lo); }

inline WordLength wordFrom(bool owl1, bool owl0) {          // datasheet table 7
    return owl1 ? (owl0 ? k16 : k20) : (owl0 ? k18 : k24);
}

inline Settings settingsFrom(const double* norm) {
    auto on = [&](int i) { return norm[i] >= 0.5; };
    Settings s;
    s.driveDb = toPlain(pDrive, norm[pDrive]);
    s.outputDb = toPlain(pOutput, norm[pOutput]);
    s.link = on(pLink);
    s.bypass = on(pBypass);
    s.pure2 = on(pPure2);
    s.nuke = on(pNuke);
    s.yield = norm[pYield]; s.weight = norm[pWeight]; s.punch = norm[pPunch]; s.density = norm[pDensity];
    s.filter = on(pDf) ? kLowGroupDelay : kClassic;
    s.hpfL = !on(pHpfL);                                    // the pins are "disable, active high"
    s.hpfR = !on(pHpfR);
    s.word = wordFrom(on(pOwl1), on(pOwl0));
    s.tap = on(pModEn) ? kMbm : on(pDsdEn) ? (on(pDsdMode) ? kDsd128 : kDsd64) : kPcm;
    return s;
}

inline std::string paramText(int id, double n) {
    const ParamInfo& p = kParams[id];
    if (p.isSwitch) return n >= 0.5 ? p.on : p.off;
    char b[32];
    if (p.lo < 0) std::snprintf(b, sizeof b, "%+.1f", toPlain(id, n));
    else std::snprintf(b, sizeof b, "%.0f", toPlain(id, n));
    return b;
}

} // namespace t4222
