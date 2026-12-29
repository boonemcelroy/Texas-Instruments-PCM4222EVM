// The 4222 - editor window for Windows hosts.
#include "panel.h"
#include "plugin.h"
#include "pluginterfaces/gui/iplugviewcontentscalesupport.h"
#include "public.sdk/source/common/pluginview.h"
#include <algorithm>
#include <memory>
#include <windows.h>
#include <windowsx.h>

using namespace Steinberg;
extern void* moduleHandle;

namespace t4222 {

class Editor : public CPluginView, public IPlugViewContentScaleSupport {
public:
    explicit Editor(Plugin* p) : plug_(p) {
        plug_->addRef();
        rect = ViewRect(0, 0, Panel::kW, Panel::kH);
        for (int i = 0; i < 2; ++i) seen_[i] = plug_->shared.ovf[i];
    }
    ~Editor() SMTG_OVERRIDE { plug_->release(); }

    tresult PLUGIN_API isPlatformTypeSupported(FIDString type) SMTG_OVERRIDE {
        return FIDStringsEqual(type, kPlatformTypeHWND) ? kResultTrue : kResultFalse;
    }
    tresult PLUGIN_API attached(void* parent, FIDString type) SMTG_OVERRIDE {
        if (isPlatformTypeSupported(type) != kResultTrue) return kResultFalse;
        HINSTANCE inst = HINSTANCE(moduleHandle);
        WNDCLASSW wc = {};
        wc.style = CS_DBLCLKS;
        wc.lpfnWndProc = proc;
        wc.hInstance = inst;
        wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
        wsprintfW(cls_, L"The4222_%p", static_cast<void*>(this));
        wc.lpszClassName = cls_;
        if (!RegisterClassW(&wc)) return kResultFalse;
        if (!panel_) panel_.reset(new Panel);
        hwnd_ = CreateWindowExW(0, cls_, L"The 4222", WS_CHILD | WS_VISIBLE, 0, 0, rect.getWidth(), rect.getHeight(), HWND(parent), nullptr, inst, this);
        if (!hwnd_) { UnregisterClassW(cls_, inst); return kResultFalse; }
        SetTimer(hwnd_, 1, 33, nullptr);
        return CPluginView::attached(parent, type);
    }
    tresult PLUGIN_API removed() SMTG_OVERRIDE {
        if (hwnd_) {
            KillTimer(hwnd_, 1);
            DestroyWindow(hwnd_);
            UnregisterClassW(cls_, HINSTANCE(moduleHandle));
            hwnd_ = nullptr;
        }
        return CPluginView::removed();
    }
    tresult PLUGIN_API onSize(ViewRect* r) SMTG_OVERRIDE {
        if (!r) return kInvalidArgument;
        rect = *r;
        if (hwnd_) { MoveWindow(hwnd_, 0, 0, r->getWidth(), r->getHeight(), TRUE); InvalidateRect(hwnd_, nullptr, FALSE); }
        return kResultTrue;
    }
    tresult PLUGIN_API canResize() SMTG_OVERRIDE { return kResultTrue; }
    tresult PLUGIN_API checkSizeConstraint(ViewRect* r) SMTG_OVERRIDE {
        double k = std::max(double(r->getWidth()) / Panel::kW, double(r->getHeight()) / Panel::kH);
        k = std::min(2.0, std::max(0.6, k));
        r->right = r->left + int32(Panel::kW * k + 0.5);
        r->bottom = r->top + int32(Panel::kH * k + 0.5);
        return kResultTrue;
    }
    tresult PLUGIN_API setContentScaleFactor(ScaleFactor f) SMTG_OVERRIDE {
        if (f < 0.5f || f > 4.f) return kResultFalse;
        ViewRect r(0, 0, int32(rect.getWidth() * f / scale_ + 0.5f), int32(rect.getHeight() * f / scale_ + 0.5f));
        checkSizeConstraint(&r);
        scale_ = f;
        if (plugFrame) plugFrame->resizeView(this, &r); else rect = r;
        return kResultTrue;
    }

