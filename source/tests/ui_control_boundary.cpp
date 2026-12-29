// Real native action routing; the test build alone intercepts external URLs.
#include "../native/launch_protocol.h"
#include <shellapi.h>
#include <string>
#include <thread>
#include <iostream>
#include <cstdlib>
#include <fstream>
#include <unordered_map>
#include <atomic>
namespace audit {
int opened{}, checks{};
std::atomic<int> language{-1};
std::atomic<int> languageCalls{};
void (*enabledCallback)(int){};
std::wstring verb, url;
bool noArguments{};
int show{};
std::atomic<bool> modified{};
std::atomic<int> leaveRequests{};
std::string source;
int initializationCalls{}, initializationResult = 11;
bool pendingInitialization{};
int queueCalls{}, queueResult{}, scriptCalls{};
bool sdkImported{}, sdkResourcesReady{}, menuModulePublished{};
int (__cdecl* queuedCallback)(void*){};
std::atomic<DWORD> languageThread{};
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
BOOL WINAPI fakeTrackMouseEvent(LPTRACKMOUSEEVENT request) {
    if (request && request->dwFlags == TME_LEAVE && request->hwndTrack) ++audit::leaveRequests;
    return TRUE; // Hidden fixtures have no physical pointer; inject the matching leave below.
}
FARPROC WINAPI fakeGetProcAddress(HMODULE module, LPCSTR name) {
    if (std::string_view(name) == "PyImport_GetModuleDict")
        return reinterpret_cast<FARPROC>(+[]() -> void* { return &audit::sdkImported; });
    if (std::string_view(name) == "PyDict_GetItemString")
        return reinterpret_cast<FARPROC>(+[](void*, const char* key) -> void* {
            const std::string_view name(key);
            if (name == "td" && audit::sdkImported) return &audit::sdkImported;
            if (name == "_touchdesigner_chinese_menu" && audit::menuModulePublished) return &audit::menuModulePublished;
            return nullptr;
        });
    return GetProcAddress(module, name);
}
#define ShellExecuteW fakeShellExecuteW
#define GetKeyState fakeGetKeyState
#define TrackMouseEvent fakeTrackMouseEvent
#define GetProcAddress fakeGetProcAddress
#define CreateFontW(...) trackGdi(CreateFontW(__VA_ARGS__), "font")
#define CreateSolidBrush(...) trackGdi(CreateSolidBrush(__VA_ARGS__), "brush")
#define DeleteObject trackedDeleteObject
#include "../native/ui_control.cpp"
#undef ShellExecuteW
#undef GetKeyState
#undef TrackMouseEvent
#undef GetProcAddress
#undef CreateFontW
#undef CreateSolidBrush
#undef DeleteObject
extern "C" int TDCH_Initialize(const wchar_t*, const wchar_t*) { ++audit::initializationCalls; return audit::initializationResult; }
extern "C" int TDCH_InitializationPending() { return audit::pendingInitialization; }
extern "C" const wchar_t* TDCH_Error() { return L""; }
extern "C" void TDCH_SetEnabled(int value) {
    audit::language = value; audit::languageThread = GetCurrentThreadId(); ++audit::languageCalls;
    if (audit::enabledCallback) audit::enabledCallback(value);
}
extern "C" int TDCH_Enabled() { return audit::language; }
extern "C" void TDCH_RefreshWindowCaptions() {}
extern "C" int TDCH_RunMenuSource(const char* source) {
    audit::source = source;
    if (audit::source.find("report_layout") != std::string::npos) TDCH_MenuLayoutResult(1);
    return 1;
}
void check(bool value, const char* description) {
    ++audit::checks;
    if (!value) { std::cerr << description << '\n'; std::exit(1); }
}
void settleLanguage() {
    const auto deadline = GetTickCount64() + 1000;
    do {
        TDCH_PollControls();
        if (!languagePending) return;
        Sleep(1);
    } while (GetTickCount64() < deadline);
    check(false, "SDK language request settles without input-thread refresh");
}
int main(int argc, char**) {
    // The optional real menu entry shows a popup. Refuse it on the user's
    // desktop; the isolated runner creates a specifically named desktop.
    if (argc > 1) {
        wchar_t desktop[256]{}; DWORD needed{};
        check(GetUserObjectInformationW(GetThreadDesktop(GetCurrentThreadId()), UOI_NAME, desktop, sizeof(desktop), &needed) &&
              std::wstring(desktop).find(L"TDCH_Entry_") == 0, "visible fixture requires its private desktop");
    }
    uiThread = GetCurrentThreadId();
    sdkThread = uiThread.load(); nativeCount = 1; // Model a later SDK frame explicitly below.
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
    settleLanguage();
    check(!chinese && audit::language == 0 && command.message == WM_NULL, "command changes English display");
    setLanguage(true); settleLanguage();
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
        controlMessages(0, PM_REMOVE, reinterpret_cast<LPARAM>(&input)); settleLanguage(); return input.message;
    };
    setLanguage(true); settleLanguage();
    check(keyboard(window, WM_KEYDOWN, VK_F12) == WM_KEYDOWN && chinese, "previous shortcut passes through");
    check(keyboard(window, WM_KEYDOWN, VK_F9) == WM_NULL && !chinese, "custom shortcut toggles once");
    check(keyboard(window, WM_KEYDOWN, VK_F9, 1LL << 30) == WM_NULL && !chinese, "auto repeat does not toggle");
    audit::modified = true;
    check(keyboard(window, WM_SYSKEYUP, VK_F9) == WM_NULL, "matched key release consumed even after modifiers change");
    check(keyboard(window, WM_KEYDOWN, VK_F9) == WM_KEYDOWN && !chinese, "combination passes through");
    audit::modified = false;
    check(keyboard(window, WM_KEYDOWN, VK_F9, 1LL << 30) == WM_KEYDOWN &&
          keyboard(window, WM_KEYUP, VK_F9) == WM_KEYUP && !chinese,
          "modifier release during host shortcut preserves repeat and release");
    // Install the real hook. Popup input belongs to a separate message queue;
    // the host must remain enabled and continue retrieving its own messages.
    messageHook = SetWindowsHookExW(WH_GETMESSAGE, controlMessages, nullptr, uiThread);
    check(messageHook != nullptr, "real host message hook installed");
    const auto pump = [] {
        MSG message{};
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
            TranslateMessage(&message); DispatchMessageW(&message);
        }
    };
    const auto wait = [&](auto predicate, const char* description) {
        const ULONGLONG deadline = GetTickCount64() + 4000;
        while (!predicate() && GetTickCount64() < deadline) { pump(); Sleep(1); }
        check(predicate(), description);
    };
    const auto text = [](HWND target) {
        wchar_t value[256]{};
        DWORD_PTR result{};
        if (!SendMessageTimeoutW(target, WM_GETTEXT, 256, reinterpret_cast<LPARAM>(value),
            SMTO_ABORTIFHUNG, 1000, &result)) return std::wstring{};
        return std::wstring(value);
    };
    HWND dialog{};
    const auto open = [&] {
        check(hotkeyDialog.open(module, window, toggleKey, saveHotkey, false), "async open accepted");
        wait([&] { return TDCH_HotkeyDialog() != nullptr; }, "popup created without blocking host");
        dialog = TDCH_HotkeyDialog();
        check(IsWindowEnabled(window) && !IsWindowVisible(dialog), "host stays enabled; fixture popup stays hidden");
        check(GetWindowThreadProcessId(dialog, nullptr) != uiThread && GetWindow(dialog, GW_OWNER) == window,
              "owned popup runs on an independent UI thread");
    };
    const auto closed = [&] {
        wait([&] { return !hotkeyDialog.active(); }, "popup worker terminates after closing");
        check(!TDCH_HotkeyDialog() && IsWindowEnabled(window), "closed popup leaves host responsive");
    };
    const auto click = [&](int id) {
        HWND button = GetDlgItem(dialog, id);
        check(button && PostMessageW(button, WM_LBUTTONDOWN, MK_LBUTTON, MAKELPARAM(8, 8)) &&
              PostMessageW(button, WM_LBUTTONUP, 0, MAKELPARAM(8, 8)), "queued mouse click targets owned control only");
    };
    const auto capture = [&] {
        click(tdch::HotkeyDialog::captureId);
        wait([&] { return !IsWindowEnabled(GetDlgItem(dialog, IDOK)); }, "queued mouse click starts capture on worker");
    };
    const auto key = [&](UINT code) {
        check(PostMessageW(dialog, WM_KEYDOWN, code, 0) && PostMessageW(dialog, WM_KEYUP, code, 0),
              "queued key targets popup only");
    };
    const auto recorded = [&](UINT code) {
        key(code);
        wait([&] { return IsWindowEnabled(GetDlgItem(dialog, IDOK)) &&
            text(GetDlgItem(dialog, tdch::HotkeyDialog::captureId)) == L"快捷键：" + tdch::hotkey::name(code); },
            "worker records key without host dispatch");
    };
    open();
    check(hotkeyDialog.open(module, window, toggleKey, saveHotkey, false) && TDCH_HotkeyDialog() == dialog,
          "repeated opening reuses one popup");
    check(keyboard(window, WM_KEYDOWN, VK_F9) == WM_KEYDOWN && !chinese, "open popup suppresses host language shortcut");
    check(PostMessageW(window, WM_APP + 111, 0, 0) != 0, "host heartbeat queued");
    MSG heartbeat{};
    check(PeekMessageW(&heartbeat, window, WM_APP + 111, WM_APP + 111, PM_REMOVE) && heartbeat.message == WM_APP + 111,
          "real hook retrieves host heartbeat while popup is open");
    // Deliver messages only to our hidden controls; never move the system pointer.
    const auto buttonColor = [&](int id, UINT state) {
        HWND button = GetDlgItem(dialog, id);
        HDC screen = GetDC(nullptr), dc = CreateCompatibleDC(screen);
        HBITMAP bitmap = CreateCompatibleBitmap(screen, 64, 32);
        HGDIOBJ previous = SelectObject(dc, bitmap);
        DRAWITEMSTRUCT draw{ODT_BUTTON, static_cast<UINT>(id), 0, ODA_DRAWENTIRE, state, button, dc, {0, 0, 64, 32}, 0};
        SendMessageW(dialog, WM_DRAWITEM, id, reinterpret_cast<LPARAM>(&draw));
        const COLORREF color = GetPixel(dc, 4, 4);
        SelectObject(dc, previous); DeleteObject(bitmap); DeleteDC(dc); ReleaseDC(nullptr, screen);
        return color;
    };
    for (int id : std::array<int, 5>{tdch::HotkeyDialog::captureId, tdch::HotkeyDialog::resetId,
                   tdch::HotkeyDialog::closeId, IDCANCEL, IDOK}) {
        HWND button = GetDlgItem(dialog, id);
        const COLORREF normal = buttonColor(id, 0);
        SendMessageW(button, WM_MOUSEMOVE, 0, MAKELPARAM(8, 8));
        check(buttonColor(id, 0) == RGB(76, 88, 106), "all five controls highlight on hover");
        check(buttonColor(id, ODS_SELECTED) == RGB(37, 37, 37), "pressed color takes precedence over hover");
        check(buttonColor(id, ODS_DISABLED) == normal, "disabled button never paints a hover highlight");
        SendMessageW(button, WM_CAPTURECHANGED, 0, 0);
        check(buttonColor(id, 0) == RGB(76, 88, 106), "normal click release retains hover until leave");
        SendMessageW(button, WM_MOUSELEAVE, 0, 0);
        check(buttonColor(id, 0) == normal && buttonColor(id, ODS_FOCUS) == normal,
              "leaving restores fill and keyboard focus stays distinct");
        SendMessageW(button, WM_MOUSEMOVE, 0, MAKELPARAM(8, 8));
        SendMessageW(button, WM_MOUSEMOVE, MK_LBUTTON, MAKELPARAM(-1, -1));
        check(buttonColor(id, 0) == normal, "captured move outside button clears highlight");
        SendMessageW(button, WM_MOUSEMOVE, 0, MAKELPARAM(8, 8));
        SendMessageW(button, WM_CANCELMODE, 0, 0);
        check(buttonColor(id, 0) == normal, "cancel clears hover state");
    }
    check(audit::leaveRequests >= 15, "buttons request native mouse-leave tracking");
    capture();
    audit::modified = true;
    key('G');
    wait([&] { return !text(GetDlgItem(dialog, tdch::HotkeyDialog::errorId)).empty(); }, "combination rejected visibly");
    check(!IsWindowEnabled(GetDlgItem(dialog, IDOK)), "invalid combination keeps recording active");
    audit::modified = false;
    key(VK_ESCAPE);
    wait([&] { return IsWindowEnabled(GetDlgItem(dialog, IDOK)); }, "Escape cancels capture");
    check(TDCH_HotkeyDialog() == dialog && text(GetDlgItem(dialog, tdch::HotkeyDialog::captureId)) == L"快捷键：F9",
          "Escape preserves pending key and popup");
    capture(); recorded(VK_F8);
    check(TDCH_Hotkey() == VK_F9 && !chinese, "recording does not change active key or display language");
    click(IDCANCEL); closed();
    check(TDCH_Hotkey() == VK_F9 && tdch::hotkey::load(hotkeyPreference) == VK_F9, "cancel preserves saved key");
    open(); capture(); recorded('G'); click(IDOK); closed();
    check(TDCH_Hotkey() == 'G' && tdch::hotkey::load(hotkeyPreference) == 'G', "OK persists recorded letter");
    open(); click(tdch::HotkeyDialog::resetId);
    wait([&] { return text(GetDlgItem(dialog, tdch::HotkeyDialog::captureId)) == L"快捷键：F12"; }, "reset changes pending key");
    check(TDCH_Hotkey() == 'G', "reset waits for confirmation");
    click(IDOK); closed();
    check(TDCH_Hotkey() == VK_F12 && tdch::hotkey::load(hotkeyPreference) == VK_F12, "reset persists F12 after OK");
    open(); capture(); recorded(VK_RETURN);
    check(TDCH_HotkeyDialog() == dialog && TDCH_Hotkey() == VK_F12, "captured Return does not click OK");
    key(VK_RETURN);
    closed();
    check(TDCH_Hotkey() == VK_RETURN, "later Return confirms pending shortcut");
    std::wstring restoreError;
    check(saveHotkey(VK_F12, restoreError), "restore fixture key");
    auto savedPath = hotkeyPreference;
    hotkeyPreference = fixture; // Existing directory cannot replace the file.
    open(); capture(); recorded(VK_F10); click(IDOK);
    wait([&] { return !text(GetDlgItem(dialog, tdch::HotkeyDialog::errorId)).empty(); }, "save error displayed");
    check(TDCH_HotkeyDialog() == dialog && TDCH_Hotkey() == VK_F12, "failed save leaves active key unchanged");
    click(tdch::HotkeyDialog::closeId); closed();
    hotkeyPreference = savedPath;
    for (const char* data : {"[Hotkeys]\nVersion=2\nToggleVirtualKey=120\n", "[Hotkeys]\nVersion=1\nToggleVirtualKey=27\n",
                            "[Hotkeys]\nVersion=1\nToggleVirtualKey=120garbage\n"}) {
        std::ofstream config(hotkeyPreference, std::ios::binary | std::ios::trunc); config << data; config.close();
        check(tdch::hotkey::load(hotkeyPreference) == VK_F12, "malformed config falls back to F12");
    }
    // Repeated creation must release this component's resources, including on
    // normal WM_CLOSE. Strict counts cover handles owned by production code;
    // process-wide Windows theme caches are logged separately.
    for (int i = 0; i < 2; ++i) { open(); click(IDCANCEL); closed(); }
    const DWORD objects = GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS);
    for (int i = 0; i < 30; ++i) {
        open();
        check(PostMessageW(dialog, WM_CLOSE, 0, 0) != 0, "queued close accepted");
        closed();
        check(audit::ownedGdi.empty(), "all popup-owned fonts and brushes released");
    }
    std::cout << "Popup process GDI objects before=" << objects << " after=" << GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS) << '\n';
    check(audit::ownedGdi.empty(), "no popup-owned GDI leak");
    check(GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS) == objects, "process GDI count stable after thirty popup lifetimes");
    if (argc > 1) {
        check(TDCH_MenuActivate(3) != 0, "real menu settings command accepted");
        wait([&] { return TDCH_HotkeyDialog() && IsWindowVisible(TDCH_HotkeyDialog()); }, "real hook opens visible popup and returns");
        dialog = TDCH_HotkeyDialog();
        check(IsWindowEnabled(window) && GetWindowThreadProcessId(dialog, nullptr) != uiThread,
              "real entry keeps owner enabled and popup on worker");
        capture(); recorded(VK_F9); click(IDOK); closed();
        check(TDCH_Hotkey() == VK_F9, "real entry records and saves custom key");
        check(TDCH_MenuActivate(3) != 0, "real entry can reopen");
        wait([&] { return TDCH_HotkeyDialog() && IsWindowVisible(TDCH_HotkeyDialog()); }, "visible popup reopens");
        dialog = TDCH_HotkeyDialog(); click(IDCANCEL); closed();
    }
    UnhookWindowsHookEx(messageHook); messageHook = nullptr;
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
    // GUI retrieval only queues an interpreter callback. Native SDK work is
    // performed later, from a separate dispatch step on the SDK thread.
    const auto token = L"Local\\TDCH-bootstrap-check-" + std::to_wstring(GetCurrentProcessId());
    HANDLE mapping = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(tdch::LaunchStatus), token.c_str());
    check(mapping != nullptr, "owned bootstrap fixture mapping created");
    auto status = static_cast<tdch::LaunchStatus*>(MapViewOfFile(mapping, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(tdch::LaunchStatus)));
    check(status != nullptr, "bootstrap mapping is writable");
    *status = {};
    status->version = tdch::protocolVersion; status->processId = GetCurrentProcessId(); status->guiThreadId = GetCurrentThreadId();
    SetEnvironmentVariableW(L"TDCH_LAUNCH_TOKEN", token.c_str());
    check(tdch::StarterStatus{}.value != nullptr, "starter accepts its current PID");
    ++status->processId;
    check(tdch::StarterStatus{}.value == nullptr, "starter rejects inherited token from another PID");
    status->processId = GetCurrentProcessId();
    ++status->version;
    check(tdch::StarterStatus{}.value == nullptr, "starter rejects a mismatched protocol");
    status->version = tdch::protocolVersion;
    SetEnvironmentVariableW(L"TDCH_TEST_ROOT", fixture.c_str());
    bootstrapRuntime = {module, +[]() { return 1; }, +[]() { return 0; }, +[](int) {},
        +[](const char* source) {
            ++audit::scriptCalls; audit::source = source;
            audit::menuModulePublished = audit::sdkResourcesReady;
            return 0;
        },
        +[](tdch::ScriptRuntime::Callback callback, void*) { ++audit::queueCalls; audit::queuedCallback = callback; return audit::queueResult; }};
    MSG bootstrapMessage{}; bootstrapMessage.message = WM_NULL;
    bootstrapQueued = false; nextInitializationAttempt = 0; nativeCount = 0;
    audit::initializationResult = 0; audit::pendingInitialization = true; audit::queueResult = -1;
    TDCH_LaunchHook(0, PM_REMOVE, reinterpret_cast<LPARAM>(&bootstrapMessage));
    check(status->state == 0 && !bootstrapQueued && audit::initializationCalls == 0 && audit::queueCalls == 1,
          "full interpreter queue leaves GUI bootstrap pending without SDK calls");
    TDCH_LaunchHook(0, PM_REMOVE, reinterpret_cast<LPARAM>(&bootstrapMessage));
    check(audit::queueCalls == 1, "early GUI heartbeats do not repeat queue attempts");
    nextInitializationAttempt = 0; audit::queueResult = 0;
    TDCH_LaunchHook(0, PM_REMOVE, reinterpret_cast<LPARAM>(&bootstrapMessage));
    check(bootstrapQueued && audit::queueCalls == 2 && audit::scriptCalls == 0 && audit::initializationCalls == 0,
          "GUI only queues bootstrap and never executes Python or native SDK work");
    check(audit::queuedCallback && audit::queuedCallback(nullptr) == 0 && !bootstrapQueued &&
          status->state == 0 && audit::scriptCalls == 0, "a project starting before td import can retry");
    audit::sdkImported = true; nextInitializationAttempt = 0;
    TDCH_LaunchHook(0, PM_REMOVE, reinterpret_cast<LPARAM>(&bootstrapMessage));
    check(bootstrapQueued && audit::queueCalls == 3, "GUI requeues after the SDK becomes available");
    check(audit::queuedCallback && audit::queuedCallback(nullptr) == 0 && audit::scriptCalls == 1 &&
          !bootstrapQueued && status->state == 0, "imported SDK without TDResources can retry");
    audit::sdkResourcesReady = true; nextInitializationAttempt = 0;
    TDCH_LaunchHook(0, PM_REMOVE, reinterpret_cast<LPARAM>(&bootstrapMessage));
    check(audit::queuedCallback && audit::queuedCallback(nullptr) == 0 && audit::scriptCalls == 2 && bootstrapQueued,
          "interpreter callback schedules private SDK module");
    check(TDCH_SdkInitialize() == 0 && status->state == 0 && audit::initializationCalls == 1,
          "SDK readiness can defer without installing native callbacks early");
    audit::initializationResult = 11; audit::pendingInitialization = false;
    check(TDCH_SdkInitialize() == 11 && status->state == 1 && audit::initializationCalls == 2 &&
          status->error == ERROR_SUCCESS && !status->message[0], "SDK frame attaches once and clears pending error");
    check(TDCH_SdkInitialize() == 11 && audit::initializationCalls == 2, "ready SDK initialization is idempotent");
    nativeCount = 0; status->state = 0; audit::initializationResult = 0;
    check(TDCH_SdkInitialize() == -1 && status->state == -1 && audit::initializationCalls == 3,
          "incompatible native ABI fails without retry");
    check(TDCH_SdkInitialize() == -1 && audit::initializationCalls == 3, "permanent SDK failure is not retried");
    // Model the early splash thread disappearing: an editor HWND can belong
    // to another GUI thread. All fixture HWNDs stay hidden on the user's desktop.
    std::atomic<HWND> secondaryWindow{};
    std::atomic<DWORD> secondaryThread{};
    std::thread secondary([&] {
        HWND owned = CreateWindowW(L"STATIC", L"Owned secondary GUI fixture", WS_OVERLAPPEDWINDOW,
            0, 0, 300, 100, nullptr, nullptr, module, nullptr);
        secondaryThread = GetCurrentThreadId(); secondaryWindow = owned;
        MSG message{};
        while (GetMessageW(&message, nullptr, 0, 0) > 0) { TranslateMessage(&message); DispatchMessageW(&message); }
        if (owned) DestroyWindow(owned);
    });
    wait([&] { return secondaryWindow.load() != nullptr; }, "secondary GUI owns a hidden window");
    host = secondaryWindow.load(); status->state = 0; audit::initializationResult = 11;
    check(TDCH_SdkInitialize() == 11 && uiThread == secondaryThread && sdkThread == GetCurrentThreadId() &&
          status->guiThreadId == secondaryThread, "SDK startup retargets input away from early window thread");
    TDCH_MenuReady(1);
    const int beforeLanguage = audit::language;
    const bool beforeRequest = chinese;
    check(TDCH_MenuActivate(1) != 0, "SDK action posts to the separate live GUI queue");
    wait([&] { return chinese != beforeRequest; }, "GUI queue receives the actual language request");
    check(audit::language == beforeLanguage, "GUI retrieval does not call native SDK refresh");
    settleLanguage();
    check(audit::language == int(chinese.load()) && audit::languageThread == GetCurrentThreadId() &&
          audit::languageThread != secondaryThread, "only SDK poll applies display changes on the SDK thread");
    const int callsBeforeBurst = audit::languageCalls;
    const bool requestBeforeBurst = chinese;
    bool posted = true;
    for (int i = 0; i < 100; ++i) posted &= PostMessageW(secondaryWindow, toggleMessage, 2, 0) != FALSE;
    check(posted && PostMessageW(secondaryWindow, WM_CLOSE, 0, 0), "burst and terminal close are queued on owned GUI only");
    wait([&] { return !IsWindow(secondaryWindow); }, "terminal close fences all earlier queued language commands");
    check(chinese == requestBeforeBurst && audit::languageCalls == callsBeforeBurst, "GUI burst preserves final request without SDK calls");
    settleLanguage();
    check(audit::languageCalls == callsBeforeBurst, "an even burst returning to the active language performs no native refresh");
    if (messageHook) { UnhookWindowsHookEx(messageHook); messageHook = nullptr; }
    PostThreadMessageW(secondaryThread, WM_QUIT, 0, 0); secondary.join();
    host = window; uiThread = GetCurrentThreadId();
    audit::enabledCallback = +[](int value) {
        audit::enabledCallback = nullptr;
        setLanguage(value == 0); TDCH_PollControls();
    };
    languageSchedule = {}; setLanguage(!chinese); TDCH_PollControls();
    check(languagePending && audit::language != int(chinese.load()), "reentrant refresh keeps a new request for the next SDK poll");
    settleLanguage();
    check(!languagePending && audit::language == int(chinese.load()), "next SDK poll applies the reentrant request");
    audit::language = !chinese;
    const int beforeExternalRequest = audit::languageCalls;
    setLanguage(!chinese); settleLanguage();
    check(audit::languageCalls == beforeExternalRequest, "matching an externally selected language skips native refresh");
    check(controlledLanguage == chinese, "externally selected language still updates the persisted control state");
    wait([&] { return !languagePreference.pending(); }, "background preference writes finish before fixture cleanup");
    // The worker stops after scheduling Python, but the SDK frame may still
    // be waiting for its editor. Use the same wall-clock deadline for it.
    pluginMode = true;
    pluginDeadline = GetTickCount64();
    nativeCount = 0;
    messageHook = SetWindowsHookExW(WH_GETMESSAGE, controlMessages, nullptr, GetCurrentThreadId());
    check(messageHook && TDCH_SdkInitialize() == -1 && pluginStatus.state == -1 &&
          pluginStatus.error == ERROR_TIMEOUT, "scheduled plugin initialization stops after the startup deadline");
    UnhookWindowsHookEx(messageHook); messageHook = nullptr;
    SetEnvironmentVariableW(L"TDCH_LAUNCH_TOKEN", nullptr); SetEnvironmentVariableW(L"TDCH_TEST_ROOT", nullptr);
    UnmapViewOfFile(status); CloseHandle(mapping);
    DestroyWindow(window);
    std::cout << audit::checks << " menu/shortcut checks passed; owned hidden windows; no OS input; external URLs intercepted\n";
}
