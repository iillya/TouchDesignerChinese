// The official Custom DAT loader is an entry point, not an initialization
// thread. Global display attachment is deferred to the host's own SDK frame.
#pragma warning(push, 0) // Official SDK default virtual methods have unused parameters.
#include "DAT_CPlusPlusBase.h"
#pragma warning(pop)
#include "../version.h"
#include "plugin_api.h"
#include "launch_protocol.h"
#include <cstring>
#include <cwchar>
#include <mutex>
#include <atomic>
#include <string>
// The adapter uses only the common-v1 contract. Requesting common-v3 from
// newer headers made 2025.32460 reject the API before opType was filled in.
// Compile against the oldest supported official SDK; newer hosts accept it.
static_assert(TD::OP_CommonAPIVersion == 1, "Build the adapter with the TouchDesigner 2025.32460 SDK");
namespace {
std::once_flag started;
std::atomic<const tdch::PluginApi*> core{};
std::atomic<int> localState{};
std::atomic<const wchar_t*> localError{L""};
std::atomic<const wchar_t*> registrationError{};
void registrationFailure(const wchar_t* message) noexcept {
    registrationError = message;
    OutputDebugStringW(message);
    // API rejection happens before the core and its usual diagnostics exist.
    // Keep the SDK failure separate from a malformed Custom OP name. Never
    // write fields of an unsupported SDK structure merely to satisfy its UI.
    try {
        std::wstring directory(32768, L'\0');
        DWORD length = GetEnvironmentVariableW(L"TDCH_TEST_ROOT", directory.data(),
                                              static_cast<DWORD>(directory.size()));
        if (!length) {
            length = GetEnvironmentVariableW(L"LOCALAPPDATA", directory.data(),
                                             static_cast<DWORD>(directory.size()));
            if (!length || length >= directory.size()) return;
            directory.resize(length);
            directory += L"\\TouchDesignerChinese";
            if (!CreateDirectoryW(directory.c_str(), nullptr) && GetLastError() != ERROR_ALREADY_EXISTS) return;
        } else {
            if (length >= directory.size()) return;
            directory.resize(length);
        }
        std::wstring executable(32768, L'\0');
        const DWORD executableLength = GetModuleFileNameW(nullptr, executable.data(),
            static_cast<DWORD>(executable.size()));
        if (!executableLength || executableLength >= executable.size()) return;
        executable.resize(executableLength);
        SYSTEMTIME time{};
        GetSystemTime(&time);
        wchar_t header[160]{};
        swprintf_s(header, L"%04u-%02u-%02uT%02u:%02u:%02uZ pid=%lu requestedSDK=%u\r\n",
                   static_cast<unsigned>(time.wYear), static_cast<unsigned>(time.wMonth),
                   static_cast<unsigned>(time.wDay), static_cast<unsigned>(time.wHour),
                   static_cast<unsigned>(time.wMinute), static_cast<unsigned>(time.wSecond),
                   GetCurrentProcessId(), static_cast<unsigned>(TD::DATCPlusPlusAPIVersion));
        std::wstring report = std::wstring(header) + message + L"\r\nHost: " + executable + L"\r\n";
        const int bytes = WideCharToMultiByte(CP_UTF8, 0, report.data(),
            static_cast<int>(report.size()), nullptr, 0, nullptr, nullptr);
        if (bytes <= 0) return;
        std::string utf8(static_cast<size_t>(bytes), '\0');
        WideCharToMultiByte(CP_UTF8, 0, report.data(), static_cast<int>(report.size()),
                            utf8.data(), bytes, nullptr, nullptr);
        HANDLE file = CreateFileW((directory + L"\\plugin-registration-error.log").c_str(),
            GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (file != INVALID_HANDLE_VALUE) {
            DWORD written{};
            WriteFile(file, utf8.data(), static_cast<DWORD>(utf8.size()), &written, nullptr);
            CloseHandle(file);
        }
    } catch (...) { /* Diagnostics must not throw across the SDK callback. */ }
}
void start() {
    if (tdch::StarterStatus{}.value) { localState = 2; return; }
    if (tdch::pluginDisabled()) { localState = 3; return; }
    localState = -1;
    localError = L"Shared TDChinese.dll core is missing, incompatible or could not be loaded";
    HMODULE adapter{};
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
            reinterpret_cast<LPCWSTR>(&start), &adapter)) return;
    std::wstring path(32768, L'\0');
    const DWORD length = GetModuleFileNameW(adapter, path.data(), static_cast<DWORD>(path.size()));
    if (!length || length >= path.size()) return;
    path.resize(length);
    const auto slash = path.find_last_of(L"\\/");
    if (slash == path.npos) return;
    path.resize(slash + 1); path += L"TDChinese.dll";
    HMODULE library = LoadLibraryExW(path.c_str(), nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!library) return;
    auto get = reinterpret_cast<tdch::GetPluginApi>(GetProcAddress(library, "TDCH_GetPluginApi"));
    auto api = get ? get(tdch::pluginApiVersion) : nullptr;
    if (!api || api->size != sizeof(tdch::PluginApi) || api->abi != tdch::pluginApiVersion ||
        !api->version || std::strcmp(api->version, TDCH_VERSION) || !api->start || !api->state ||
        !api->error || !api->controlsReady || !api->language || !api->sdkThread) {
        FreeLibrary(library); return;
    }
    // Keep this reference for the process lifetime, including refused starts.
    // Neither delivery supports unloading a core with live display hooks.
    api->start();
    core = api;
}
}
extern "C" __declspec(dllexport) int TDCH_PluginState() { if (registrationError.load()) return -4; auto api = core.load(); return api ? api->state() : localState.load(); }
extern "C" __declspec(dllexport) const wchar_t* TDCH_PluginError() { if (auto error = registrationError.load()) return error; auto api = core.load(); return api ? api->error() : localError.load(); }
extern "C" __declspec(dllexport) int TDCH_ControlsReady() { auto api = core.load(); return api ? api->controlsReady() : 0; }
namespace {
class ChineseStatus final : public TD::DAT_CPlusPlusBase {
    static std::string error() {
        const auto* message = TDCH_PluginError();
        const int count = WideCharToMultiByte(CP_UTF8, 0, message, -1, nullptr, 0, nullptr, nullptr);
        if (count <= 1) return {};
        std::string result(static_cast<size_t>(count), '\0');
        WideCharToMultiByte(CP_UTF8, 0, message, -1, result.data(), count, nullptr, nullptr);
        result.resize(result.size() - 1);
        return result;
    }
    void getWarningString(TD::OP_String* warning, void*) override { warning->setString(error().c_str()); }
    void execute(TD::DAT_Output* output, const TD::OP_Inputs*, void*) override {
        output->setOutputDataType(TD::DAT_OutDataType::Table);
        output->setTableSize(7, 2);
        const std::string state = std::to_string(TDCH_PluginState());
        auto api = core.load();
        const std::string thread = std::to_string(api ? api->sdkThread() : 0);
        const auto problem = error();
        const char* rows[][2] = {{"version", TDCH_VERSION}, {"entry", "Custom DAT startup"},
            {"state", state.c_str()}, {"controls", TDCH_ControlsReady() ? "ready" : "inactive"},
            {"language", api && api->language() ? "Chinese" : "English"}, {"sdk_thread", thread.c_str()}, {"error", problem.c_str()}};
        for (int row = 0; row < 7; ++row)
            for (int column = 0; column < 2; ++column) output->setCellString(row, column, rows[row][column]);
    }
};
}
extern "C" __declspec(dllexport) void FillDATPluginInfo(TD::DAT_PluginInfo* info) {
    if (!info) {
        registrationFailure(L"TouchDesigner supplied no Custom DAT plugin information.");
        return;
    }
    if (!info->setAPIVersion(TD::DATCPlusPlusAPIVersion)) {
        registrationFailure(L"TouchDesigner rejected the plugin SDK API. "
            L"This is an SDK compatibility failure, not an invalid operator name. "
            L"Use a TouchDesigner 2025 host supporting the common-v1 / DAT-v4 SDK.");
        return;
    }
    if (!info->customOPInfo.opType || !info->customOPInfo.opLabel ||
        !info->customOPInfo.opIcon || !info->customOPInfo.authorName) {
        registrationFailure(L"TouchDesigner supplied incomplete Custom DAT registration strings.");
        return;
    }
    try {
        info->customOPInfo.opType->setString("Tdchinese");
        info->customOPInfo.opLabel->setString("Chinese UI Status");
        info->customOPInfo.opIcon->setString("ZH");
        info->customOPInfo.authorName->setString("Bilibili 神说要凑数汉化");
        info->customOPInfo.minInputs = info->customOPInfo.maxInputs = 0;
        registrationError = nullptr;
    } catch (...) {
        registrationFailure(L"TouchDesigner Custom DAT registration metadata could not be filled.");
        return;
    }
    try { std::call_once(started, start); }
    catch (...) { localState = -1; localError = L"Shared localization core startup failed"; }
}
extern "C" __declspec(dllexport) TD::DAT_CPlusPlusBase* CreateDATInstance(const TD::OP_NodeInfo*) {
    return new ChineseStatus;
}
extern "C" __declspec(dllexport) void DestroyDATInstance(TD::DAT_CPlusPlusBase* instance) { delete instance; }
