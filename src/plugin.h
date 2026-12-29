// The 4222 - VST3 component (processor and controller in one object).
#pragma once
#include "params.h"
#include "public.sdk/source/vst/vstsinglecomponenteffect.h"
#include <array>
#include <atomic>
#include <memory>
#include <vector>

#define THE4222_VERSION "1.2.1"

namespace t4222 {

struct Shared {                                  // audio thread -> panel
    std::atomic<float> in[2]{}, out[2]{};
    std::atomic<uint32_t> ovf[2]{};
    std::atomic<double> fs{0};
    std::atomic<int> tap{0}, filter{0};
};

class Plugin : public Steinberg::Vst::SingleComponentEffect {
public:
    static Steinberg::FUnknown* create(void*) { return static_cast<Steinberg::Vst::IAudioProcessor*>(new Plugin); }

    Steinberg::tresult PLUGIN_API initialize(Steinberg::FUnknown* context) SMTG_OVERRIDE;
    Steinberg::tresult PLUGIN_API setBusArrangements(Steinberg::Vst::SpeakerArrangement* in, Steinberg::int32 nIn,
                                                     Steinberg::Vst::SpeakerArrangement* out, Steinberg::int32 nOut) SMTG_OVERRIDE;
    Steinberg::tresult PLUGIN_API canProcessSampleSize(Steinberg::int32 size) SMTG_OVERRIDE;
    Steinberg::tresult PLUGIN_API setActive(Steinberg::TBool state) SMTG_OVERRIDE;
    Steinberg::tresult PLUGIN_API setProcessing(Steinberg::TBool state) SMTG_OVERRIDE;
    Steinberg::tresult PLUGIN_API process(Steinberg::Vst::ProcessData& data) SMTG_OVERRIDE;
    Steinberg::uint32 PLUGIN_API getLatencySamples() SMTG_OVERRIDE;
    Steinberg::uint32 PLUGIN_API getTailSamples() SMTG_OVERRIDE;
    Steinberg::tresult PLUGIN_API setState(Steinberg::IBStream* s) SMTG_OVERRIDE;
    Steinberg::tresult PLUGIN_API getState(Steinberg::IBStream* s) SMTG_OVERRIDE;
    Steinberg::IPlugView* PLUGIN_API createView(Steinberg::FIDString name) SMTG_OVERRIDE;

    Shared shared;

private:
    void build();
    Settings settings() const;

    std::array<std::atomic<double>, kNumParams> value_;
    std::vector<std::unique_ptr<Engine>> engines_;      // one per channel pair
    std::vector<double> scratch_[2];
    double builtFs_ = 0;
    int channels_ = 2;
};

Steinberg::IPlugView* createEditor(Plugin* p);          // view_win32.cpp

} // namespace t4222
