#include "launch_protocol.h"
#include <shellapi.h>
#include <objbase.h>
#include <algorithm>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <string_view>
#include <vector>

namespace {
struct Handle {
    HANDLE value{};
    explicit Handle(HANDLE v = nullptr) : value(v) {}
    ~Handle() { if (value && value != INVALID_HANDLE_VALUE) CloseHandle(value); }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
};
std::wstring quote(const std::wstring& value) {
    std::wstring result = L"\"";
    size_t slashes = 0;
    for (auto c : value) {
        if (c == L'\\') { ++slashes; continue; }
        if (c == L'"') { result.append(slashes * 2 + 1, L'\\'); result += c; }
        else { result.append(slashes, L'\\'); result += c; }
        slashes = 0;
    }
    result.append(slashes * 2, L'\\');
    return result + L'"';
}
std::wstring modulePath() {
    std::wstring path(32768, L'\0');
    DWORD count = GetModuleFileNameW(nullptr, path.data(), 32768);
    if (!count || count >= 32768) return {};
    path.resize(count);
    return path;
}
std::string utf8(const std::wstring& value) {
    int count = WideCharToMultiByte(CP_UTF8, 0, value.data(), static_cast<int>(value.size()), nullptr, 0, nullptr, nullptr);
    std::string result(static_cast<size_t>(count), '\0');
    if (count) WideCharToMultiByte(CP_UTF8, 0, value.data(), static_cast<int>(value.size()), result.data(), count, nullptr, nullptr);
    return result;
}
std::string json(const std::wstring& value) {
    std::string result = "\"";
    for (unsigned char c : utf8(value)) {
        if (c == '"' || c == '\\') { result += '\\'; result += c; }
        else if (c < 32) {
            const char* digits = "0123456789abcdef";
            result += "\\u00"; result += digits[c >> 4]; result += digits[c & 15];
        } else result += c;
    }
    return result + '"';
}
void report(const std::filesystem::path& path, const std::wstring& hostPath, const tdch::LaunchStatus& status) {
    if (path.empty()) return;
    std::ofstream out(path, std::ios::binary);
    out << "{\n  \"host\": " << json(hostPath) << ",\n  \"pid\": " << status.processId
        << ",\n  \"guiThread\": " << status.guiThreadId << ",\n  \"state\": " << status.state
        << ",\n  \"slots\": " << status.slots << ",\n  \"windowsError\": " << status.error
        << ",\n  \"message\": " << json(status.message) << "\n}\n";
}
std::vector<wchar_t> environment(const std::wstring& token) {
    std::vector<wchar_t> result;
    std::vector<std::wstring> entries;
    wchar_t* inherited = GetEnvironmentStringsW();
    if (!inherited) return result;
    for (auto item = inherited; *item; item += wcslen(item) + 1) {
        if (_wcsnicmp(item, L"TDCH_LAUNCH_TOKEN=", wcslen(L"TDCH_LAUNCH_TOKEN=")) != 0)
            entries.emplace_back(item);
    }
    FreeEnvironmentStringsW(inherited);
    const auto value = L"TDCH_LAUNCH_TOKEN=" + token;
    entries.push_back(value);
    std::sort(entries.begin(), entries.end(), [](const auto& a, const auto& b) { return _wcsicmp(a.c_str(), b.c_str()) < 0; });
    for (const auto& entry : entries) { result.insert(result.end(), entry.begin(), entry.end()); result.push_back(0); }
    result.push_back(0);
    return result;
}
bool hostIsX64(const std::filesystem::path& path) {
    if (_wcsicmp(path.filename().c_str(), L"TouchDesigner.exe") != 0) return false;
    std::ifstream in(path, std::ios::binary);
    IMAGE_DOS_HEADER dos{};
    in.read(reinterpret_cast<char*>(&dos), sizeof(dos));
    if (!in || dos.e_magic != IMAGE_DOS_SIGNATURE || dos.e_lfanew <= 0 || dos.e_lfanew > 1048576) return false;
    in.seekg(dos.e_lfanew);
    DWORD signature{};
    IMAGE_FILE_HEADER file{};
    WORD optionalMagic{};
    in.read(reinterpret_cast<char*>(&signature), sizeof(signature));
    in.read(reinterpret_cast<char*>(&file), sizeof(file));
    in.read(reinterpret_cast<char*>(&optionalMagic), sizeof(optionalMagic));
    return in && signature == IMAGE_NT_SIGNATURE && file.Machine == IMAGE_FILE_MACHINE_AMD64 &&
        file.SizeOfOptionalHeader >= sizeof(IMAGE_OPTIONAL_HEADER64) && optionalMagic == IMAGE_NT_OPTIONAL_HDR64_MAGIC &&
        std::filesystem::is_regular_file(path.parent_path() / L"libTD.dll");
}
HWND targetWindow{};
DWORD targetThread{};
BOOL CALLBACK findWindow(HWND window, LPARAM processId) {
    DWORD owner{};
    const DWORD thread = GetWindowThreadProcessId(window, &owner);
    if (!thread || owner != static_cast<DWORD>(processId)) return TRUE;
    wchar_t classname[128]{};
    GetClassNameW(window, classname, 128);
    if (IsWindowVisible(window) && GetWindow(window, GW_OWNER) == nullptr &&
        std::wstring_view(classname).find(L"Touch") != std::wstring_view::npos) {
        RECT bounds{};
        if (GetClientRect(window, &bounds) && bounds.right > 300 && bounds.bottom > 200) {
            targetWindow = window; targetThread = thread; return FALSE;
        }
    }
    return TRUE;
}
bool guiReady(const PROCESS_INFORMATION& process) {
    const ULONGLONG end = GetTickCount64() + 90000;
    while (GetTickCount64() < end && WaitForSingleObject(process.hProcess, 0) == WAIT_TIMEOUT) {
        WaitForInputIdle(process.hProcess, 250);
        targetWindow = nullptr; targetThread = 0;
        // Some hosts create the GUI on a secondary thread. Restrict the scan
        // to our child PID, then attach to the thread that owns its real HWND.
        EnumWindows(findWindow, static_cast<LPARAM>(process.dwProcessId));
        if (targetWindow) return true;
        Sleep(100);
    }
    return false;
}
}