    OBJ_METHODS(Editor, CPluginView)
    DEFINE_INTERFACES
        DEF_INTERFACE(IPlugViewContentScaleSupport)
    END_DEFINE_INTERFACES(CPluginView)
    REFCOUNT_METHODS(CPluginView)

private:
    double norm(int id) { return plug_->getParamNormalized(Vst::ParamID(id)); }
    void edit(int id, double v) {
        v = std::min(1.0, std::max(0.0, v));
        if (v == norm(id)) return;
        plug_->setParamNormalized(Vst::ParamID(id), v);
        plug_->performEdit(Vst::ParamID(id), v);
        InvalidateRect(hwnd_, nullptr, FALSE);
    }
    void editOnce(int id, double v) { plug_->beginEdit(Vst::ParamID(id)); edit(id, v); plug_->endEdit(Vst::ParamID(id)); }
    void paint() {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(hwnd_, &ps);
        RECT c;
        GetClientRect(hwnd_, &c);
        panel_->setSize(c.right, c.bottom);
        PanelState s;
        for (int i = 0; i < kNumParams; ++i) s.norm[i] = norm(i);
        const DWORD now = GetTickCount();
        for (int i = 0; i < 2; ++i) {
            const uint32_t o = plug_->shared.ovf[i];
            if (o != seen_[i]) { seen_[i] = o; lit_[i] = now + 400; on_[i] = true; }
            if (on_[i] && int(now - lit_[i]) > 0) on_[i] = false;
            s.ovf[i] = on_[i];
        }
        s.focus = hover_;
        if (const uint32_t* px = panel_->draw(s)) {
            BITMAPINFO bi = {};
            bi.bmiHeader.biSize = sizeof bi.bmiHeader;
            bi.bmiHeader.biWidth = panel_->width();
            bi.bmiHeader.biHeight = -panel_->height();
            bi.bmiHeader.biPlanes = 1;
            bi.bmiHeader.biBitCount = 32;
            SetDIBitsToDevice(dc, 0, 0, panel_->width(), panel_->height(), 0, 0, 0, panel_->height(), px, &bi, DIB_RGB_COLORS);
        }
        EndPaint(hwnd_, &ps);
    }
    LRESULT handle(UINT m, WPARAM w, LPARAM l) {
        const int x = GET_X_LPARAM(l), y = GET_Y_LPARAM(l);
        switch (m) {
        case WM_PAINT: paint(); return 0;
        case WM_ERASEBKGND: return 1;
        case WM_TIMER: InvalidateRect(hwnd_, nullptr, FALSE); return 0;
        case WM_LBUTTONDOWN:
        case WM_LBUTTONDBLCLK: {
            const int id = panel_->hit(x, y);
            if (id < 0) return 0;
            const bool on = norm(id) < 0.5;
            if (id == pPure2 && on)                          // the Pure2 delivers 24-bit PCM: put every lever there first
                for (int k = pDf; k <= pModEn; ++k) if (norm(k) != 0) editOnce(k, 0);
            editOnce(id, on ? 1 : 0);
            return 0;
        }
                case WM_MOUSEMOVE: {
            hover_ = panel_->hit(x, y);
            SetCursor(LoadCursor(nullptr, hover_ >= 0 ? IDC_HAND : IDC_ARROW));
            TRACKMOUSEEVENT t = {sizeof t, TME_LEAVE, hwnd_, 0};
            TrackMouseEvent(&t);
            return 0;
        }
        case WM_SETCURSOR: return 1;
        case WM_MOUSELEAVE: hover_ = -1; return 0;
        }
        return DefWindowProcW(hwnd_, m, w, l);
    }
    static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
        if (m == WM_NCCREATE) {
            auto* e = static_cast<Editor*>(reinterpret_cast<CREATESTRUCTW*>(l)->lpCreateParams);
            e->hwnd_ = h;
            SetWindowLongPtrW(h, GWLP_USERDATA, LONG_PTR(e));
        }
        auto* e = reinterpret_cast<Editor*>(GetWindowLongPtrW(h, GWLP_USERDATA));
        return e ? e->handle(m, w, l) : DefWindowProcW(h, m, w, l);
    }

    Plugin* plug_;
    std::unique_ptr<Panel> panel_;
    HWND hwnd_ = nullptr;
    wchar_t cls_[48] = {};
    int hover_ = -1;
    float scale_ = 1.f;
    uint32_t seen_[2] = {};
    DWORD lit_[2] = {};
    bool on_[2] = {};
};

IPlugView* createEditor(Plugin* p) { return new Editor(p); }

} // namespace t4222
