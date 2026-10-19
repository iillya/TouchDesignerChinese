#include "launch_protocol.h"
#include "menu_control_source.h"
#include "hotkey_dialog.h"
#include <filesystem>
#include <atomic>
#include <string>
#include <vector>
#include <cmath>
#include <shellapi.h>

extern "C" int TDCH_Initialize(const wchar_t*, const wchar_t*);
extern "C" const wchar_t* TDCH_Error();
extern "C" void TDCH_SetEnabled(int);
extern "C" int TDCH_RunMenuSource(const char*);

namespace {
std::atomic<HHOOK> messageHook{nullptr};
HMODULE module{};
std::atomic<HWND> host{nullptr};
std::atomic<bool> chinese{true};
std::atomic<bool> controlsReady{false};
std::atomic<bool> layoutResult{false};
bool initialized = false;
std::atomic<DWORD> uiThread{0};
std::array<bool, 256> consumedKeys{};
std::atomic<UINT> toggleKey{tdch::hotkey::defaultKey};
tdch::HotkeyDialog hotkeyDialog;
UINT toggleMessage{}, settingsMessage{};
std::filesystem::path preference, hotkeyPreference;
int64_t hostArea{};
constexpr const wchar_t* languageCaption = L"中/英";
constexpr const wchar_t* authorCaption = L"Bilibili 神说要凑数汉化";
constexpr const wchar_t* authorUrl = L"https://space.bilibili.com/281243426?spm_id_from=333.1007.0.0";

BOOL CALLBACK findHost(HWND window, LPARAM) {
    wchar_t classname[128]{};
    GetClassNameW(window, classname, 128);
    if (IsWindowVisible(window) && GetWindow(window, GW_OWNER) == nullptr &&
        std::wstring(classname).find(L"Touch") != std::wstring::npos) {
        RECT client{};
        if (GetClientRect(window, &client)) {
            const int64_t area = static_cast<int64_t>(client.right) * client.bottom;
            if (area > hostArea) { host = window; hostArea = area; }
        }
    }
    return TRUE;
}
void setLanguage(bool value) {
    chinese = value;
    TDCH_SetEnabled(value);
    if (!preference.empty()) WritePrivateProfileStringW(L"Display", L"Chinese", value ? L"1" : L"0", preference.c_str());
}
bool saveHotkey(UINT key, std::wstring& error) {
    if (!tdch::hotkey::save(hotkeyPreference, key, error)) return false;
    toggleKey = key;
    return true;
}
bool activateMenu(int action) {
    if (GetCurrentThreadId() != uiThread || !controlsReady) return false;
    if (action == 1 || action == 3) {
        // Keep the same owning-thread command used by the keyboard shortcut.
        const HWND window = host;
        const UINT message = action == 1 ? toggleMessage : settingsMessage;
        if (!message) return false;
        if (window && GetWindowThreadProcessId(window, nullptr) == uiThread && PostMessageW(window, message, 2, 0)) return true;
        return PostThreadMessageW(uiThread, message, 2, 0) != FALSE;
    }
    if (action == 2) {
        return reinterpret_cast<INT_PTR>(ShellExecuteW(host, L"open", authorUrl, nullptr, nullptr, SW_SHOWNORMAL)) > 32;
    }
    return false;
}
int menuWidth(int action, double points, UINT dpi) {
    if ((action != 1 && action != 2) || !std::isfinite(points) || points < 6 || points > 40) return 0;
    LOGFONTW definition{};
    definition.lfHeight = -static_cast<LONG>(std::lround(points * (dpi ? dpi : 96) / 72));
    wcscpy_s(definition.lfFaceName, L"Microsoft YaHei");
    HFONT font = CreateFontIndirectW(&definition);
    HDC dc = CreateCompatibleDC(nullptr);
    if (!font || !dc) { if (font) DeleteObject(font); if (dc) DeleteDC(dc); return 0; }
    HGDIOBJ previous = SelectObject(dc, font);
    SIZE extent{};
    const wchar_t* caption = action == 1 ? languageCaption : authorCaption;
    const BOOL measured = GetTextExtentPoint32W(dc, caption, static_cast<int>(wcslen(caption)), &extent);
    if (previous) SelectObject(dc, previous);
    DeleteDC(dc);
    DeleteObject(font);
    // Native panels use logical UI pixels; the host handles monitor scaling.
    return measured ? MulDiv(extent.cx, 96, static_cast<int>(dpi ? dpi : 96)) + 16 : 0;
}
LRESULT CALLBACK controlMessages(int code, WPARAM wparam, LPARAM lparam) {
    if (code >= 0 && wparam == PM_REMOVE) {
        auto msg = reinterpret_cast<MSG*>(lparam);
        if (msg->message == settingsMessage && settingsMessage) {
            hotkeyDialog.open(module, host, toggleKey, saveHotkey);
            msg->message = WM_NULL;
        } else if (msg->message == toggleMessage) {
            setLanguage(msg->wParam == 2 ? !chinese : msg->wParam != 0);
            msg->message = WM_NULL;
        } else {
            const bool modified = (GetKeyState(VK_SHIFT) & 0x8000) || (GetKeyState(VK_CONTROL) & 0x8000) ||
                (GetKeyState(VK_MENU) & 0x8000) || (GetKeyState(VK_LWIN) & 0x8000) || (GetKeyState(VK_RWIN) & 0x8000);
            const UINT key = static_cast<UINT>(msg->wParam);
            const bool down = msg->message == WM_KEYDOWN || msg->message == WM_SYSKEYDOWN;
            const bool up = msg->message == WM_KEYUP || msg->message == WM_SYSKEYUP;
            if (up && key < consumedKeys.size() && consumedKeys[key]) {
                consumedKeys[key] = false;
                msg->message = WM_NULL;
            } else if (hotkeyDialog.filter(*msg, modified)) {
                msg->message = WM_NULL;
            } else if (down && key < consumedKeys.size() &&
                       ((consumedKeys[key] && (msg->lParam & (1LL << 30))) ||
                        (!hotkeyDialog.window() && key == toggleKey && !modified))) {
                if (!(msg->lParam & (1LL << 30))) setLanguage(!chinese);
                consumedKeys[key] = true;
                msg->message = WM_NULL;
            }
        }
    }
    return CallNextHookEx(messageHook, code, wparam, lparam);
}
bool installControls() {
    uiThread = GetCurrentThreadId();
    toggleMessage = RegisterWindowMessageW(L"TouchDesignerChinese.DisplayLanguage.v1");
    settingsMessage = RegisterWindowMessageW(L"TouchDesignerChinese.HotkeySettings.v1");
    if (!toggleMessage || !settingsMessage) return false;
    messageHook = SetWindowsHookExW(WH_GETMESSAGE, controlMessages, nullptr, GetCurrentThreadId());
    if (!messageHook) return false;
    std::vector<wchar_t> folder(32768);
    const DWORD folderLength = GetEnvironmentVariableW(L"LOCALAPPDATA", folder.data(), 32768);
    if (folderLength && folderLength < 32768) {
        auto directory = std::filesystem::path(folder.data()) / L"TouchDesignerChinese";
        std::vector<wchar_t> testRoot(32768);
        const DWORD testLength = GetEnvironmentVariableW(L"TDCH_TEST_ROOT", testRoot.data(), 32768);
        if (testLength && testLength < 32768) directory = testRoot.data();
        std::error_code error;
        std::filesystem::create_directories(directory, error);
        if (!error) {
            preference = directory / L"display.ini";
            hotkeyPreference = directory / L"hotkeys.ini";
        }
    }
    toggleKey = tdch::hotkey::load(hotkeyPreference);
    chinese = preference.empty() || GetPrivateProfileIntW(L"Display", L"Chinese", 1, preference.c_str()) != 0;
    TDCH_SetEnabled(chinese);
    EnumThreadWindows(GetCurrentThreadId(), findHost, 0);
    return TDCH_RunMenuSource(tdch::menuBootstrap) != 0;
}
}

