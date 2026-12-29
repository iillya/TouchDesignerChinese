#include "launch_protocol.h"
#include "menu_control_source.h"
#include "hotkey_dialog.h"
#include "script_runtime.h"
#include "language_switch.h"
#include "plugin_api.h"
#include "../version.h"
#include <filesystem>
#include <atomic>
#include <string>
#include <string_view>
#include <vector>
#include <cmath>
#include <shellapi.h>

extern "C" int TDCH_Initialize(const wchar_t*, const wchar_t*);
extern "C" int TDCH_InitializationPending();
extern "C" const wchar_t* TDCH_Error();
extern "C" void TDCH_SetEnabled(int);
extern "C" int TDCH_Enabled();
extern "C" void TDCH_RefreshWindowCaptions();
extern "C" int TDCH_RunMenuSource(const char*);

namespace {
std::atomic<HHOOK> messageHook{nullptr};
HMODULE module{};
std::atomic<HWND> host{nullptr};
std::atomic<bool> chinese{true};
std::atomic<bool> controlsReady{false};
std::atomic<bool> layoutResult{false};
ULONGLONG nextInitializationAttempt{};
std::atomic<DWORD> uiThread{0};
std::atomic<DWORD> sdkThread{0};
std::atomic<int> nativeCount{0};
std::atomic<bool> languagePending{false};
std::atomic<ULONGLONG> languageRequestedAt{0};
tdch::LanguageSwitchSchedule languageSchedule;
bool controlledLanguage{true};
tdch::ScriptRuntime bootstrapRuntime;
tdch::LaunchStatus pluginStatus{};
std::atomic<bool> bootstrapQueued{false};
std::atomic<bool> pluginMode{false}, pluginScheduled{false}, pluginClaimed{false};
std::atomic<int> pluginPassive{0};
HANDLE pluginInstance{}; // Pinned module/process lifetime; never unload live hooks.
constexpr ULONGLONG pluginStartupTimeout = 120000;
ULONGLONG pluginDeadline{};
thread_local std::array<bool, 256> consumedKeys{};
std::atomic<UINT> toggleKey{tdch::hotkey::defaultKey};
tdch::HotkeyDialogThread hotkeyDialog;
UINT toggleMessage{}, settingsMessage{}, captionMessage{};
std::filesystem::path preference, hotkeyPreference;
bool saveDisplayPreference(bool value) {
    return preference.empty() || WritePrivateProfileStringW(L"Display", L"Chinese", value ? L"1" : L"0", preference.c_str()) != FALSE;
}
tdch::LanguagePreferenceQueue languagePreference(saveDisplayPreference);
constexpr const wchar_t* languageCaption = L"中/英";
constexpr const wchar_t* authorCaption = L"Bilibili 神说要凑数汉化";
constexpr const wchar_t* authorUrl = L"https://space.bilibili.com/281243426?spm_id_from=333.1007.0.0";

struct HostCandidate { HWND window{}; int64_t area{}; };
BOOL CALLBACK findHost(HWND window, LPARAM context) {
    DWORD process{};
    GetWindowThreadProcessId(window, &process);
    if (process != GetCurrentProcessId()) return TRUE;
    wchar_t classname[128]{};
    GetClassNameW(window, classname, 128);
    if (IsWindowVisible(window) && GetWindow(window, GW_OWNER) == nullptr &&
        (GetWindowLongPtrW(window, GWL_STYLE) & WS_SYSMENU) &&
        std::wstring_view(classname).find(L"Touch") != std::wstring_view::npos) {
        RECT client{};
        if (GetClientRect(window, &client)) {
            const int64_t area = static_cast<int64_t>(client.right) * client.bottom;
            auto& candidate = *reinterpret_cast<HostCandidate*>(context);
            if (area > candidate.area) candidate = {window, area};
        }
    }
    return TRUE;
}
HWND detectHost() {
    HostCandidate candidate;
    EnumWindows(findHost, reinterpret_cast<LPARAM>(&candidate));
    return candidate.window;
}
void setLanguage(bool value) {
    chinese = value;
    languageRequestedAt = GetTickCount64();
    languagePending = true;
}
void publishLanguage(bool value, bool repaint) {
    const bool changed = controlledLanguage != value;
    controlledLanguage = value;
    if (changed && !preference.empty()) languagePreference.request(value, GetTickCount64());
    const HWND window = host;
    if ((changed || repaint) && window && captionMessage) PostMessageW(window, captionMessage, 0, 0);
}
bool controlThread() { const DWORD current = GetCurrentThreadId(); return current == uiThread || current == sdkThread; }
bool saveHotkey(UINT key, std::wstring& error) {
    if (!tdch::hotkey::save(hotkeyPreference, key, error)) return false;
    toggleKey = key;
    return true;
}
bool activateMenu(int action) {
    if (!controlThread() || !controlsReady) return false;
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
        } else if (msg->message == toggleMessage && toggleMessage) {
            setLanguage(msg->wParam == 2 ? !chinese : msg->wParam != 0);
            msg->message = WM_NULL;
        } else if (msg->message == captionMessage && captionMessage) {
            if (!IsWindow(host)) host = detectHost();
            TDCH_RefreshWindowCaptions();
            msg->message = WM_NULL;
        } else {
            const bool modified = (GetKeyState(VK_SHIFT) & 0x8000) || (GetKeyState(VK_CONTROL) & 0x8000) ||
                (GetKeyState(VK_MENU) & 0x8000) || (GetKeyState(VK_LWIN) & 0x8000) || (GetKeyState(VK_RWIN) & 0x8000);
            const UINT key = static_cast<UINT>(msg->wParam);
            const bool down = msg->message == WM_KEYDOWN || msg->message == WM_SYSKEYDOWN;
            const bool up = msg->message == WM_KEYUP || msg->message == WM_SYSKEYUP;
            const bool repeat = (msg->lParam & (1LL << 30)) != 0;
            if (up && key < consumedKeys.size() && consumedKeys[key]) {
                consumedKeys[key] = false;
                msg->message = WM_NULL;
            } else if (down && key < consumedKeys.size() &&
                       (repeat ? consumedKeys[key] :
                        (controlsReady && !hotkeyDialog.active() && key == toggleKey && !modified))) {
                // A repeat belongs to the original press even if the modifier
                // or active shortcut changed while the key was held down.
                if (!repeat) setLanguage(!chinese);
                consumedKeys[key] = true;
                msg->message = WM_NULL;
            } else if (down && !repeat && key < consumedKeys.size()) {
                // The new press is going to the host. Drop a stale capture
                // if its previous release was delivered to a different app.
                consumedKeys[key] = false;
            }
        }
    }
    return CallNextHookEx(messageHook, code, wparam, lparam);
}
bool installControls() {
    if (messageHook) return true;
    uiThread = GetCurrentThreadId();
    toggleMessage = RegisterWindowMessageW(L"TouchDesignerChinese.DisplayLanguage.v1");
    settingsMessage = RegisterWindowMessageW(L"TouchDesignerChinese.HotkeySettings.v1");
    captionMessage = RegisterWindowMessageW(L"TouchDesignerChinese.CaptionRefresh.v1");
    if (!toggleMessage || !settingsMessage || !captionMessage) return false;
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
    if (HWND window = detectHost()) host = window;
    return true;
}
struct BootstrapStatus {
    tdch::StarterStatus starter{FILE_MAP_READ | FILE_MAP_WRITE};
    tdch::LaunchStatus* value = pluginMode ? &pluginStatus : starter.value;
    void fail(const wchar_t* message, DWORD error) {
        if (!value) return;
        value->error = error; wcsncpy_s(value->message, message, _TRUNCATE);
        InterlockedExchange(&value->state, -1);
    }
};
int __cdecl bootstrapOnInterpreter(void*) try {
    BootstrapStatus status;
    if (!status.value || InterlockedCompareExchange(&status.value->state, 0, 0) != 0) return 0;
    // A project opened from Explorer can start Python before the host publishes
    // its SDK. Let the pending callback return so startup can finish importing it.
    if (!bootstrapRuntime.imported("td")) {
        bootstrapQueued = false;
        return 0;
    }
    if (pluginMode) {
        if (!installControls()) { status.fail(L"Plugin input controls could not be installed", GetLastError()); return 0; }
        status.value->guiThreadId = uiThread;
    }
    const auto source = tdch::menuBootstrap(reinterpret_cast<uintptr_t>(module));
    if (!bootstrapRuntime.execute(source.c_str())) {
        status.fail(L"SDK bootstrap could not be scheduled", ERROR_INVALID_DATA);
    } else if (!bootstrapRuntime.imported("_touchdesigner_chinese_menu")) {
        // The SDK module can be imported before TDResources exists. The script
        // only publishes its module after it has scheduled the first SDK frame.
        bootstrapQueued = false;
        return 0;
    }
    if (pluginMode) pluginScheduled = true;
    return 0; // Never propagate a pending-call exception into the user's script.
} catch (...) {
    BootstrapStatus status;
    status.fail(L"SDK bootstrap could not be prepared", ERROR_NOT_ENOUGH_MEMORY);
    return 0;
}
unsigned __stdcall waitForPluginRuntime(void*) try {
    while (GetTickCount64() < pluginDeadline && InterlockedCompareExchange(&pluginStatus.state, 0, 0) == 0) {
        if (pluginScheduled) return 0;
        if (!bootstrapQueued && detectHost() && bootstrapRuntime.resolve()) {
            bootstrapQueued = true;
            if (!bootstrapRuntime.enqueue(bootstrapOnInterpreter)) bootstrapQueued = false;
        }
        Sleep(100);
    }
    if (!pluginScheduled && InterlockedCompareExchange(&pluginStatus.state, 0, 0) == 0) {
        BootstrapStatus status;
        status.fail(L"Plugin could not reach the host SDK within 120 seconds", ERROR_TIMEOUT);
    }
    return 0;
} catch (...) {
    BootstrapStatus status;
    status.fail(L"Plugin startup failed without attaching display interfaces", ERROR_NOT_ENOUGH_MEMORY);
    return 1;
}
}

