#include "plugin.h"
#include "base/source/fstreamer.h"
#include "pluginterfaces/base/ustring.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include "public.sdk/source/main/pluginfactory.h"
#include "public.sdk/source/vst/vstparameters.h"
#include <algorithm>
#include <cstdlib>
#include <cstring>

using namespace Steinberg;
using namespace Steinberg::Vst;

namespace t4222 {

static void toStr(String128 dst, const std::string& s) { UString(dst, 128).fromAscii(s.c_str()); }

class PanelParam : public Parameter {
public:
    explicit PanelParam(int id) : id_(id) {
        const ParamInfo& p = kParams[id];
        toStr(info.title, p.name);
        toStr(info.shortTitle, p.name);
        toStr(info.units, p.unit);
        info.id = ParamID(id);
        info.unitId = kRootUnitId;
        info.stepCount = p.isSwitch ? 1 : 0;
        info.defaultNormalizedValue = valueNormalized = toNorm(id, p.def);
        info.flags = ParameterInfo::kCanAutomate | (id == pBypass ? ParameterInfo::kIsBypass : 0) | (p.isSwitch ? ParameterInfo::kIsList : 0);
    }
    void toString(ParamValue n, String128 s) const SMTG_OVERRIDE { toStr(s, paramText(id_, n)); }
    bool fromString(const TChar* s, ParamValue& n) const SMTG_OVERRIDE {
        char a[128] = {};
        UString(const_cast<TChar*>(s), 128).toAscii(a, 127);
        if (kParams[id_].isSwitch) {
            if (!strcmp(a, kParams[id_].on)) { n = 1; return true; }
            if (!strcmp(a, kParams[id_].off)) { n = 0; return true; }
        }
        char* e;
        double v = std::strtod(a, &e);
        if (e == a) return false;
        n = std::min(1.0, std::max(0.0, toNorm(id_, v)));
        return true;
    }
    ParamValue toPlain(ParamValue n) const SMTG_OVERRIDE { return t4222::toPlain(id_, n); }
    ParamValue toNormalized(ParamValue v) const SMTG_OVERRIDE { return toNorm(id_, v); }
private:
    int id_;
};

tresult PLUGIN_API Plugin::initialize(FUnknown* context) {
    tresult r = SingleComponentEffect::initialize(context);
    if (r != kResultOk) return r;
    addAudioInput(STR16("In"), SpeakerArr::kStereo);
    addAudioOutput(STR16("Out"), SpeakerArr::kStereo);
    for (int i = 0; i < kNumParams; ++i) {
        parameters.addParameter(new PanelParam(i));
        value_[i] = toNorm(i, kParams[i].def);
    }
    return kResultOk;
}

tresult PLUGIN_API Plugin::setBusArrangements(SpeakerArrangement* in, int32 nIn, SpeakerArrangement* out, int32 nOut) {
    if (nIn != 1 || nOut != 1 || in[0] != out[0]) return kResultFalse;
    int ch = SpeakerArr::getChannelCount(in[0]);
    if (ch < 1 || ch > 32) return kResultFalse;
    if (auto* b = FCast<AudioBus>(audioInputs.at(0))) b->setArrangement(in[0]);
    if (auto* b = FCast<AudioBus>(audioOutputs.at(0))) b->setArrangement(out[0]);
    channels_ = ch;
    return kResultTrue;
}

tresult PLUGIN_API Plugin::canProcessSampleSize(int32 size) {
    return size == kSample32 || size == kSample64 ? kResultTrue : kResultFalse;
}

Settings Plugin::settings() const {
    double n[kNumParams];
    for (int i = 0; i < kNumParams; ++i) n[i] = value_[i].load(std::memory_order_relaxed);
    return settingsFrom(n);
}

void Plugin::build() {
    const double fs = processSetup.sampleRate > 0 ? processSetup.sampleRate : 48000;
    const size_t pairs = size_t(channels_ + 1) / 2;
    const size_t block = size_t(std::max<int32>(processSetup.maxSamplesPerBlock, 32));
    for (auto& s : scratch_) if (s.size() < block) s.assign(block, 0.0);
    if (engines_.size() != pairs || builtFs_ != fs) {
        engines_.clear();
        for (size_t i = 0; i < pairs; ++i) {
            engines_.emplace_back(new Engine(uint32_t(i)));
            engines_.back()->configure(settings());
            engines_.back()->prepare(fs);
        }
        builtFs_ = fs;
    } else {
        for (auto& e : engines_) { e->configure(settings()); e->reset(); }
    }
    shared.fs = fs;
    shared.tap = engines_[0]->meters.effectiveTap.load();
    shared.filter = engines_[0]->meters.effectiveFilter.load();
}

tresult PLUGIN_API Plugin::setActive(TBool state) {
    if (state) build();
    else for (int c = 0; c < 2; ++c) { shared.in[c] = 0.f; shared.out[c] = 0.f; }
    return SingleComponentEffect::setActive(state);
}

tresult PLUGIN_API Plugin::setProcessing(TBool) { return kResultOk; }

uint32 PLUGIN_API Plugin::getLatencySamples() {
    // about 101 samples to rebuild the analog signal, plus the chip's own 39/fs
    return engines_.empty() ? 140 : uint32(engines_[0]->latency());
}
uint32 PLUGIN_API Plugin::getTailSamples() { return 4096; }

tresult PLUGIN_API Plugin::process(ProcessData& data) {
    if (data.inputParameterChanges) {
        int32 n = data.inputParameterChanges->getParameterCount();
        for (int32 i = 0; i < n; ++i) {
            IParamValueQueue* q = data.inputParameterChanges->getParameterData(i);
            if (!q || q->getParameterId() >= kNumParams || q->getPointCount() < 1) continue;
            int32 off; ParamValue v;
            if (q->getPoint(q->getPointCount() - 1, off, v) == kResultTrue) value_[q->getParameterId()] = v;
        }
    }
    if (data.numSamples <= 0 || data.numOutputs < 1 || !data.outputs || engines_.empty()) return kResultOk;

    const Settings s = settings();
    AudioBusBuffers& out = data.outputs[0];
    const bool hasIn = data.numInputs > 0 && data.inputs && data.inputs[0].numChannels > 0;
    const int nCh = std::min<int>(out.numChannels, int(engines_.size()) * 2);
    const bool dbl = data.symbolicSampleSize == kSample64;
    const int cap = int(scratch_[0].size());
    float in[2] = {}, ou[2] = {};

    for (int p = 0; p * 2 < nCh; ++p) {
        Engine& e = *engines_[p];
        for (int pos = 0; pos < data.numSamples; pos += cap) {
            const int n = std::min(cap, int(data.numSamples) - pos);
            for (int k = 0; k < 2; ++k) {
                const int ch = std::min(p * 2 + k, nCh - 1);        // an odd last channel feeds both sides
                double* d = scratch_[k].data();
                const bool ok = hasIn && ch < data.inputs[0].numChannels;
                const double* i64 = ok && dbl ? data.inputs[0].channelBuffers64[ch] : nullptr;
                const float* i32 = ok && !dbl ? data.inputs[0].channelBuffers32[ch] : nullptr;
                for (int i = 0; i < n; ++i) d[i] = i64 ? i64[pos + i] : i32 ? double(i32[pos + i]) : 0.0;
            }
            e.process(scratch_[0].data(), scratch_[1].data(), n, s);
            for (int k = 0; k < 2 && p * 2 + k < nCh; ++k) {
                const double* d = scratch_[k].data();
                if (dbl) { if (double* o = out.channelBuffers64[p * 2 + k]) std::copy(d, d + n, o + pos); }
                else if (float* o = out.channelBuffers32[p * 2 + k]) for (int i = 0; i < n; ++i) o[pos + i] = float(d[i]);
            }
        }
        for (int k = 0; k < 2; ++k) {
            in[k] = std::max(in[k], e.meters.in[k].load());
            ou[k] = std::max(ou[k], e.meters.out[k].load());
        }
    }
    out.silenceFlags = 0;                                           // the chip is never perfectly silent
    for (int k = 0; k < 2; ++k) {
        shared.in[k] = in[k];
        shared.out[k] = ou[k];
        uint32_t o = 0;
        for (auto& e : engines_) o += e->meters.overflow[k].load(std::memory_order_relaxed);
        shared.ovf[k] = o;
    }
    shared.tap = engines_[0]->meters.effectiveTap.load();
    shared.filter = engines_[0]->meters.effectiveFilter.load();
    return kResultOk;
}

tresult PLUGIN_API Plugin::setState(IBStream* stream) {
    if (!stream) return kInvalidArgument;
    IBStreamer s(stream, kLittleEndian);
    int32 magic = 0, count = 0;
    if (!s.readInt32(magic) || magic != 0x34323232 || !s.readInt32(count) || count < 0 || count > 1024) return kResultFalse;
    for (int32 i = 0; i < count; ++i) {
        double v;
        if (!s.readDouble(v)) return kResultFalse;
        if (i >= kNumParams || !(v >= 0 && v <= 1)) continue;
        value_[i] = v;
        setParamNormalized(ParamID(i), v);
    }
    for (int32 i = count; i < kNumParams; ++i) {             // sessions saved before a control existed
        value_[i] = toNorm(i, kParams[i].def);
        setParamNormalized(ParamID(i), value_[i]);
    }
    return kResultOk;
}

tresult PLUGIN_API Plugin::getState(IBStream* stream) {
    if (!stream) return kInvalidArgument;
    IBStreamer s(stream, kLittleEndian);
    s.writeInt32(0x34323232);
    s.writeInt32(kNumParams);
    for (auto& v : value_) s.writeDouble(v.load());
    return kResultOk;
}

IPlugView* PLUGIN_API Plugin::createView(FIDString name) {
    return name && FIDStringsEqual(name, ViewType::kEditor) ? createEditor(this) : nullptr;
}

} // namespace t4222

static const Steinberg::FUID kUid(0x4222C0DE, 0x7A1E4B0C, 0x9D5F3E21, 0x00004222);

BEGIN_FACTORY_DEF("wavRely", "", "")
    DEF_CLASS2(INLINE_UID_FROM_FUID(kUid), PClassInfo::kManyInstances, kVstAudioEffectClass, "The 4222", 0,
               "Fx|Mastering", THE4222_VERSION, kVstVersionString, t4222::Plugin::create)
END_FACTORY
