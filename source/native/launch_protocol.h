#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

namespace tdch {
constexpr DWORD protocolVersion = 1;
struct LaunchStatus {
    DWORD version;
    volatile LONG state; // 0 pending, 1 ready, -1 rejected
    DWORD processId;
    DWORD guiThreadId;
    DWORD slots;
    DWORD error;
    wchar_t message[512];
};

// Descendants can inherit the token, but only the recorded process can use the
// starter's mapping. Keep this validation identical in both entry points.
class StarterStatus {
    HANDLE mapping{};
public:
    LaunchStatus* value{};
    explicit StarterStatus(DWORD access = FILE_MAP_READ) noexcept {
        wchar_t token[256]{};
        const DWORD length = GetEnvironmentVariableW(L"TDCH_LAUNCH_TOKEN", token, 256);
        if (!length || length >= 256) return;
        mapping = OpenFileMappingW(access, FALSE, token);
        if (!mapping) return;
        value = static_cast<LaunchStatus*>(MapViewOfFile(mapping, access, 0, 0, sizeof(LaunchStatus)));
        if (value && (value->version != protocolVersion || value->processId != GetCurrentProcessId())) {
            UnmapViewOfFile(value);
            value = nullptr;
        }
    }
    ~StarterStatus() {
        if (value) UnmapViewOfFile(value);
        if (mapping) CloseHandle(mapping);
    }
    StarterStatus(const StarterStatus&) = delete;
    StarterStatus& operator=(const StarterStatus&) = delete;
};

inline bool pluginDisabled() noexcept {
    wchar_t value[2]{};
    return GetEnvironmentVariableW(L"TDCH_PLUGIN_DISABLED", value, 2) == 1 && value[0] == L'1';
}
}