extern "C" __declspec(dllexport) int TDCH_PluginState() {
    if (pluginPassive) return pluginPassive;
    return pluginMode ? static_cast<int>(InterlockedCompareExchange(&pluginStatus.state, 0, 0)) : -2;
}
extern "C" __declspec(dllexport) const wchar_t* TDCH_PluginError() {
    if (pluginPassive < 0) return L"Plugin startup could not be initialized";
    return TDCH_PluginState() < 0 && pluginMode ? pluginStatus.message : L"";
}
extern "C" void TDCH_PluginStart() try {
    if (pluginClaimed.exchange(true)) return;
    if (GetEnvironmentVariableW(L"TDCH_LAUNCH_TOKEN", nullptr, 0)) {
        tdch::StarterStatus starter;
        if (starter.value) { pluginPassive = 2; return; }
        // project.load starts another process and can inherit its predecessor's
        // token. Only a validated mapping for this PID means a starter is active.
        if (!SetEnvironmentVariableW(L"TDCH_LAUNCH_TOKEN", nullptr)) { pluginPassive = -2; return; }
    }
    if (tdch::pluginDisabled()) { pluginPassive = 3; return; }
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
            reinterpret_cast<LPCWSTR>(&TDCH_PluginStart), &module)) { pluginPassive = -2; return; }
    const auto name = L"Local\\TouchDesignerChinese.Plugin." + std::to_wstring(GetCurrentProcessId());
    pluginInstance = CreateMutexW(nullptr, FALSE, name.c_str());
    if (!pluginInstance) { pluginPassive = -2; return; }
    if (GetLastError() == ERROR_ALREADY_EXISTS) { CloseHandle(pluginInstance); pluginInstance = nullptr; pluginPassive = 4; return; }
    pluginStatus.version = tdch::protocolVersion;
    pluginStatus.processId = GetCurrentProcessId();
    pluginDeadline = GetTickCount64() + pluginStartupTimeout;
    pluginMode = true;
    const uintptr_t thread = _beginthreadex(nullptr, 0, waitForPluginRuntime, nullptr, 0, nullptr);
    if (!thread) { BootstrapStatus status; status.fail(L"Plugin startup worker could not be created", ERROR_NOT_ENOUGH_MEMORY); }
    else CloseHandle(reinterpret_cast<HANDLE>(thread));
} catch (...) {
    pluginPassive = -2;
}