int launch() {
    int argc;
    auto argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv) return 1;
    const auto package = std::filesystem::path(modulePath()).parent_path();
    std::filesystem::path hostPath, reportPath;
    bool wait = false;
    std::vector<std::wstring> hostArguments;
    for (int i = 1; i < argc; ++i) {
        const std::wstring option = argv[i];
        if (option == L"--host" || option == L"--report") {
            if (i + 1 == argc) { LocalFree(argv); return 1; }
            (option == L"--host" ? hostPath : reportPath) = argv[++i];
        }
        else if (option == L"--wait") wait = true;
        else if (option == L"--") { while (++i < argc) hostArguments.emplace_back(argv[i]); break; }
        else hostArguments.push_back(option);
    }
    LocalFree(argv);
    if (hostPath.empty()) {
        std::vector<wchar_t> configured(32768);
        GetPrivateProfileStringW(L"Host", L"Executable", L"", configured.data(), 32768, (package / L"settings.ini").c_str());
        if (configured[0]) hostPath = configured.data();
        else {
            std::vector<wchar_t> programs(32768);
            GetEnvironmentVariableW(L"ProgramW6432", programs.data(), 32768);
            if (!programs[0]) GetEnvironmentVariableW(L"ProgramFiles", programs.data(), 32768);
            hostPath = std::filesystem::path(programs.data()) / L"Derivative/TouchDesigner/bin/TouchDesigner.exe";
        }
    }
    hostPath = std::filesystem::absolute(hostPath);
    if (!hostIsX64(hostPath)) {
        MessageBoxW(nullptr, L"找不到 TouchDesigner x64。请在 settings.ini 设置 [Host] Executable，或使用 --host 指定程序路径。",
                    L"TouchDesigner 中文", MB_OK | MB_ICONERROR);
        return 2;
    }
    GUID guid{};
    if (CoCreateGuid(&guid) != S_OK) return 3;
    wchar_t identity[64]{};
    if (!StringFromGUID2(guid, identity, 64)) return 3;
    const auto token = std::wstring(L"Local\\TouchDesignerChinese-") + identity;
    Handle mapping(CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0,
                                      sizeof(tdch::LaunchStatus), token.c_str()));
    if (!mapping.value) return 3;
    auto status = static_cast<tdch::LaunchStatus*>(MapViewOfFile(mapping.value, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(tdch::LaunchStatus)));
    if (!status) return 3;
    std::memset(status, 0, sizeof(*status));
    status->version = tdch::protocolVersion;
    std::wstring command = quote(hostPath.wstring());
    for (const auto& arg : hostArguments) command += L' ' + quote(arg);
    auto env = environment(token);
    STARTUPINFOW startup{sizeof(startup)};
    PROCESS_INFORMATION process{};
    // Configure ownership before starting a test child. A failed job setup
    // must not silently allow --wait tests to leave a host running on timeout.
    Handle job(wait ? CreateJobObjectW(nullptr, nullptr) : nullptr);
    if (wait) {
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION limit{};
        limit.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        if (!job.value || !SetInformationJobObject(job.value, JobObjectExtendedLimitInformation, &limit, sizeof(limit))) {
            status->error = GetLastError();
            status->state = -1;
            wcscpy_s(status->message, L"Owned test job could not be created");
            report(reportPath, hostPath.wstring(), *status);
            UnmapViewOfFile(status);
            return 4;
        }
    }
    if (env.empty() || !CreateProcessW(hostPath.c_str(), command.data(), nullptr, nullptr, FALSE,
            CREATE_UNICODE_ENVIRONMENT | (wait ? CREATE_SUSPENDED : 0), env.data(), hostPath.parent_path().c_str(), &startup, &process)) {
        status->state = -1; status->error = GetLastError();
        wcscpy_s(status->message, L"TouchDesigner could not be started");
        report(reportPath, hostPath.wstring(), *status);
        UnmapViewOfFile(status);
        return 4;
    }
    Handle child(process.hProcess), thread(process.hThread);
    // Only the explicit wait/test mode owns a lifetime job. Normal launches
    // detach and leave TouchDesigner running after this starter exits.
    status->processId = process.dwProcessId;
    status->guiThreadId = process.dwThreadId;
    if (wait && (!AssignProcessToJobObject(job.value, child.value) || ResumeThread(thread.value) == static_cast<DWORD>(-1))) {
        status->error = GetLastError();
        status->state = -1;
        wcscpy_s(status->message, L"Owned test process could not enter its lifetime job");
        TerminateProcess(child.value, 4);
        WaitForSingleObject(child.value, 5000);
        report(reportPath, hostPath.wstring(), *status);
        UnmapViewOfFile(status);
        return 4;
    }
    HMODULE library = nullptr;
    HHOOK hook = nullptr;
    if (guiReady(process)) {
        status->guiThreadId = targetThread;
        library = LoadLibraryExW((package / L"TDChinese.dll").c_str(), nullptr,
                                 LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
        auto callback = library ? reinterpret_cast<HOOKPROC>(GetProcAddress(library, "TDCH_LaunchHook")) : nullptr;
        if (callback) hook = SetWindowsHookExW(WH_GETMESSAGE, callback, library, targetThread);
        if (hook) {
            const ULONGLONG deadline = GetTickCount64() + 30000;
            while (InterlockedCompareExchange(&status->state, 0, 0) == 0 && GetTickCount64() < deadline &&
                   WaitForSingleObject(child.value, 0) == WAIT_TIMEOUT) {
                PostMessageW(targetWindow, WM_NULL, 0, 0);
                Sleep(50);
            }
        }
    }
    if (hook) UnhookWindowsHookEx(hook);
    if (library) FreeLibrary(library);
    if (InterlockedCompareExchange(&status->state, 0, 0) == 0) {
        status->state = -1; status->error = GetLastError();
        wcscpy_s(status->message, L"Display attachment was unavailable; original English UI retained");
    }
    const bool ready = status->state == 1;
    report(reportPath, hostPath.wstring(), *status);
    UnmapViewOfFile(status);
    // Failure to localize never terminates or relaunches the original program.
    if (wait) {
        WaitForSingleObject(child.value, INFINITE);
        DWORD code{};
        GetExitCodeProcess(child.value, &code);
        return static_cast<int>(code);
    }
    return ready ? 0 : 5;
}

int WINAPI wWinMain(_In_ HINSTANCE, _In_opt_ HINSTANCE, _In_ PWSTR, _In_ int) {
    try { return launch(); }
    catch (const std::exception&) {
        MessageBoxW(nullptr, L"无法读取启动配置或程序文件。请检查路径和访问权限。", L"TouchDesigner 中文", MB_OK | MB_ICONERROR);
        return 2;
    }
}