extern "C" __declspec(dllexport) DWORD TDCH_UiThread() { return uiThread; }
extern "C" __declspec(dllexport) int TDCH_ControlsReady() { return controlsReady && messageHook; }
extern "C" __declspec(dllexport) int TDCH_Language() { return chinese; }
extern "C" __declspec(dllexport) UINT TDCH_Hotkey() { return toggleKey; }
extern "C" __declspec(dllexport) HWND TDCH_HotkeyDialog() { return GetCurrentThreadId() == uiThread ? hotkeyDialog.window() : nullptr; }
extern "C" __declspec(dllexport) HWND TDCH_CommandWindow() { return host; }
extern "C" __declspec(dllexport) void TDCH_MenuReady(int ready) {
    if (GetCurrentThreadId() == uiThread) controlsReady = ready != 0;
}
extern "C" __declspec(dllexport) int TDCH_MenuActivate(int action) { return activateMenu(action); }
extern "C" __declspec(dllexport) int TDCH_MenuActive() {
    if (GetCurrentThreadId() != uiThread) return 0;
    if (!IsWindow(host)) {
        host = nullptr; hostArea = 0;
        EnumThreadWindows(uiThread, findHost, 0);
    }
    return host && GetForegroundWindow() == host;
}
extern "C" __declspec(dllexport) int TDCH_MenuWidth(int action, double points) {
    if (GetCurrentThreadId() != uiThread) return 0;
    const UINT dpi = host ? GetDpiForWindow(host) : 96;
    return menuWidth(action, points, dpi);
}
extern "C" __declspec(dllexport) void TDCH_MenuLayoutResult(int fits) {
    if (GetCurrentThreadId() == uiThread) layoutResult = fits != 0;
}
extern "C" __declspec(dllexport) int TDCH_VerifyControlLayout() {
    if (GetCurrentThreadId() != uiThread || !controlsReady) return 0;
    layoutResult = false;
    constexpr char verify[] = "__import__('sys').modules['_touchdesigner_chinese_menu'].report_layout()";
    return TDCH_RunMenuSource(verify) && layoutResult;
}

