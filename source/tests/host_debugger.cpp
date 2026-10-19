// Diagnostic runner: owns only the process it creates, never attaches to a user session.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <dbghelp.h>
#include <cstdio>
#include <string>
#include <map>

static std::map<DWORD64, std::wstring> modules;

static void registerModule(HANDLE process, HANDLE file, void* base, bool symbols) {
    wchar_t path[32768]{};
    if (file) GetFinalPathNameByHandleW(file, path, 32768, FILE_NAME_NORMALIZED);
    modules[reinterpret_cast<DWORD64>(base)] = path;
    if (symbols) SymLoadModuleExW(process, file, path, nullptr,
                                 reinterpret_cast<DWORD64>(base), 0, nullptr, 0);
}

static void exceptionTrace(const PROCESS_INFORMATION& process, const DEBUG_EVENT& event) {
    auto exceptionModule = modules.upper_bound(reinterpret_cast<DWORD64>(event.u.Exception.ExceptionRecord.ExceptionAddress));
    if (exceptionModule != modules.begin()) {
        --exceptionModule;
        std::wprintf(L"Exception module %s + %llx\n", exceptionModule->second.c_str(),
            reinterpret_cast<DWORD64>(event.u.Exception.ExceptionRecord.ExceptionAddress) - exceptionModule->first);
    }
    HANDLE thread = OpenThread(THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, event.dwThreadId);
    if (!thread) return;
    CONTEXT context{};
    context.ContextFlags = CONTEXT_FULL;
    if (GetThreadContext(thread, &context)) {
        std::printf("Registers RIP=%llx RCX=%llx RDX=%llx R8=%llx R9=%llx\n",
                    context.Rip, context.Rcx, context.Rdx, context.R8, context.R9);
        STACKFRAME64 frame{};
        frame.AddrPC = {context.Rip, AddrModeFlat};
        frame.AddrFrame = {context.Rbp, AddrModeFlat};
        frame.AddrStack = {context.Rsp, AddrModeFlat};
        for (unsigned i = 0; i < 24; ++i) {
            IMAGEHLP_MODULE64 module{};
            module.SizeOfStruct = sizeof(module);
            if (SymGetModuleInfo64(process.hProcess, frame.AddrPC.Offset, &module))
                std::printf("  %s + %llx\n", module.ModuleName, frame.AddrPC.Offset - module.BaseOfImage);
            else std::printf("  %llx\n", frame.AddrPC.Offset);
            if (!StackWalk64(IMAGE_FILE_MACHINE_AMD64, process.hProcess, thread, &frame,
                             &context, nullptr, SymFunctionTableAccess64, SymGetModuleBase64, nullptr)) break;
        }
    }
    CloseHandle(thread);
}

int wmain(int argc, wchar_t** argv) {
    if (argc != 4) { std::fputs("host_debugger.exe TouchDesigner.exe test.toe private|hidden\n", stderr); return 2; }
    const std::wstring desktopName = L"TDChineseDebug_" + std::to_wstring(GetCurrentProcessId());
    HDESK desktop = nullptr;
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    const bool useDesktop = std::wstring(argv[3]) == L"private";
    const std::wstring desktopPath = L"WinSta0\\" + desktopName;
    if (useDesktop) {
        desktop = CreateDesktopW(desktopName.c_str(), nullptr, nullptr, 0, 0x01ff, nullptr);
        if (!desktop) { std::printf("CreateDesktop error %lu\n", GetLastError()); return 2; }
        startup.lpDesktop = const_cast<wchar_t*>(desktopPath.c_str());
    } else {
        startup.dwFlags = STARTF_USESHOWWINDOW;
        startup.wShowWindow = SW_HIDE;
    }
    const std::wstring project(argv[2]);
    const std::wstring directory = project.substr(0, project.find_last_of(L"/\\"));
    std::wstring command = L"\"" + std::wstring(argv[1]) + L"\" \"" + project + L"\"";
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(argv[1], command.data(), nullptr, nullptr, FALSE,
                        DEBUG_ONLY_THIS_PROCESS, nullptr, directory.c_str(), &startup, &process)) {
        std::printf("CreateProcess error %lu\n", GetLastError());
        if (desktop) CloseDesktop(desktop);
        return 2;
    }
    SymSetOptions(SYMOPT_DEFERRED_LOADS | SYMOPT_FAIL_CRITICAL_ERRORS | SYMOPT_NO_PROMPTS);
    bool symbols = false;
    DWORD exitCode = 124;
    const ULONGLONG deadline = GetTickCount64() + 90000;
    while (GetTickCount64() < deadline) {
        DEBUG_EVENT event{};
        if (!WaitForDebugEvent(&event, 1000)) continue;
        DWORD disposition = DBG_CONTINUE;
        if (event.dwDebugEventCode == CREATE_PROCESS_DEBUG_EVENT) {
            symbols = SymInitialize(process.hProcess, nullptr, FALSE) != FALSE;
            registerModule(process.hProcess, event.u.CreateProcessInfo.hFile, event.u.CreateProcessInfo.lpBaseOfImage, symbols);
            if (event.u.CreateProcessInfo.hFile) CloseHandle(event.u.CreateProcessInfo.hFile);
        } else if (event.dwDebugEventCode == LOAD_DLL_DEBUG_EVENT) {
            registerModule(process.hProcess, event.u.LoadDll.hFile, event.u.LoadDll.lpBaseOfDll, symbols);
            if (event.u.LoadDll.hFile) CloseHandle(event.u.LoadDll.hFile);
        } else if (event.dwDebugEventCode == EXCEPTION_DEBUG_EVENT) {
            const auto& exception = event.u.Exception.ExceptionRecord;
            if (exception.ExceptionCode != EXCEPTION_BREAKPOINT && exception.ExceptionCode != 0x406d1388) {
                if (!event.u.Exception.dwFirstChance || exception.ExceptionCode == EXCEPTION_ACCESS_VIOLATION) {
                    std::printf("Exception %08lx firstChance=%lu at %p params=%lu %llx %llx\n",
                        exception.ExceptionCode, event.u.Exception.dwFirstChance, exception.ExceptionAddress,
                        exception.NumberParameters, exception.ExceptionInformation[0], exception.ExceptionInformation[1]);
                    exceptionTrace(process, event);
                }
                disposition = DBG_EXCEPTION_NOT_HANDLED;
            }
        } else if (event.dwDebugEventCode == EXIT_PROCESS_DEBUG_EVENT) {
            exitCode = event.u.ExitProcess.dwExitCode;
            ContinueDebugEvent(event.dwProcessId, event.dwThreadId, disposition);
            break;
        }
        ContinueDebugEvent(event.dwProcessId, event.dwThreadId, disposition);
        std::fflush(stdout);
    }
    DWORD live = 0;
    if (GetExitCodeProcess(process.hProcess, &live) && live == STILL_ACTIVE) {
        TerminateProcess(process.hProcess, 124); // Only our newly created child.
        WaitForSingleObject(process.hProcess, 5000);
    }
    if (symbols) SymCleanup(process.hProcess);
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    if (desktop) CloseDesktop(desktop);
    std::printf("Exit %lu\n", exitCode);
    return static_cast<int>(exitCode);
}
