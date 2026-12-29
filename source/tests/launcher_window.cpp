// Simulate a child whose GUI runs on a secondary thread. No process launch,
// visible windows, input, registry writes or DLL attachment are performed.
#include "../native/launch_protocol.h"
#include <shellapi.h>
#include <objbase.h>
#include <vector>
#include <string>
#include <iostream>
#include <cstdlib>
namespace fixture {
struct Window {
    DWORD pid, thread;
    bool visible, owned;
    std::wstring name;
    LONG width, height;
    bool readable = true;
    bool systemMenu = true;
};
std::vector<Window> windows;
ULONGLONG ticks{};
Window& get(HWND window) { return windows.at(reinterpret_cast<size_t>(window) - 1); }
DWORD WINAPI thread(HWND window, LPDWORD pid) { auto& w = get(window); if (pid) *pid = w.pid; return w.thread; }
BOOL WINAPI visible(HWND window) { return get(window).visible; }
HWND WINAPI owner(HWND window, UINT) { return get(window).owned ? reinterpret_cast<HWND>(100) : nullptr; }
LONG_PTR WINAPI style(HWND window, int index) { return index == GWL_STYLE && get(window).systemMenu ? WS_SYSMENU : 0; }
int WINAPI name(HWND window, LPWSTR value, int size) {
    wcsncpy_s(value, static_cast<size_t>(size), get(window).name.c_str(), _TRUNCATE);
    return static_cast<int>(wcslen(value));
}
BOOL WINAPI rect(HWND window, LPRECT value) {
    auto& w = get(window); *value = {0, 0, w.width, w.height}; return w.readable;
}
BOOL WINAPI enumerate(WNDENUMPROC visit, LPARAM context) {
    for (size_t i = 0; i < windows.size(); ++i)
        if (!visit(reinterpret_cast<HWND>(i + 1), context)) return FALSE;
    return TRUE;
}
ULONGLONG WINAPI clock() { ticks += 10000; return ticks; }
DWORD WINAPI wait(HANDLE, DWORD) { return WAIT_TIMEOUT; }
DWORD WINAPI idle(HANDLE, DWORD) { return 0; }
void WINAPI sleep(DWORD) {}
}
#define GetWindowThreadProcessId fixture::thread
#define IsWindowVisible fixture::visible
#define GetWindow fixture::owner
#define GetWindowLongPtrW fixture::style
#define GetClassNameW fixture::name
#define GetClientRect fixture::rect
#define EnumWindows fixture::enumerate
#define GetTickCount64 fixture::clock
#define WaitForSingleObject fixture::wait
#define WaitForInputIdle fixture::idle
#define Sleep fixture::sleep
#include "../native/launcher.cpp"
int main() {
    int checks{};
    const auto check = [&](bool value) { ++checks; if (!value) { std::cerr << "Launcher window check " << checks << '\n'; std::exit(1); } };
    PROCESS_INFORMATION child{}; child.dwProcessId = 111; child.dwThreadId = 222;
    fixture::windows = {
        {999, 333, true, false, L"TouchDesigner", 900, 600}, // Other process.
        {111, 444, false, false, L"TouchDesigner", 900, 600},
        {111, 444, true, true, L"TouchDesigner", 900, 600},
        {111, 444, true, false, L"Unrelated", 900, 600},
        {111, 444, true, false, L"TouchDesigner", 300, 200},
        {111, 444, true, false, L"TouchDesigner", 900, 600, false},
        {111, 444, true, false, L"TouchDesigner", 900, 600},
        {111, 555, true, false, L"TouchDesignerSplash", 1200, 900, true, false}
    };
    const auto editor = guiReady(child);
    check(editor.window != nullptr);
    check(editor.window == reinterpret_cast<HWND>(7) && editor.thread == 444 && editor.thread != child.dwThreadId);
    fixture::windows[6].visible = false;
    fixture::ticks = 0;
    check(!guiReady(child).window);
    fixture::windows[6].visible = true;
    fixture::windows.push_back({111, 222, true, false, L"TouchDesigner", 1100, 700});
    fixture::ticks = 0;
    check(guiReady(child).thread == child.dwThreadId);
    // Preserve standard Windows quoting: paths with spaces, quotes and a
    // terminal backslash must round-trip as the exact original argument.
    for (const auto& value : {L"", L"a b", L"a\\", L"a\\\"b", L"中文 工程.toe"}) {
        const auto command = L"fixture.exe " + quote(value);
        int count{}; auto arguments = CommandLineToArgvW(command.c_str(), &count);
        check(arguments && count == 2 && std::wstring(arguments[1]) == value);
        if (arguments) LocalFree(arguments);
    }
    std::cout << checks << " launcher window/thread/quoting checks passed; Win32 window queries mocked; no OS input\n";
}
