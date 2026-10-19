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
}