extern "C" __declspec(dllexport) DWORD TDCH_UiThread() { return uiThread; }
extern "C" __declspec(dllexport) DWORD TDCH_SdkThread() { return sdkThread; }
extern "C" __declspec(dllexport) int TDCH_ControlsReady() { return controlsReady && messageHook; }
extern "C" __declspec(dllexport) int TDCH_Language() { return chinese; }
extern "C" __declspec(dllexport) UINT TDCH_Hotkey() { return toggleKey; }
extern "C" __declspec(dllexport) HWND TDCH_HotkeyDialog() { return hotkeyDialog.window(); }
extern "C" __declspec(dllexport) HWND TDCH_CommandWindow() { return host; }
extern "C" __declspec(dllexport) void TDCH_MenuReady(int ready) {
    if (controlThread()) controlsReady = ready != 0;
}
extern "C" __declspec(dllexport) int TDCH_MenuActivate(int action) { return activateMenu(action); }
extern "C" __declspec(dllexport) int TDCH_MenuActive() {
    if (!controlThread()) return 0;
    if (!IsWindow(host)) {
        if (GetCurrentThreadId() == uiThread) host = detectHost();
        else if (captionMessage) PostThreadMessageW(uiThread, captionMessage, 0, 0);
    }
    return host && GetForegroundWindow() == host;
}
extern "C" __declspec(dllexport) int TDCH_MenuWidth(int action, double points) {
    if (!controlThread()) return 0;
    const UINT dpi = host ? GetDpiForWindow(host) : 96;
    return menuWidth(action, points, dpi);
}
extern "C" __declspec(dllexport) void TDCH_MenuLayoutResult(int fits) {
    if (controlThread()) layoutResult = fits != 0;
}
extern "C" __declspec(dllexport) int TDCH_VerifyControlLayout() {
    if (!controlThread() || !controlsReady || (sdkThread && GetCurrentThreadId() != sdkThread)) return 0;
    layoutResult = false;
    constexpr char verify[] = "__import__('sys').modules['_touchdesigner_chinese_menu'].report_layout()";
    return TDCH_RunMenuSource(verify) && layoutResult;
}

