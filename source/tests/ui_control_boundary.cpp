// Real native action routing; the test build alone intercepts external URLs.
#include "../native/launch_protocol.h"
#include <shellapi.h>
#include <string>
#include <thread>
#include <iostream>
#include <cstdlib>
#include <fstream>
#include <unordered_map>
namespace audit {
int opened{}, checks{}, language = -1;
std::wstring verb, url;
bool noArguments{};
int show{};
bool modified{};
std::string source;
std::unordered_map<HGDIOBJ, const char*> ownedGdi;
}
template<class T> T trackGdi(T value, const char* kind) { if (value) audit::ownedGdi[value] = kind; return value; }
BOOL WINAPI trackedDeleteObject(HGDIOBJ value) {
    const BOOL result = DeleteObject(value);
    const auto found = audit::ownedGdi.find(value);
    if (found != audit::ownedGdi.end()) {
        if (result) audit::ownedGdi.erase(found);
        else std::cerr << "DeleteObject failed for " << found->second << '\n';
    }
    return result;
}
HINSTANCE WINAPI fakeShellExecuteW(HWND, LPCWSTR verb, LPCWSTR url, LPCWSTR arguments, LPCWSTR directory, int show) {
    ++audit::opened;
    audit::verb = verb ? verb : L"";
    audit::url = url ? url : L"";
    audit::noArguments = !arguments && !directory;
    audit::show = show;
    return reinterpret_cast<HINSTANCE>(33);
}
SHORT WINAPI fakeGetKeyState(int key) {
    return audit::modified && key == VK_CONTROL ? static_cast<SHORT>(0x8000) : 0;
}
#define ShellExecuteW fakeShellExecuteW
#define GetKeyState fakeGetKeyState
#define CreateFontW(...) trackGdi(CreateFontW(__VA_ARGS__), "font")
#define CreateSolidBrush(...) trackGdi(CreateSolidBrush(__VA_ARGS__), "brush")
#define DeleteObject trackedDeleteObject
#include "../native/ui_control.cpp"
#undef ShellExecuteW
#undef GetKeyState
#undef CreateFontW
#undef CreateSolidBrush
#undef DeleteObject
extern "C" int TDCH_Initialize(const wchar_t*, const wchar_t*) { return 11; }
extern "C" const wchar_t* TDCH_Error() { return L""; }
extern "C" void TDCH_SetEnabled(int value) { audit::language = value; }
extern "C" int TDCH_RunMenuSource(const char* source) {
    audit::source = source;
    if (audit::source.find("report_layout") != std::string::npos) TDCH_MenuLayoutResult(1);
    return 1;
}
void check(bool value, const char* description) {
    ++audit::checks;
    if (!value) { std::cerr << description << '\n'; std::exit(1); }
}
int main() {
    uiThread = GetCurrentThreadId();
    module = GetModuleHandleW(nullptr);
    toggleMessage = RegisterWindowMessageW(L"TouchDesignerChinese.DisplayLanguage.v1");
    settingsMessage = RegisterWindowMessageW(L"TouchDesignerChinese.HotkeySettings.v1");
    HWND window = CreateWindowW(L"STATIC", L"Owned hidden menu fixture", WS_OVERLAPPEDWINDOW,
        0, 0, 300, 100, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    check(window && !IsWindowVisible(window), "owned window remains hidden");
    host = window;
    check(!TDCH_MenuActivate(1) && !TDCH_MenuActivate(2), "unready menu cannot activate");
    TDCH_MenuReady(1);
    check(!TDCH_MenuActivate(0) && !TDCH_MenuActivate(4), "unknown actions are refused");
    check(TDCH_MenuActivate(1) != 0, "language action posts owning-thread command");
    MSG command{};
    check(PeekMessageW(&command, window, toggleMessage, toggleMessage, PM_REMOVE) && command.wParam == 2,
          "same registered toggle command");
    controlMessages(0, PM_REMOVE, reinterpret_cast<LPARAM>(&command));
    check(!chinese && audit::language == 0 && command.message == WM_NULL, "command changes English display");
    setLanguage(true);
    check(chinese && audit::language == 1, "Chinese display restored");
    check(TDCH_MenuActivate(2) && audit::opened == 1 && audit::verb == L"open" &&
          audit::url == L"https://space.bilibili.com/281243426?spm_id_from=333.1007.0.0" &&
          audit::noArguments && audit::show == SW_SHOWNORMAL, "exact Nuke author URL opened once");
    for (UINT dpi : {96u, 120u, 144u, 192u}) {
        const int language = menuWidth(1, 9, dpi), author = menuWidth(2, 9, dpi);
        check(language > 16 && author > language && author < 240, "measured menu widths fit logical pixels");
        check(menuWidth(2, 18, dpi) > author, "larger font expands author entry");
    }
    check(menuWidth(0, 9, 96) == 0 && menuWidth(2, 0, 96) == 0 && menuWidth(2, 100, 96) == 0 &&
          menuWidth(2, NAN, 96) == 0, "unknown font/entry inputs refused");
    check(TDCH_VerifyControlLayout() && audit::source.find("report_layout") != std::string::npos,
          "layout check reaches private menu module");
    wchar_t temporary[32768]{};
    GetTempPathW(32768, temporary);
    auto fixture = std::filesystem::path(temporary) / (L"TouchDesignerChinese-hotkey-checks-" + std::to_wstring(GetCurrentProcessId()));
    hotkeyPreference = fixture / L"hotkeys.ini";
    check(tdch::hotkey::load(hotkeyPreference) == VK_F12, "missing configuration uses F12");
    for (UINT key : std::array<UINT, 10>{'A', '0', VK_F1, VK_F24, VK_SPACE, VK_TAB, VK_RETURN, VK_BACK, VK_LEFT, VK_INSERT})
        check(tdch::hotkey::valid(key) && !tdch::hotkey::name(key).empty(), "Nuke single-key categories accepted");
    for (UINT key : {0u, UINT(VK_ESCAPE), UINT(VK_CONTROL), UINT(VK_SHIFT), UINT(VK_MENU), UINT(VK_LWIN), UINT(VK_OEM_3), 65535u})
        check(!tdch::hotkey::valid(key), "escape/modifiers/punctuation refused");
    std::wstring error;
    check(saveHotkey(VK_F9, error) && TDCH_Hotkey() == VK_F9 && tdch::hotkey::load(hotkeyPreference) == VK_F9,
          "saved custom key can be loaded again");
    auto keyboard = [&](HWND target, UINT message, UINT key, LPARAM flags = 0) {
        MSG input{}; input.hwnd = target; input.message = message; input.wParam = key; input.lParam = flags;
        controlMessages(0, PM_REMOVE, reinterpret_cast<LPARAM>(&input)); return input.message;
    };
    setLanguage(true);
    check(keyboard(window, WM_KEYDOWN, VK_F12) == WM_KEYDOWN && chinese, "previous shortcut passes through");
    check(keyboard(window, WM_KEYDOWN, VK_F9) == WM_NULL && !chinese, "custom shortcut toggles once");
    check(keyboard(window, WM_KEYDOWN, VK_F9, 1LL << 30) == WM_NULL && !chinese, "auto repeat does not toggle");
    audit::modified = true;
    check(keyboard(window, WM_SYSKEYUP, VK_F9) == WM_NULL, "matched key release consumed even after modifiers change");
    check(keyboard(window, WM_KEYDOWN, VK_F9) == WM_KEYDOWN && !chinese, "combination passes through");
    audit::modified = false;
    check(hotkeyDialog.open(module, window, toggleKey, saveHotkey, false) && !IsWindowEnabled(window), "owned popup disables only its owner");
    HWND dialog = TDCH_HotkeyDialog();
    check(dialog && !IsWindowVisible(dialog), "fixture popup remains hidden");
    check(hotkeyDialog.open(module, window, toggleKey, saveHotkey, false) && TDCH_HotkeyDialog() == dialog,
          "repeated opening reuses one popup");
    check(keyboard(window, WM_KEYDOWN, VK_F9) == WM_KEYDOWN && !chinese, "open popup suppresses host language shortcut");
    auto click = [&](int id) { SendMessageW(TDCH_HotkeyDialog(), WM_COMMAND, MAKEWPARAM(id, BN_CLICKED), 0); };
    click(tdch::HotkeyDialog::captureId);
    check(hotkeyDialog.listening() && !IsWindowEnabled(GetDlgItem(dialog, IDOK)), "capture disables saving");
    audit::modified = true;
    check(keyboard(GetDlgItem(dialog, tdch::HotkeyDialog::captureId), WM_KEYDOWN, 'G') == WM_NULL &&
          hotkeyDialog.listening() && hotkeyDialog.pending() == VK_F9, "combination does not replace pending key");
    keyboard(dialog, WM_KEYUP, 'G');
    audit::modified = false;
    check(keyboard(dialog, WM_KEYDOWN, VK_ESCAPE) == WM_NULL && !hotkeyDialog.listening() &&
          hotkeyDialog.pending() == VK_F9 && TDCH_HotkeyDialog() == dialog, "Escape cancels capture without closing popup");
    keyboard(dialog, WM_KEYUP, VK_ESCAPE);
    click(tdch::HotkeyDialog::captureId);
    check(keyboard(dialog, WM_KEYDOWN, VK_F8) == WM_NULL && !hotkeyDialog.listening() &&
          hotkeyDialog.pending() == VK_F8 && TDCH_Hotkey() == VK_F9 && !chinese, "recording changes only pending key");
    keyboard(dialog, WM_KEYUP, VK_F8);
    click(IDCANCEL);
    check(!TDCH_HotkeyDialog() && IsWindowEnabled(window) && TDCH_Hotkey() == VK_F9 &&
          tdch::hotkey::load(hotkeyPreference) == VK_F9, "cancel restores owner and preserves saved key");
    hotkeyDialog.open(module, window, toggleKey, saveHotkey, false);
    dialog = TDCH_HotkeyDialog();
    click(tdch::HotkeyDialog::captureId);
    keyboard(dialog, WM_KEYDOWN, 'G'); keyboard(dialog, WM_KEYUP, 'G');
    click(IDOK);
    check(!TDCH_HotkeyDialog() && TDCH_Hotkey() == 'G' && tdch::hotkey::load(hotkeyPreference) == 'G', "OK persists recorded letter");
    hotkeyDialog.open(module, window, toggleKey, saveHotkey, false);
    click(tdch::HotkeyDialog::resetId);
    check(hotkeyDialog.pending() == VK_F12 && TDCH_Hotkey() == 'G', "reset is pending until confirmed");
    click(IDOK);
    check(TDCH_Hotkey() == VK_F12 && tdch::hotkey::load(hotkeyPreference) == VK_F12, "reset persists F12 after OK");
    hotkeyDialog.open(module, window, toggleKey, saveHotkey, false);
    dialog = TDCH_HotkeyDialog();
    click(tdch::HotkeyDialog::captureId);
    keyboard(dialog, WM_KEYDOWN, VK_F10); keyboard(dialog, WM_KEYUP, VK_F10);
    auto savedPath = hotkeyPreference;
    hotkeyPreference = fixture; // Existing directory cannot replace the config file.
    click(IDOK);
    wchar_t failure[160]{}; GetWindowTextW(GetDlgItem(dialog, tdch::HotkeyDialog::errorId), failure, 160);
    check(TDCH_HotkeyDialog() == dialog && TDCH_Hotkey() == VK_F12 && failure[0], "save failure remains visible without changing active key");
    hotkeyPreference = savedPath;
    click(IDCANCEL);
    for (const char* data : {"[Hotkeys]\nVersion=2\nToggleVirtualKey=120\n", "[Hotkeys]\nVersion=1\nToggleVirtualKey=27\n",
                            "[Hotkeys]\nVersion=1\nToggleVirtualKey=120garbage\n"}) {
        std::ofstream config(hotkeyPreference, std::ios::binary | std::ios::trunc); config << data; config.close();
        check(tdch::hotkey::load(hotkeyPreference) == VK_F12, "malformed or unsupported config falls back to F12");
    }
    for (int i = 0; i < 2; ++i) { hotkeyDialog.open(module, window, toggleKey, saveHotkey, false); click(IDCANCEL); }
    const auto drain = [] {
        MSG idle{};
        while (PeekMessageW(&idle, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&idle); DispatchMessageW(&idle); }
        GdiFlush();
    };
    drain();
    GdiFlush();
    DWORD objects = GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS);
    for (int i = 0; i < 30; ++i) { hotkeyDialog.open(module, window, toggleKey, saveHotkey, false); click(IDCANCEL); drain(); }
    GdiFlush();
    std::cout << "Popup GDI objects before=" << objects << " after=" << GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS) << '\n';
    std::cout << "Own GDI handles remaining=" << audit::ownedGdi.size() << '\n';
    check(audit::ownedGdi.size() == 2 && GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS) == objects,
          "popup reuses exactly one font/brush with stable GDI counts");
    const int opened = audit::opened;
    bool refused = false;
    std::thread worker([&] {
        TDCH_MenuReady(0);
        refused = TDCH_MenuActivate(2) == 0 && TDCH_MenuWidth(2, 9) == 0 && TDCH_VerifyControlLayout() == 0;
    });
    worker.join();
    check(refused && controlsReady && audit::opened == opened, "foreign thread cannot mutate menu or open URL");
    TDCH_MenuReady(0);
    check(!TDCH_VerifyControlLayout(), "missing controls fail verification");
    DestroyWindow(window);
    std::cout << audit::checks << " menu/shortcut checks passed; owned hidden windows; no OS input; external URLs intercepted\n";
}
