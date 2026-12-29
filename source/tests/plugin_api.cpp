#include "../native/plugin_api.h"
#include "../version.h"
#include <cstring>
#include <cstdlib>
#include <iostream>

namespace {
int checks{};
void check(bool value) { ++checks; if (!value) std::exit(1); }
}
int wmain(int argc, wchar_t** argv) {
    check(argc == 3);
    HMODULE core = LoadLibraryExW(argv[1], nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    check(core != nullptr);
    auto get = reinterpret_cast<tdch::GetPluginApi>(GetProcAddress(core, "TDCH_GetPluginApi"));
    check(get != nullptr);
    check(!get(0) && !get(tdch::pluginApiVersion + 1));
    auto api = get(tdch::pluginApiVersion);
    check(api && api->size == sizeof(tdch::PluginApi) && api->abi == tdch::pluginApiVersion);
    check(api->version && !std::strcmp(api->version, TDCH_VERSION));
    check(api->start && api->state && api->error && api->controlsReady && api->language && api->sdkThread);
    check(api->state() == -2 && !api->controlsReady() && !api->sdkThread());
    check(!GetProcAddress(core, "FillDATPluginInfo"));
    HMODULE adapter = LoadLibraryExW(argv[2], nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    check(adapter != nullptr);
    check(GetProcAddress(adapter, "FillDATPluginInfo") && GetProcAddress(adapter, "CreateDATInstance") &&
          GetProcAddress(adapter, "DestroyDATInstance"));
    check(!GetProcAddress(adapter, "TDCH_GetPluginApi") && !GetProcAddress(adapter, "TDCH_VerifyDisplayCopy"));
    auto state = reinterpret_cast<int (*)()>(GetProcAddress(adapter, "TDCH_PluginState"));
    auto ready = reinterpret_cast<int (*)()>(GetProcAddress(adapter, "TDCH_ControlsReady"));
    check(state && ready && state() == 0 && !ready());
    FreeLibrary(adapter); FreeLibrary(core);
    std::cout << checks << " plugin ABI/thin-adapter checks passed; no startup or host hooks executed\n";
}