extern "C" __declspec(dllexport) int TDCH_SdkInitialize() try {
    const DWORD current = GetCurrentThreadId();
    if (sdkThread && current != sdkThread) return -1;
    if (nativeCount) return nativeCount;
    BootstrapStatus status;
    if (!status.value || InterlockedCompareExchange(&status.value->state, 0, 0) != 0 || !messageHook) return -1;
    if (pluginMode && GetTickCount64() >= pluginDeadline) {
        status.fail(L"Plugin could not finish SDK initialization within 120 seconds", ERROR_TIMEOUT);
        return -1;
    }
    sdkThread = current;
    // Startup can expose a splash HWND on a short-lived thread. Select the
    // real editor only after entering its SDK frame and retarget input there.
    HWND window = detectHost();
    if (!window && IsWindow(host)) window = host;
    const DWORD windowsThread = window ? GetWindowThreadProcessId(window, nullptr) : 0;
    if (!windowsThread) return 0;
    if (windowsThread != uiThread) {
        HHOOK replacement = SetWindowsHookExW(WH_GETMESSAGE, controlMessages, nullptr, windowsThread);
        if (!replacement) return 0;
        HHOOK previous = messageHook.exchange(replacement);
        if (previous) UnhookWindowsHookEx(previous);
        uiThread = windowsThread;
    }
    host = window;
    std::vector<wchar_t> filename(32768);
    const DWORD length = GetModuleFileNameW(module, filename.data(), 32768);
    if (!length || length >= 32768) {
        status.fail(L"Shared localization core path could not be read", GetLastError());
        return -1;
    }
    const auto directory = std::filesystem::path(filename.data()).parent_path();
    const int count = TDCH_Initialize((directory / L"translations/dictionary_zh.json").c_str(),
                                     (directory / L"compatibility/native-ui-v1.sig").c_str());
    if (!count) {
        if (TDCH_InitializationPending()) {
            status.value->error = ERROR_NOT_READY;
            wcsncpy_s(status.value->message, TDCH_Error(), _TRUNCATE);
            return 0;
        }
        status.fail(TDCH_Error(), ERROR_INVALID_DATA);
        return -1;
    }
    nativeCount = count;
    TDCH_SetEnabled(chinese);
    languageSchedule = {};
    controlledLanguage = chinese;
    languagePending = false;
    status.value->slots = static_cast<DWORD>(count);
    status.value->guiThreadId = uiThread;
    status.value->error = ERROR_SUCCESS; status.value->message[0] = L'\0';
    InterlockedExchange(&status.value->state, 1);
    return count;
} catch (const std::bad_alloc&) {
    BootstrapStatus status;
    status.fail(L"SDK initialization ran out of memory", ERROR_NOT_ENOUGH_MEMORY);
    return -1;
} catch (...) {
    BootstrapStatus status;
    status.fail(L"SDK initialization failed", ERROR_INVALID_DATA);
    return -1;
}
extern "C" __declspec(dllexport) void TDCH_PollControls() {
    thread_local bool applying{};
    if (GetCurrentThreadId() != sdkThread || !nativeCount || applying) return;
    const auto now = GetTickCount64();
    languagePreference.retry(now);
    if (!languagePending.exchange(false)) return;
    const bool value = chinese;
    // Even bursts that return to the active language need no refresh or write.
    if ((TDCH_Enabled() != 0) == value) { publishLanguage(value, false); return; }
    if (!languageSchedule.due(now, languageRequestedAt)) { languagePending = true; return; }
    struct ApplyScope { bool& value; explicit ApplyScope(bool& flag) : value(flag) { value = true; } ~ApplyScope() { value = false; } } scope(applying);
    TDCH_SetEnabled(value);
    languageSchedule.complete(GetTickCount64());
    publishLanguage(value, true);
}

