#pragma once
#include "hotkey_config.h"
#include <array>

namespace tdch {
// Plugin-owned, modeless message handling with an owned/disabled host window.
// The popup is opened from a posted GUI message, outside the SDK callback.
class HotkeyDialog {
public:
    enum : int { captureId = 101, resetId = 102, closeId = 103, instructionId = 104, hintId = 105, errorId = 106 };
    using Save = bool (*)(UINT, std::wstring&);
    HWND window() const { return window_; }
    UINT pending() const { return pending_; }
    bool listening() const { return listening_; }
    bool open(HMODULE module, HWND owner, UINT key, Save save, bool show = true) {
        if (window_) { if (show) { ShowWindow(window_, SW_SHOW); SetForegroundWindow(window_); } return true; }
        owner_ = owner; pending_ = key; save_ = save;
        ownerWasEnabled_ = owner && IsWindowEnabled(owner);
        dpi_ = owner ? GetDpiForWindow(owner) : 96;
        if (!dpi_) dpi_ = 96;
        constexpr wchar_t className[] = L"TouchDesignerChinese.HotkeySettings";
        if (!registered_) {
            WNDCLASSW definition{};
            definition.lpfnWndProc = procedure;
            definition.hInstance = module;
            definition.hCursor = LoadCursorW(nullptr, MAKEINTRESOURCEW(32512));
            definition.lpszClassName = className;
            if (!RegisterClassW(&definition)) return false;
            registered_ = true;
        }
        HWND created = CreateWindowExW(WS_EX_DLGMODALFRAME | WS_EX_CONTROLPARENT, className,
            L"中英切换快捷键", WS_POPUP | WS_SYSMENU | WS_CLIPCHILDREN, 0, 0, px(420), px(244),
            owner, nullptr, module, this);
        if (!created) return false;
        if (ownerWasEnabled_) EnableWindow(owner, FALSE);
        if (show) { ShowWindow(created, SW_SHOW); SetForegroundWindow(created); SetFocus(GetDlgItem(created, IDOK)); }
        return true;
    }
    bool filter(MSG& message, bool modified) {
        const bool down = message.message == WM_KEYDOWN || message.message == WM_SYSKEYDOWN;
        const bool up = message.message == WM_KEYUP || message.message == WM_SYSKEYUP;
        if (!down && !up) return false;
        const UINT key = static_cast<UINT>(message.wParam);
        if (key >= held_.size()) return false;
        if (up && held_[key]) { held_[key] = false; return true; }
        if (down && held_[key] && (message.lParam & (1LL << 30))) return true;
        if (!window_ || (message.hwnd != window_ && !IsChild(window_, message.hwnd))) return false;
        if (listening_) {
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
        return IsDialogMessageW(window_, &message) != FALSE;
    }
private:
    HWND window_{}, owner_{};
    HFONT font_{};
    HBRUSH background_{};
    // This DLL is pinned for the process lifetime. Reuse one font/background
    // between popup instances instead of repeating identical font setup.
    UINT fontDpi_{}, dpi_ = 96, pending_ = hotkey::defaultKey;
    Save save_{};
    bool listening_{}, ownerWasEnabled_{}, registered_{};
    std::array<bool, 256> held_{};
    int px(int value) const { return MulDiv(value, static_cast<int>(dpi_), 96); }
    void stopListening() {
        listening_ = false;
        EnableWindow(GetDlgItem(window_, IDOK), TRUE);
        const auto text = L"当前：" + hotkey::name(pending_);
        SetWindowTextW(GetDlgItem(window_, captureId), text.c_str());
    }
    void layout() {
        struct Placement { int id, x, y, w, h; };
        for (const auto& p : {Placement{instructionId, 16, 50, 388, 24}, {captureId, 16, 78, 388, 32},
            {hintId, 16, 119, 388, 24}, {errorId, 16, 146, 388, 38}, {resetId, 16, 198, 72, 30},
            {IDCANCEL, 244, 198, 76, 30}, {IDOK, 328, 198, 76, 30}, {closeId, 386, 1, 33, 32}}) {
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
            return CreateWindowW(cls, text, WS_CHILD | WS_VISIBLE | style, 0, 0, 0, 0, window_,
                reinterpret_cast<HMENU>(static_cast<INT_PTR>(id)), instance, nullptr) != nullptr;
        };
        if (!child(L"STATIC", L"点击下方按钮，按下新的快捷键。", instructionId, SS_LEFT) ||
            !child(L"BUTTON", L"", captureId, BS_OWNERDRAW | WS_TABSTOP) ||
            !child(L"STATIC", L"按 Esc 取消录入，点击“确定”保存。", hintId, SS_LEFT) ||
            !child(L"STATIC", L"", errorId, SS_LEFT) ||
            !child(L"BUTTON", L"重置", resetId, BS_OWNERDRAW | WS_TABSTOP) ||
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
        const int width = px(420), height = px(244);
        const auto clamp = [](int value, int low, int high) { return value < low ? low : value > high ? high : value; };
        const int x = clamp(bounds.left + (bounds.right - bounds.left - width) / 2, monitor.rcWork.left, monitor.rcWork.right - width);
        const int y = clamp(bounds.top + (bounds.bottom - bounds.top - height) / 2, monitor.rcWork.top, monitor.rcWork.bottom - height);
        SetWindowPos(window_, nullptr, x, y, width, height, SWP_NOACTIVATE | SWP_NOZORDER);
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
        const bool pressed = (item.itemState & ODS_SELECTED) != 0;
        HBRUSH fill = CreateSolidBrush(close ? RGB(234, 244, 248) : pressed ? RGB(37, 37, 37) : RGB(48, 48, 48));
        FillRect(item.hDC, &item.rcItem, fill);
        DeleteObject(fill);
        if (!close) {
            HBRUSH border = CreateSolidBrush(item.CtlID == IDOK ? RGB(102, 170, 255) : RGB(98, 98, 98));
            FrameRect(item.hDC, &item.rcItem, border);
            DeleteObject(border);
        }
        SetBkMode(item.hDC, TRANSPARENT);
        SetTextColor(item.hDC, close ? RGB(17, 17, 17) : (item.itemState & ODS_DISABLED) ? RGB(136, 136, 136) : RGB(244, 244, 244));
        HGDIOBJ previous = SelectObject(item.hDC, font_);
        wchar_t text[128]{};
        GetWindowTextW(item.hwndItem, text, 128);
        RECT rect = item.rcItem;
        DrawTextW(item.hDC, text, -1, &rect, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        if (previous) SelectObject(item.hDC, previous);
        if (item.itemState & ODS_FOCUS) { InflateRect(&rect, -px(3), -px(3)); DrawFocusRect(item.hDC, &rect); }
    }
    LRESULT message(UINT message, WPARAM wparam, LPARAM lparam) {
        switch (message) {
        case WM_CREATE: return createControls() ? 0 : -1;
        case WM_COMMAND: if (HIWORD(wparam) == BN_CLICKED) { command(LOWORD(wparam)); return 0; } break;
        case WM_CLOSE: command(IDCANCEL); return 0;
        case DM_GETDEFID: return MAKELRESULT(IDOK, DC_HASDEFID);
        case WM_ACTIVATE:
            if (LOWORD(wparam) == WA_INACTIVE) { held_.fill(false); if (listening_) stopListening(); }
            break;
        case WM_NCHITTEST: {
            const LRESULT hit = DefWindowProcW(window_, message, wparam, lparam);
            POINT point{static_cast<short>(LOWORD(lparam)), static_cast<short>(HIWORD(lparam))};
            ScreenToClient(window_, &point);
            return hit == HTCLIENT && point.y < px(34) ? HTCAPTION : hit;
        }
        case WM_DPICHANGED: {
            dpi_ = HIWORD(wparam);
            const RECT& rect = *reinterpret_cast<RECT*>(lparam);
            SetWindowPos(window_, nullptr, rect.left, rect.top, px(420), px(244), SWP_NOACTIVATE | SWP_NOZORDER);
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
            RECT title{0, 0, client.right, px(34)};
            HBRUSH light = CreateSolidBrush(RGB(234, 244, 248)); FillRect(dc, &title, light); DeleteObject(light);
            HBRUSH border = CreateSolidBrush(RGB(85, 85, 85)); FrameRect(dc, &client, border); DeleteObject(border);
            SetTextColor(dc, RGB(17, 17, 17)); SetBkMode(dc, TRANSPARENT);
            HGDIOBJ previous = SelectObject(dc, font_); title.left = px(12); title.right -= px(34);
            DrawTextW(dc, L"中英切换快捷键", -1, &title, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
            if (previous) SelectObject(dc, previous);
            EndPaint(window_, &paint); return 0;
        }
        case WM_NCDESTROY: {
            HWND destroyed = window_; window_ = nullptr; listening_ = false;
            SetWindowLongPtrW(destroyed, GWLP_USERDATA, 0);
            if (ownerWasEnabled_ && IsWindow(owner_)) {
                EnableWindow(owner_, TRUE);
                if (IsWindowVisible(owner_)) SetForegroundWindow(owner_);
            }
            ownerWasEnabled_ = false;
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
}