extern "C" __declspec(dllexport) LRESULT CALLBACK TDCH_LaunchHook(int code, WPARAM wparam, LPARAM lparam) {
    if (code >= 0 && wparam == PM_REMOVE && !initialized) {
        wchar_t token[256]{};
        const DWORD tokenLength = GetEnvironmentVariableW(L"TDCH_LAUNCH_TOKEN", token, 256);
        if (!tokenLength || tokenLength >= 256) return CallNextHookEx(nullptr, code, wparam, lparam);
        HANDLE mapping = OpenFileMappingW(FILE_MAP_ALL_ACCESS, FALSE, token);
        if (!mapping) return CallNextHookEx(nullptr, code, wparam, lparam);
        auto status = static_cast<tdch::LaunchStatus*>(MapViewOfFile(mapping, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(tdch::LaunchStatus)));
        if (status && status->version == tdch::protocolVersion && status->processId == GetCurrentProcessId() &&
            status->guiThreadId == GetCurrentThreadId() && status->state == 0) {
            initialized = true;
            GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                              reinterpret_cast<LPCWSTR>(&TDCH_LaunchHook), &module);
            std::vector<wchar_t> filename(32768);
            const DWORD length = GetModuleFileNameW(module, filename.data(), 32768);
            int count = 0;
            if (length && length < 32768) {
                const auto directory = std::filesystem::path(filename.data()).parent_path();
                count = TDCH_Initialize((directory / L"translations/dictionary_zh.json").c_str(),
                                        (directory / L"compatibility/native-ui-v1.sig").c_str());
            }
            status->slots = static_cast<DWORD>(count);
            if (count) {
                if (!installControls()) {
                    status->error = GetLastError();
                    wcscpy_s(status->message, L"Translation ready; menu controls could not be installed");
                }
                InterlockedExchange(&status->state, 1);
            } else {
                wcsncpy_s(status->message, TDCH_Error(), _TRUNCATE);
                InterlockedExchange(&status->state, -1);
            }
        }
        if (status) UnmapViewOfFile(status);
        CloseHandle(mapping);
    }
    return CallNextHookEx(nullptr, code, wparam, lparam);
}