extern "C" __declspec(dllexport) LRESULT CALLBACK TDCH_LaunchHook(int code, WPARAM wparam, LPARAM lparam) try {
    const ULONGLONG now = GetTickCount64();
    if (code >= 0 && wparam == PM_REMOVE && !bootstrapQueued && now >= nextInitializationAttempt) {
        BootstrapStatus status;
        if (status.value && status.value->guiThreadId == GetCurrentThreadId() &&
            InterlockedCompareExchange(&status.value->state, 0, 0) == 0) {
            // Also throttle a retry requested by the interpreter callback.
            nextInitializationAttempt = now + 250;
            if (!module && !GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                    reinterpret_cast<LPCWSTR>(&TDCH_LaunchHook), &module)) {
                status.fail(L"Callback module lifetime could not be secured", GetLastError());
            } else if (!installControls()) {
                status.fail(L"Windows input controls could not be installed", GetLastError());
            } else if (bootstrapRuntime.resolve()) {
                bootstrapQueued = true; // Publish before another thread can run the callback.
                if (!bootstrapRuntime.enqueue(bootstrapOnInterpreter)) {
                    bootstrapQueued = false;
                    status.value->error = ERROR_NOT_READY;
                    wcscpy_s(status.value->message, L"Interpreter callback queue is busy");
                }
            } else {
                status.value->error = ERROR_NOT_READY;
                wcscpy_s(status.value->message, L"Host script runtime is unavailable or ambiguous");
            }
        }
    }
    return CallNextHookEx(nullptr, code, wparam, lparam);
} catch (...) {
    BootstrapStatus status;
    status.fail(L"Launcher bootstrap could not be prepared", ERROR_NOT_ENOUGH_MEMORY);
    return CallNextHookEx(nullptr, code, wparam, lparam);
}

extern "C" __declspec(dllexport) const tdch::PluginApi* TDCH_GetPluginApi(unsigned abi) {
    static const tdch::PluginApi api{sizeof(tdch::PluginApi), tdch::pluginApiVersion, TDCH_VERSION,
        TDCH_PluginStart, TDCH_PluginState, TDCH_PluginError,
        TDCH_ControlsReady, TDCH_Language, TDCH_SdkThread};
    return abi == tdch::pluginApiVersion ? &api : nullptr;
}
