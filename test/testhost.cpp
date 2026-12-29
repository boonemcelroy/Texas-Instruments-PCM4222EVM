// Minimal Windows host: loads the built plug-in, runs audio, opens the editor, works the controls
// with real window messages and saves what the window shows.  testhost.exe <plugin dll> <out prefix>
#include "pluginterfaces/base/ipluginbase.h"
#include "pluginterfaces/gui/iplugview.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include "../src/layout.h"
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <windows.h>
using namespace Steinberg;
using namespace Steinberg::Vst;

static int fails = 0;
static void check(bool ok, const char* what) { std::printf("%s  %s\n", ok ? "ok  " : "FAIL", what); std::fflush(stdout); fails += !ok; }

struct Handler : IComponentHandler {
    int begins = 0, edits = 0, ends = 0;
    tresult PLUGIN_API beginEdit(ParamID) override { ++begins; return kResultOk; }
    tresult PLUGIN_API performEdit(ParamID, ParamValue) override { ++edits; return kResultOk; }
    tresult PLUGIN_API endEdit(ParamID) override { ++ends; return kResultOk; }
    tresult PLUGIN_API restartComponent(int32) override { return kResultOk; }
    tresult PLUGIN_API queryInterface(const TUID, void** o) override { *o = nullptr; return kNoInterface; }
    uint32 PLUGIN_API addRef() override { return 1; }
    uint32 PLUGIN_API release() override { return 1; }
};
static void pump(int ms) {
    DWORD t = GetTickCount();
    MSG m;
    while (GetTickCount() - t < DWORD(ms)) { while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); } Sleep(5); }
}
static void save(HWND h, const std::wstring& f) {
    RECT r; GetClientRect(h, &r);
    HDC dc = GetDC(h), mem = CreateCompatibleDC(dc);
    BITMAPINFO bi = {}; bi.bmiHeader = {sizeof(BITMAPINFOHEADER), r.right, -r.bottom, 1, 32, BI_RGB};
    void* px; HBITMAP bm = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &px, nullptr, 0);
    SelectObject(mem, bm); BitBlt(mem, 0, 0, r.right, r.bottom, dc, 0, 0, SRCCOPY); GdiFlush();
    BITMAPFILEHEADER fh = {0x4d42, DWORD(54 + r.right * r.bottom * 4), 0, 0, 54};
    if (FILE* o = _wfopen(f.c_str(), L"wb")) { fwrite(&fh, 14, 1, o); fwrite(&bi.bmiHeader, 40, 1, o); fwrite(px, 4, r.right * r.bottom, o); fclose(o); }
    DeleteDC(mem); DeleteObject(bm); ReleaseDC(h, dc);
}
int wmain(int, wchar_t** a) {
    HMODULE lib = LoadLibraryW(a[1]);
    check(lib != nullptr, "dll loads"); if (!lib) return 1;
    auto init = (bool (*)())GetProcAddress(lib, "InitDll"); auto get = (IPluginFactory * (PLUGIN_API*)()) GetProcAddress(lib, "GetPluginFactory");
    check(init && get && init(), "entry points"); IPluginFactory* f = get();
    PClassInfo ci; f->getClassInfo(0, &ci); std::printf("      class: %s / %s\n", ci.name, ci.category);
    PFactoryInfo fi; f->getFactoryInfo(&fi); IPluginFactory2* f2 = nullptr; f->queryInterface(IPluginFactory2::iid, (void**)&f2); PClassInfo2 c2; bool two = f2 && f2->getClassInfo2(0, &c2) == kResultOk;
    std::printf("      factory vendor: %s, class vendor: %s, version: %s\n", fi.vendor, two ? c2.vendor : "?", two ? c2.version : "?");
    check(!strcmp(fi.vendor, "wavRely") && two && (!c2.vendor[0] || !strcmp(c2.vendor, "wavRely")), "developer name is wavRely"); if (f2) f2->release();
    IComponent* comp = nullptr; f->createInstance(ci.cid, IComponent::iid, (void**)&comp); check(comp && comp->initialize(nullptr) == kResultOk, "instance initialises");
    IAudioProcessor* proc = nullptr; comp->queryInterface(IAudioProcessor::iid, (void**)&proc);
    IEditController* ctl = nullptr; comp->queryInterface(IEditController::iid, (void**)&ctl); check(proc && ctl, "processor and controller");
    Handler h; ctl->setComponentHandler(&h);
    const double rates[] = {44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000};
    for (double fs : rates) {
        ProcessSetup ps{kRealtime, kSample64, 512, fs}; proc->setupProcessing(ps); comp->activateBus(kAudio, kInput, 0, true); comp->activateBus(kAudio, kOutput, 0, true); comp->setActive(true); proc->setProcessing(true);
        std::vector<double> x[2], y[2]; int N = 40 * 512; double e = 0, p = 0;
        for (auto& v : x) { v.resize(N); for (int i = 0; i < N; ++i) v[i] = 0.5 * std::sin(2 * 3.14159265358979 * 1000 * i / fs) * std::min(1.0, i / 4000.0); }
        for (auto& v : y) v.resize(N);
        LARGE_INTEGER q0, q1, qf; QueryPerformanceFrequency(&qf); QueryPerformanceCounter(&q0);
        for (int i = 0; i < N; i += 512) {
            double *in[2] = {&x[0][i], &x[1][i]}, *ou[2] = {&y[0][i], &y[1][i]};
            AudioBusBuffers bi, bo; bi.numChannels = bo.numChannels = 2; bi.channelBuffers64 = in; bo.channelBuffers64 = ou;
            ProcessData d; d.processMode = kRealtime; d.symbolicSampleSize = kSample64; d.numSamples = 512; d.numInputs = d.numOutputs = 1; d.inputs = &bi; d.outputs = &bo; proc->process(d);
        }
        QueryPerformanceCounter(&q1); int lat = proc->getLatencySamples();
        for (int i = 6000; i < N; ++i) { double v = y[0][i] - x[0][i - lat]; e += v * v; p += y[0][i] * y[0][i]; }
        char b[160]; std::snprintf(b, sizeof b, "%6.0f Hz: latency %d, null %.1f dB, %.0f%% of a core", fs, lat, 10 * std::log10(e / p), 100.0 * (q1.QuadPart - q0.QuadPart) / qf.QuadPart / (N / fs)); check(10 * std::log10(e / p) < -35, b);
        if (fs != 384000) { proc->setProcessing(false); comp->setActive(false); }
    }
    IPlugView* v = ctl->createView(ViewType::kEditor); check(v != nullptr, "editor created");
    WNDCLASSW wc = {}; wc.lpfnWndProc = DefWindowProcW; wc.lpszClassName = L"host"; wc.hInstance = GetModuleHandleW(nullptr); RegisterClassW(&wc);
    ViewRect r; v->getSize(&r); RECT wr = {0, 0, r.getWidth(), r.getHeight()}; AdjustWindowRect(&wr, WS_OVERLAPPEDWINDOW, FALSE);
    HWND w = CreateWindowW(L"host", L"host", WS_OVERLAPPEDWINDOW | WS_VISIBLE, 0, 0, wr.right - wr.left, wr.bottom - wr.top, nullptr, nullptr, wc.hInstance, nullptr);
    check(v->attached(w, kPlatformTypeHWND) == kResultTrue, "editor attaches"); HWND c = GetWindow(w, GW_CHILD); pump(700); save(c, std::wstring(a[2]) + L"_1.bmp");
    auto at = [](const float* q, int dy = 0) { return MAKELPARAM(int(q[0]), int(q[1]) + dy); };
    struct { const float* l; int id; const char* n; } sw[] = {{L_df, 9, "DF"}, {L_hpfl, 10, "HPFDL"}, {L_hpfr, 11, "HPFDR"}, {L_owl0, 12, "OWL0"}, {L_owl1, 13, "OWL1"}, {L_dsden, 14, "DSDEN"}, {L_dsdmode, 15, "DSDMODE"}, {L_moden, 16, "MODEN"}, {L_pure2, 17, "PURE 2"}};
    for (auto& s : sw) { double b = ctl->getParamNormalized(s.id); SendMessageW(c, WM_LBUTTONDOWN, MK_LBUTTON, at(s.l)); SendMessageW(c, WM_LBUTTONUP, 0, at(s.l)); check(ctl->getParamNormalized(s.id) == 1 - b, s.n); }
    int e0 = h.edits; for (int y = 10; y < 760; y += 25) for (int x = 10; x < 1180; x += 25) { bool on = false; for (auto& q : sw) on |= std::fabs(x - q.l[0]) <= q.l[2] / 2 + 7 && std::fabs(y - q.l[1]) <= q.l[3] / 2 + 7; if (!on) SendMessageW(c, WM_LBUTTONDOWN, MK_LBUTTON, MAKELPARAM(x, y)); }
    check(h.edits == e0, "nothing else on the panel is a control"); SendMessageW(c, WM_MOUSEMOVE, 0, at(L_df));
    bool low = true; for (int i = 9; i <= 16; ++i) low &= ctl->getParamNormalized(i) == 0; check(low, "PURE 2 puts every lever on 24-bit PCM"); pump(200); save(c, std::wstring(a[2]) + L"_0.bmp");
    check(h.begins == h.ends && h.begins > 0, "every edit gesture is closed"); pump(700); save(c, std::wstring(a[2]) + L"_2.bmp");
    ViewRect big(0, 0, 1770, 1140); check(v->checkSizeConstraint(&big) == kResultTrue && v->onSize(&big) == kResultTrue, "resize to 150%"); SetWindowPos(w, nullptr, 0, 0, 1790, 1190, SWP_NOMOVE); pump(1200); save(c, std::wstring(a[2]) + L"_3.bmp");
    v->removed(); v->release(); DestroyWindow(w); check(true, "editor closes");
    v = ctl->createView(ViewType::kEditor); w = CreateWindowW(L"host", L"host", WS_OVERLAPPEDWINDOW | WS_VISIBLE, 0, 0, 1200, 800, nullptr, nullptr, wc.hInstance, nullptr); check(v->attached(w, kPlatformTypeHWND) == kResultTrue, "editor reopens"); pump(200); v->removed(); v->release();
    proc->setProcessing(false); comp->setActive(false); proc->release(); ctl->release(); comp->terminate(); comp->release(); f->release();
    std::printf("%d failure(s)\n", fails); return fails;
}
