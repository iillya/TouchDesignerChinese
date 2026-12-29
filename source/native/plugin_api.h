#pragma once
#include <windows.h>

namespace tdch {
// The Custom DAT adapter only loads this ABI. All display, control, resource
// and configuration behavior belongs to the same core used by the launcher.
constexpr unsigned pluginApiVersion = 1;
struct PluginApi {
    unsigned size, abi;
    const char* version;
    void (*start)();
    int (*state)();
    const wchar_t* (*error)();
    int (*controlsReady)();
    int (*language)();
    DWORD (*sdkThread)();
};
using GetPluginApi = const PluginApi* (*)(unsigned);
}
