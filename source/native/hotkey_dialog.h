#pragma once
#include "hotkey_config.h"
#include <array>
#include <atomic>
#include <memory>
#include <new>
#include <process.h>
#include <commctrl.h>
#include <uxtheme.h>
#pragma comment(lib, "comctl32.lib")
#pragma comment(lib, "uxtheme.lib")

namespace tdch {
// Only accessed by its dedicated UI thread, outside the host's message hook.
class HotkeyDialog {
public:
    enum : int { captureId = 101, resetId = 102, closeId = 103, instructionId = 104, hintId = 105, errorId = 106 };
    static constexpr UINT focusMessage = WM_APP + 73;
    using Save = bool (*)(UINT, std::wstring&);
    ~HotkeyDialog() {
        if (window_) DestroyWindow(window_);
        if (font_) DeleteObject(font_);
        if (background_) DeleteObject(background_);
    }
    HWND window() const { return window_; }
    bool open(HMODULE module, HWND owner, UINT key, Save save, bool show = true) {
        if (window_) { if (show) { ShowWindow(window_, SW_SHOW); SetForegroundWindow(window_); } return true; }
        owner_ = owner; pending_ = key; save_ = save;
        dpi_ = owner ? GetDpiForWindow(owner) : 96;
        if (!dpi_) dpi_ = 96;
        constexpr wchar_t className[] = L"TouchDesignerChinese.HotkeySettings";
        if (!registered_) {
            WNDCLASSW definition{};
            definition.lpfnWndProc = procedure;
            definition.hInstance = module;
            definition.hCursor = LoadCursorW(nullptr, MAKEINTRESOURCEW(32512));
            definition.lpszClassName = className;
            if (!RegisterClassW(&definition)) {
                WNDCLASSW existing{};
                if (GetLastError() != ERROR_CLASS_ALREADY_EXISTS || !GetClassInfoW(module, className, &existing) ||
                    existing.lpfnWndProc != procedure || existing.hInstance != module) return false;
            }
            registered_ = true;
        }
        HWND created = CreateWindowExW(WS_EX_CONTROLPARENT, className,
            L"中英切换快捷键", WS_POPUP | WS_SYSMENU | WS_CLIPCHILDREN, 0, 0, px(width), px(height),
            owner, nullptr, module, this);
        if (!created) return false;
        if (show) { ShowWindow(created, SW_SHOW); SetForegroundWindow(created); SetFocus(GetDlgItem(created, IDOK)); }
        return true;
    }
    bool filter(MSG& message, bool modified) {
        const bool down = message.message == WM_KEYDOWN || message.message == WM_SYSKEYDOWN;
        const bool up = message.message == WM_KEYUP || message.message == WM_SYSKEYUP;
        const UINT key = static_cast<UINT>(message.wParam);
        if (key < held_.size()) {
            if (up && held_[key]) { held_[key] = false; return true; }
            if (down && held_[key] && (message.lParam & (1LL << 30))) return true;
        }
        if (!window_ || (message.hwnd != window_ && !IsChild(window_, message.hwnd))) return false;
        if (listening_ && (down || up) && key < held_.size()) {
            if (up) return true;
            held_[key] = true;
            if (message.lParam & (1LL << 30)) return true;
            if (key == VK_ESCAPE) { stopListening(); return true; }
            if (modified || !hotkey::valid(key)) {
                SetWindowTextW(GetDlgItem(window_, errorId), L"请按单个字母、数字、功能键或导航键，不使用组合键。");
                return true;
            }
            pending_ = key;
            SetWindowTextW(GetDlgItem(window_, errorId), L"");
            stopListening();
            return true;
        }
        // IsDialogMessage provides native Tab, Return and Escape navigation.
        // Captured key releases above never leak into the host or click OK.
        // Called only after GetMessage returns on the popup's own UI thread.
        // Never dispatch a popup message from inside the host's message hook.
        if (!IsDialogMessageW(window_, &message)) {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
        return true;
    }
private:
    HWND window_{}, owner_{}, hovered_{};
    HFONT font_{};
    HBRUSH background_{};
    UINT fontDpi_{}, dpi_ = 96, pending_ = hotkey::defaultKey;
    Save save_{};
    bool listening_{}, registered_{};
    std::array<bool, 256> held_{};
    static constexpr int width = 360, height = 202, titleHeight = 27;
    int px(int value) const { return MulDiv(value, static_cast<int>(dpi_), 96); }
    void hover(HWND button) {
        if (hovered_ == button) return;
        HWND previous = hovered_;
        hovered_ = button;
        if (previous) InvalidateRect(previous, nullptr, FALSE);
        if (button) InvalidateRect(button, nullptr, FALSE);
    }
    static LRESULT CALLBACK buttonProcedure(HWND button, UINT message, WPARAM wparam, LPARAM lparam,
                                            UINT_PTR id, DWORD_PTR context) {
        auto* self = reinterpret_cast<HotkeyDialog*>(context);
        if (message == WM_MOUSEMOVE && IsWindowEnabled(button)) {
            RECT bounds{}; GetClientRect(button, &bounds);
            POINT point{static_cast<short>(LOWORD(lparam)), static_cast<short>(HIWORD(lparam))};
            if (PtInRect(&bounds, point)) {
                TRACKMOUSEEVENT tracking{sizeof(tracking), TME_LEAVE, button, 0};
                if (TrackMouseEvent(&tracking)) self->hover(button);
            } else if (self->hovered_ == button) self->hover(nullptr);
        } else if (message == WM_MOUSELEAVE || message == WM_CANCELMODE ||
                   (message == WM_CAPTURECHANGED && lparam) || (message == WM_ENABLE && !wparam) ||
                   (message == WM_SHOWWINDOW && !wparam) || message == WM_NCDESTROY) {
            if (self->hovered_ == button) self->hover(nullptr);
        }
        if (message == WM_NCDESTROY) RemoveWindowSubclass(button, buttonProcedure, id);
        return DefSubclassProc(button, message, wparam, lparam);
    }
    void stopListening() {
        listening_ = false;
        EnableWindow(GetDlgItem(window_, IDOK), TRUE);
        const auto text = L"快捷键：" + hotkey::name(pending_);
        SetWindowTextW(GetDlgItem(window_, captureId), text.c_str());
    }
    void layout() {
        struct Placement { int id, x, y, w, h; };
        for (const auto& p : {Placement{instructionId, 14, 42, 332, 20}, {captureId, 14, 68, 332, 30},
            {hintId, 14, 107, 332, 20}, {errorId, 14, 130, 332, 28}, {resetId, 14, 166, 76, 24},
            {IDCANCEL, 202, 166, 68, 24}, {IDOK, 278, 166, 68, 24}, {closeId, 333, 1, 26, 25}}) {
            HWND child = GetDlgItem(window_, p.id);
            MoveWindow(child, px(p.x), px(p.y), px(p.w), px(p.h), TRUE);
            SendMessageW(child, WM_SETFONT, reinterpret_cast<WPARAM>(font_), TRUE);
        }
        InvalidateRect(window_, nullptr, TRUE);
    }
    void makeFont() {
        if (font_ && fontDpi_ == dpi_) { layout(); return; }
        HFONT previous = font_;
        font_ = CreateFontW(-MulDiv(9, static_cast<int>(dpi_), 72), 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Microsoft YaHei UI");
        fontDpi_ = dpi_;
        layout();
        if (previous) DeleteObject(previous);
    }
    bool createControls() {
        if (!background_) background_ = CreateSolidBrush(RGB(48, 48, 48));
        if (!background_) return false;
        const auto instance = reinterpret_cast<HINSTANCE>(GetWindowLongPtrW(window_, GWLP_HINSTANCE));
        auto child = [&](const wchar_t* cls, const wchar_t* text, int id, DWORD style) {
            HWND created = CreateWindowW(cls, text, WS_CHILD | WS_VISIBLE | style, 0, 0, 0, 0, window_,
                reinterpret_cast<HMENU>(static_cast<INT_PTR>(id)), instance, nullptr);
            // Owner-drawn buttons supply their complete appearance. Disable
            // system theme animations/borders and their temporary GDI buffers.
            if (created && (style & BS_OWNERDRAW) == BS_OWNERDRAW) {
                SetWindowTheme(created, L"", L"");
                if (!SetWindowSubclass(created, buttonProcedure, 1, reinterpret_cast<DWORD_PTR>(this))) return false;
            }
            return created != nullptr;
        };
        if (!child(L"STATIC", L"单击下方按钮，再按下一个快捷键。", instructionId, SS_LEFT) ||
            !child(L"BUTTON", L"", captureId, BS_OWNERDRAW | WS_TABSTOP) ||
            !child(L"STATIC", L"Esc 取消录入；确定后保存并立即生效。", hintId, SS_LEFT) ||
            !child(L"STATIC", L"", errorId, SS_LEFT) ||
            !child(L"BUTTON", L"恢复默认", resetId, BS_OWNERDRAW | WS_TABSTOP) ||
            !child(L"BUTTON", L"取消", IDCANCEL, BS_OWNERDRAW | WS_TABSTOP) ||
            !child(L"BUTTON", L"确定", IDOK, BS_OWNERDRAW | WS_TABSTOP) ||
            !child(L"BUTTON", L"×", closeId, BS_OWNERDRAW)) return false;
        makeFont();
        if (!font_) return false;
        stopListening();
        RECT bounds{};
        if (!owner_ || !GetWindowRect(owner_, &bounds)) SystemParametersInfoW(SPI_GETWORKAREA, 0, &bounds, 0);
        MONITORINFO monitor{sizeof(monitor)};
        GetMonitorInfoW(MonitorFromRect(&bounds, MONITOR_DEFAULTTONEAREST), &monitor);
        const int windowWidth = px(width), windowHeight = px(height);
        const auto clamp = [](int value, int low, int high) { return value < low ? low : value > high ? high : value; };
        const int x = clamp(bounds.left + (bounds.right - bounds.left - windowWidth) / 2, monitor.rcWork.left, monitor.rcWork.right - windowWidth);
        const int y = clamp(bounds.top + (bounds.bottom - bounds.top - windowHeight) / 2, monitor.rcWork.top, monitor.rcWork.bottom - windowHeight);
        SetWindowPos(window_, nullptr, x, y, windowWidth, windowHeight, SWP_NOACTIVATE | SWP_NOZORDER);
        return true;
    }
    void command(int id) {
        if (id == captureId) {
            listening_ = true;
            SetWindowTextW(GetDlgItem(window_, errorId), L"");
            EnableWindow(GetDlgItem(window_, IDOK), FALSE);
            SetWindowTextW(GetDlgItem(window_, captureId), L"等待按键…");
            SetFocus(GetDlgItem(window_, captureId));
        } else if (id == resetId) {
            pending_ = hotkey::defaultKey;
            SetWindowTextW(GetDlgItem(window_, errorId), L"");
            stopListening();
        } else if (id == IDOK) {
            if (listening_) return;
            std::wstring error;
            if (!save_ || !save_(pending_, error)) {
                const auto text = L"保存失败：" + error;
                SetWindowTextW(GetDlgItem(window_, errorId), text.c_str());
                return;
            }
            DestroyWindow(window_);
        } else if (id == IDCANCEL || id == closeId) DestroyWindow(window_);
    }
    void drawButton(const DRAWITEMSTRUCT& item) {
        const bool close = item.CtlID == closeId;
        const bool capture = item.CtlID == captureId;
        const bool pressed = (item.itemState & ODS_SELECTED) != 0;
        const bool disabled = (item.itemState & ODS_DISABLED) != 0;
        const bool hot = !disabled && hovered_ == item.hwndItem;
        HBRUSH fill = CreateSolidBrush(!disabled && pressed ? RGB(37, 37, 37) : hot ? RGB(76, 88, 106) : close ? RGB(49, 62, 83) :
            capture ? RGB(32, 32, 32) : RGB(60, 60, 60));
        FillRect(item.hDC, &item.rcItem, fill);
        DeleteObject(fill);
        if (!close) {
            HBRUSH border = CreateSolidBrush(!disabled && ((item.itemState & ODS_FOCUS) || hot || (capture && listening_)) ? RGB(142, 157, 181) : RGB(85, 85, 85));
            FrameRect(item.hDC, &item.rcItem, border);
            DeleteObject(border);
        }
        SetBkMode(item.hDC, TRANSPARENT);
        SetTextColor(item.hDC, disabled ? RGB(136, 136, 136) : RGB(211, 211, 211));
        HGDIOBJ previous = SelectObject(item.hDC, font_);
        wchar_t text[128]{};
        GetWindowTextW(item.hwndItem, text, 128);
        RECT rect = item.rcItem;
        DrawTextW(item.hDC, text, -1, &rect, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        if (previous) SelectObject(item.hDC, previous);
        // The focus border above is also the keyboard focus indicator; avoid
        // adding a second Windows dotted frame over the host-style button.
    }
    LRESULT message(UINT message, WPARAM wparam, LPARAM lparam) {
        switch (message) {
        case focusMessage: ShowWindow(window_, SW_SHOW); SetForegroundWindow(window_); return 0;
        case WM_CREATE: return createControls() ? 0 : -1;
        case WM_COMMAND: if (HIWORD(wparam) == BN_CLICKED) { command(LOWORD(wparam)); return 0; } break;
        case WM_CLOSE: command(IDCANCEL); return 0;
        case WM_DESTROY: PostQuitMessage(0); return 0;
        case DM_GETDEFID: return MAKELRESULT(IDOK, DC_HASDEFID);
        case WM_ACTIVATE:
            if (LOWORD(wparam) == WA_INACTIVE) { hover(nullptr); held_.fill(false); if (listening_) stopListening(); }
            break;
        case WM_NCHITTEST: {
            const LRESULT hit = DefWindowProcW(window_, message, wparam, lparam);
            POINT point{static_cast<short>(LOWORD(lparam)), static_cast<short>(HIWORD(lparam))};
            ScreenToClient(window_, &point);
            return hit == HTCLIENT && point.y < px(titleHeight) ? HTCAPTION : hit;
        }
        case WM_DPICHANGED: {
            dpi_ = HIWORD(wparam);
            const RECT& rect = *reinterpret_cast<RECT*>(lparam);
            SetWindowPos(window_, nullptr, rect.left, rect.top, px(width), px(height), SWP_NOACTIVATE | SWP_NOZORDER);
            makeFont(); return 0;
        }
        case WM_CTLCOLORSTATIC: {
            HDC dc = reinterpret_cast<HDC>(wparam);
            SetTextColor(dc, GetDlgCtrlID(reinterpret_cast<HWND>(lparam)) == errorId ? RGB(255, 180, 168) : RGB(203, 208, 212));
            SetBkColor(dc, RGB(48, 48, 48)); return reinterpret_cast<LRESULT>(background_);
        }
        case WM_DRAWITEM: drawButton(*reinterpret_cast<DRAWITEMSTRUCT*>(lparam)); return TRUE;
        case WM_ERASEBKGND: return 1;
        case WM_PAINT: {
            PAINTSTRUCT paint{}; HDC dc = BeginPaint(window_, &paint);
            RECT client{}; GetClientRect(window_, &client); FillRect(dc, &client, background_);
            RECT title{0, 0, client.right, px(titleHeight)};
            HBRUSH light = CreateSolidBrush(RGB(49, 62, 83)); FillRect(dc, &title, light); DeleteObject(light);
            HBRUSH border = CreateSolidBrush(RGB(85, 85, 85)); FrameRect(dc, &client, border); DeleteObject(border);
            SetTextColor(dc, RGB(211, 211, 211)); SetBkMode(dc, TRANSPARENT);
            HGDIOBJ previous = SelectObject(dc, font_); title.left = px(10); title.right -= px(titleHeight);
            DrawTextW(dc, L"中英切换快捷键", -1, &title, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            if (previous) SelectObject(dc, previous);
            EndPaint(window_, &paint); return 0;
        }
        case WM_NCDESTROY: {
            HWND destroyed = window_; window_ = nullptr; listening_ = false;
            SetWindowLongPtrW(destroyed, GWLP_USERDATA, 0);
            return DefWindowProcW(destroyed, message, wparam, lparam);
        }
        }
        return DefWindowProcW(window_, message, wparam, lparam);
    }
    static LRESULT CALLBACK procedure(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
        auto* self = reinterpret_cast<HotkeyDialog*>(GetWindowLongPtrW(window, GWLP_USERDATA));
        if (message == WM_NCCREATE) {
            self = static_cast<HotkeyDialog*>(reinterpret_cast<CREATESTRUCTW*>(lparam)->lpCreateParams);
            self->window_ = window;
            SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(self));
        }
        return self ? self->message(message, wparam, lparam) : DefWindowProcW(window, message, wparam, lparam);
    }
};

// Opening from WH_GETMESSAGE must return immediately: creating or dispatching
// a popup there reenters TouchDesigner's pump. All window work stays on this
// independent thread; the host remains enabled and never waits for it.
class HotkeyDialogThread {
public:
    HWND window() const { return window_.load(); }
    bool active() const { return running_.load(); }
    bool open(HMODULE module, HWND owner, UINT key, HotkeyDialog::Save save, bool show = true) {
        bool idle = false;
        if (!running_.compare_exchange_strong(idle, true)) {
            if (show) if (HWND existing = window()) PostMessageW(existing, HotkeyDialog::focusMessage, 0, 0);
            return true;
        }
        auto* request = new (std::nothrow) Request;
        if (!request) { running_ = false; return false; }
        *request = {this, module, owner, key, save, show};
        const uintptr_t thread = _beginthreadex(nullptr, 0, run, request, 0, nullptr);
        if (!thread) { delete request; running_ = false; return false; }
        CloseHandle(reinterpret_cast<HANDLE>(thread));
        return true;
    }
private:
    struct Request {
        HotkeyDialogThread* self;
        HMODULE module;
        HWND owner;
        UINT key;
        HotkeyDialog::Save save;
        bool show;
    };
    std::atomic<HWND> window_{};
    std::atomic<bool> running_{};
    static unsigned __stdcall run(void* argument) {
        std::unique_ptr<Request> request(static_cast<Request*>(argument));
        auto& self = *request->self;
        {
            HotkeyDialog dialog;
            if (dialog.open(request->module, request->owner, request->key, request->save, false)) {
                self.window_ = dialog.window();
                if (request->show) dialog.open(request->module, request->owner, request->key, request->save);
                MSG message{};
                while (dialog.window() && GetMessageW(&message, nullptr, 0, 0) > 0) {
                    const bool modified = (GetKeyState(VK_SHIFT) & 0x8000) || (GetKeyState(VK_CONTROL) & 0x8000) ||
                        (GetKeyState(VK_MENU) & 0x8000) || (GetKeyState(VK_LWIN) & 0x8000) || (GetKeyState(VK_RWIN) & 0x8000);
                    if (!dialog.filter(message, modified)) {
                        TranslateMessage(&message);
                        DispatchMessageW(&message);
                    }
                }
            }
        }
        self.window_ = nullptr;
        self.running_ = false;
        return 0;
    }
};
}
