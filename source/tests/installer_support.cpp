// Process APIs are test doubles. Never open or terminate a real process.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <tlhelp32.h>
#include <iostream>
#include <stdexcept>
#include <array>
namespace audit {
enum class Scenario { live, empty, otherPath, queryFailure, queryExit, gone, denied,
    snapshotFailure, firstFailure, nextFailure, terminateFailure, reusedPid, secondDenied };
Scenario scenario{};
std::array<bool, 2> exited{};
int index{}, stops{}, targetOpens{};
void reset(Scenario value) { scenario = value; exited.fill(false); index = stops = targetOpens = 0; }
}
HANDLE WINAPI testSnapshot(DWORD, DWORD) {
    if (audit::scenario == audit::Scenario::snapshotFailure) { SetLastError(ERROR_ACCESS_DENIED); return INVALID_HANDLE_VALUE; }
    return reinterpret_cast<HANDLE>(1);
}
HANDLE WINAPI testOpen(DWORD access, BOOL, DWORD pid) {
    using audit::Scenario;
    if (audit::scenario == Scenario::gone) { SetLastError(ERROR_INVALID_PARAMETER); return nullptr; }
    if (audit::scenario == Scenario::denied || (audit::scenario == Scenario::secondDenied && pid == 43)) {
        SetLastError(ERROR_ACCESS_DENIED); return nullptr;
    }
    const bool target = (access & PROCESS_TERMINATE) != 0;
    if (target) ++audit::targetOpens;
    return reinterpret_cast<HANDLE>(static_cast<uintptr_t>(pid * 10 + (target ? 2 : 1)));
}
BOOL WINAPI testClose(HANDLE) { return TRUE; }
BOOL WINAPI testProcessFirst(HANDLE, LPPROCESSENTRY32W value) {
    using audit::Scenario;
    if (audit::scenario == Scenario::empty || audit::scenario == Scenario::firstFailure) {
        SetLastError(audit::scenario == Scenario::empty ? ERROR_NO_MORE_FILES : ERROR_ACCESS_DENIED); return FALSE;
    }
    audit::index = 0; wcscpy_s(value->szExeFile, L"TouchDesigner.exe"); value->th32ProcessID = 42; return TRUE;
}
BOOL WINAPI testProcessNext(HANDLE, LPPROCESSENTRY32W value) {
    if (audit::scenario == audit::Scenario::secondDenied && audit::index++ == 0) {
        wcscpy_s(value->szExeFile, L"TouchDesigner.exe"); value->th32ProcessID = 43; return TRUE;
    }
    SetLastError(audit::scenario == audit::Scenario::nextFailure ? ERROR_ACCESS_DENIED : ERROR_NO_MORE_FILES); return FALSE;
}
BOOL WINAPI testQuery(HANDLE process, DWORD, LPWSTR value, PDWORD size) {
    using audit::Scenario;
    const auto token = reinterpret_cast<uintptr_t>(process);
    if (audit::scenario == Scenario::queryFailure || audit::scenario == Scenario::queryExit) {
        audit::exited[0] = audit::scenario == Scenario::queryExit; SetLastError(ERROR_GEN_FAILURE); return FALSE;
    }
    const bool foreign = audit::scenario == Scenario::otherPath ||
        (audit::scenario == Scenario::reusedPid && (token % 10 == 2 || audit::targetOpens));
    wcscpy_s(value, *size, foreign ? L"C:\\other\\bin\\TouchDesigner.exe" : L"C:\\audit\\bin\\TouchDesigner.exe");
    return TRUE;
}
DWORD WINAPI testWait(HANDLE process, DWORD) {
    const auto pid = reinterpret_cast<uintptr_t>(process) / 10;
    return pid >= 42 && pid <= 43 && audit::exited[pid - 42] ? WAIT_OBJECT_0 : WAIT_TIMEOUT;
}
BOOL WINAPI testTerminate(HANDLE process, UINT) {
    ++audit::stops;
    if (audit::scenario == audit::Scenario::terminateFailure) { SetLastError(ERROR_ACCESS_DENIED); return FALSE; }
    const auto pid = reinterpret_cast<uintptr_t>(process) / 10;
    if (pid < 42 || pid > 43) return FALSE;
    audit::exited[pid - 42] = true; return TRUE;
}
#define CreateToolhelp32Snapshot testSnapshot
#define OpenProcess testOpen
#define CloseHandle testClose
#define Process32FirstW testProcessFirst
#define Process32NextW testProcessNext
#define QueryFullProcessImageNameW testQuery
#define WaitForSingleObject testWait
#define TerminateProcess testTerminate
#include "../inno/support.cpp"
int main() try {
    unsigned checks{};
    const auto check = [&](bool value) { ++checks; if (!value) throw std::runtime_error("Installer process check " + std::to_string(checks)); };
    using audit::Scenario;
    for (const auto& entry : {std::pair{Scenario::live, 1}, {Scenario::empty, 0}, {Scenario::otherPath, 0},
        {Scenario::queryFailure, -1}, {Scenario::queryExit, 0}, {Scenario::gone, 0}, {Scenario::denied, -1},
        {Scenario::snapshotFailure, -1}, {Scenario::firstFailure, -1}, {Scenario::nextFailure, -1}}) {
        audit::reset(entry.first);
        check(InstallerProcess::state(installProcessPaths(L"C:\\audit")) == entry.second);
        check(audit::stops == 0); // State queries never imply permission to stop.
    }
    audit::reset(Scenario::live); DWORD stopped{};
    check(InstallerProcess::stop(installProcessPaths(L"C:\\audit"), &stopped));
    check(stopped == 1 && audit::stops == 1 && audit::exited[0]);
    audit::reset(Scenario::otherPath);
    check(InstallerProcess::stop(installProcessPaths(L"C:\\audit"), &stopped) && stopped == 0 && audit::stops == 0);
    audit::reset(Scenario::reusedPid);
    check(InstallerProcess::stop(installProcessPaths(L"C:\\audit"), &stopped) && stopped == 0 && audit::stops == 0);
    audit::reset(Scenario::secondDenied);
    check(!InstallerProcess::stop(installProcessPaths(L"C:\\audit"), &stopped) && stopped == 0 && audit::stops == 0);
    audit::reset(Scenario::terminateFailure);
    check(!InstallerProcess::stop(installProcessPaths(L"C:\\audit"), &stopped) && stopped == 0 && audit::stops == 1);
    std::cout << checks << " installer process ownership checks passed; all process APIs mocked\n";
    return 0;
} catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }