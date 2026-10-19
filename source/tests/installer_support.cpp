// Deterministically retire an enumerated process at each query boundary.
// All process APIs below are test doubles; no process is opened or stopped.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <tlhelp32.h>
#include <iostream>
#include <stdexcept>

namespace audit { int stage{}; bool exited{}; }
HANDLE WINAPI testSnapshot(DWORD flags, DWORD) {
    if (flags == TH32CS_SNAPPROCESS) return reinterpret_cast<HANDLE>(1);
    if (audit::stage == 1) { SetLastError(ERROR_PARTIAL_COPY); return INVALID_HANDLE_VALUE; }
    return reinterpret_cast<HANDLE>(2);
}
HANDLE WINAPI testOpen(DWORD, BOOL, DWORD) { return reinterpret_cast<HANDLE>(3); }
BOOL WINAPI testClose(HANDLE) { return TRUE; }
BOOL WINAPI testProcessFirst(HANDLE, LPPROCESSENTRY32W value) {
    wcscpy_s(value->szExeFile, L"TouchDesigner.exe"); value->th32ProcessID = 42; return TRUE;
}
BOOL WINAPI testProcessNext(HANDLE, LPPROCESSENTRY32W) { SetLastError(ERROR_NO_MORE_FILES); return FALSE; }
BOOL WINAPI testQuery(HANDLE, DWORD, LPWSTR value, PDWORD size) {
    if (!audit::stage) { SetLastError(ERROR_GEN_FAILURE); return FALSE; }
    wcscpy_s(value, *size, L"C:\\audit\\bin\\TouchDesigner.exe"); return TRUE;
}
DWORD WINAPI testWait(HANDLE, DWORD) { return audit::exited ? WAIT_OBJECT_0 : WAIT_TIMEOUT; }
BOOL WINAPI testModuleFirst(HANDLE, LPMODULEENTRY32W value) {
    if (audit::stage == 2) { SetLastError(ERROR_PARTIAL_COPY); return FALSE; }
    wcscpy_s(value->szExePath, L"C:\\audit\\bin\\libTD.dll"); return TRUE;
}
BOOL WINAPI testModuleNext(HANDLE, LPMODULEENTRY32W) {
    SetLastError(audit::stage == 3 ? ERROR_BAD_LENGTH : ERROR_NO_MORE_FILES); return FALSE;
}
#define CreateToolhelp32Snapshot testSnapshot
#define OpenProcess testOpen
#define CloseHandle testClose
#define Process32FirstW testProcessFirst
#define Process32NextW testProcessNext
#define QueryFullProcessImageNameW testQuery
#define WaitForSingleObject testWait
#define Module32FirstW testModuleFirst
#define Module32NextW testModuleNext
#include "../inno/support.cpp"

int main() try {
    unsigned checks{};
    for (int stage = 0; stage < 4; ++stage)
        for (bool exited : {false, true}) {
            audit::stage = stage; audit::exited = exited;
            if (hostStopped(L"C:\\audit") != exited) throw std::runtime_error("Process exit race check failed");
            ++checks;
        }
    audit::stage = 4; audit::exited = false;
    if (hostStopped(L"C:\\audit")) throw std::runtime_error("A live host must require consent before installation");
    audit::stage = 0; audit::exited = false;
    if (InstallerProcess::state(installProcessPaths(L"C:\\audit")) != -1)
        throw std::runtime_error("A failed image query must remain unknown");
    audit::stage = 4;
    if (InstallerProcess::state(installProcessPaths(L"C:\\other")) != 0)
        throw std::runtime_error("A process in another directory must be ignored");
    checks += 2;
    std::cout << ++checks << " installer process ownership checks passed; test doubles only\n";
    return 0;
} catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
