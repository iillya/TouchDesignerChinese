// Exercise the real exported callback using the installed official SDK ABI.
#pragma warning(push, 0)
#include "DAT_CPlusPlusBase.h"
#pragma warning(pop)
#include <windows.h>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <fstream>
#include <filesystem>
#include <string>

namespace {
struct String final : TD::OP_String {
    std::string value;
    void setString(const char* text) override { value = text; }
};
// The host owns this binary argument, including the private API range. A wire
// image avoids modifying the SDK's const/private fields in a C++ SDK object.
struct HostInfo {
    int32_t apiVersion{};
    int32_t reserved[100]{};
    TD::OP_CustomOPInfo customOPInfo{};
    int32_t reserved2[18]{};
    int32_t minimum{}, maximum{};
};
static_assert(sizeof(HostInfo) == sizeof(TD::DAT_PluginInfo));
static_assert(offsetof(HostInfo, customOPInfo) == offsetof(TD::DAT_PluginInfo, customOPInfo));
static_assert(offsetof(HostInfo, minimum) == 408 + sizeof(TD::OP_CustomOPInfo) + 18 * 4);
int checks{};
void check(bool ok, const char* reason) {
    ++checks;
    if (!ok) { std::cerr << reason << '\n'; std::exit(1); }
}
}
int wmain(int argc, wchar_t** argv) {
    check(argc == 3, "DLL path and supported/unsupported mode required");
    const std::wstring mode(argv[2]);
    const bool supported = mode == L"supported" || mode == L"supported-newer";
    check(supported || mode == L"unsupported-common" || mode == L"unsupported-family", "unknown test mode");
    SetEnvironmentVariableW(L"TDCH_PLUGIN_DISABLED", L"1");
    SetEnvironmentVariableW(L"TDCH_LAUNCH_TOKEN", nullptr);
    auto library = LoadLibraryExW(argv[1], nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    check(library != nullptr, "adapter load failed");
    auto fill = reinterpret_cast<void (*)(void*)>(GetProcAddress(library, "FillDATPluginInfo"));
    auto state = reinterpret_cast<int (*)()>(GetProcAddress(library, "TDCH_PluginState"));
    auto error = reinterpret_cast<const wchar_t* (*)()>(GetProcAddress(library, "TDCH_PluginError"));
    check(fill && state && error, "missing exports");
    HostInfo info;
    info.minimum = TD::DATCPlusPlusAPIVersion;
    info.maximum = supported ? TD::DATCPlusPlusAPIVersion :
        mode == L"unsupported-common" ? (TD::DATCPlusPlusAPIVersion - (1 << 16)) :
                                       (TD::DATCPlusPlusAPIVersion - 1);
    if (!supported) info.minimum = info.maximum;
    if (mode == L"supported-newer") info.maximum = (3 << 16) | 4;
    String type, label, icon, author;
    info.customOPInfo.opType = &type;
    info.customOPInfo.opLabel = &label;
    info.customOPInfo.opIcon = &icon;
    info.customOPInfo.authorName = &author;
    const HostInfo before = info;
    fill(&info);
    check(info.apiVersion == TD::DATCPlusPlusAPIVersion, "requested SDK API missing");
    if (supported) {
        check(type.value == "Tdchinese", "wrong operator type");
        check(type.value[0] >= 'A' && type.value[0] <= 'Z', "invalid first character");
        for (size_t i = 1; i < type.value.size(); ++i)
            check((type.value[i] >= 'a' && type.value[i] <= 'z') ||
                  (type.value[i] >= '0' && type.value[i] <= '9'), "invalid type character");
        check(!label.value.empty() && !author.value.empty(), "registration metadata missing");
        check(info.customOPInfo.minInputs == 0 && info.customOPInfo.maxInputs == 0, "wrong inputs");
        check(state() == 3, "test adapter should be disabled without starting the core");
        fill(&info);
        check(type.value == "Tdchinese" && state() == 3, "repeat registration changed metadata/state");
        info.customOPInfo.opType = nullptr;
        fill(&info);
        check(state() == -4, "incomplete host metadata was not rejected");
        info.customOPInfo.opType = &type;
        fill(&info);
        check(state() == 3 && std::wstring(error()).empty(), "registration recovery kept a stale error");
    } else {
        check(type.value.empty() && label.value.empty(), "unsupported ABI must not write metadata");
        check(std::memcmp(reinterpret_cast<const char*>(&info) + sizeof(info.apiVersion),
                          reinterpret_cast<const char*>(&before) + sizeof(info.apiVersion),
                          sizeof(info) - sizeof(info.apiVersion)) == 0,
              "unsupported callback modified fields beyond the version handshake");
        check(state() == -4, "API rejection was silently left in the pending state");
        check(std::wstring(error()).find(L"SDK API") != std::wstring::npos,
              "API rejection has no useful diagnostic");
        wchar_t root[32768]{};
        const DWORD length = GetEnvironmentVariableW(L"TDCH_TEST_ROOT", root, 32768);
        check(length > 0 && length < 32768, "use an external test root for diagnostics");
        std::ifstream file(std::filesystem::path(root) / L"plugin-registration-error.log", std::ios::binary);
        std::string diagnostic((std::istreambuf_iterator<char>(file)), {});
        check(diagnostic.find("SDK API") != std::string::npos &&
              diagnostic.find("requestedSDK=" + std::to_string(TD::DATCPlusPlusAPIVersion)) != std::string::npos,
              "API refusal diagnostic was not persisted");
        info.minimum = info.maximum = TD::DATCPlusPlusAPIVersion;
        fill(&info);
        check(type.value == "Tdchinese" && state() == 3 && std::wstring(error()).empty(),
              "successful API negotiation did not clear prior registration failure");
    }
    check(GetModuleHandleW(L"TDChinese.dll") == nullptr, "registration test started the shared core");
    std::cout << checks << " registration checks passed (" << (supported ? "supported" : "unsupported") << ")\n";
}
