#pragma once
#include <windows.h>
#include <psapi.h>
#include <vector>

namespace tdch {
// Resolve the host's loaded stable C API, deduplicating forwarding shims.
// Never guess a Python version or load another interpreter into the host.
struct ScriptRuntime {
    using Ready = int (__cdecl*)();
    using Acquire = int (__cdecl*)();
    using Release = void (__cdecl*)(int);
    using Run = int (__cdecl*)(const char*);
    using Callback = int (__cdecl*)(void*);
    using Pending = int (__cdecl*)(Callback, void*);
    HMODULE module{};
    Ready ready{};
    Acquire acquire{};
    Release release{};
    Run run{};
    Pending addPending{};
    bool complete() const { return module && ready && acquire && release && run && addPending; }
    bool resolve() {
        if (complete()) return ready() != 0;
        std::vector<HMODULE> modules(256);
        DWORD bytes{};
        if (!K32EnumProcessModules(GetCurrentProcess(), modules.data(), static_cast<DWORD>(modules.size() * sizeof(HMODULE)), &bytes) ||
            bytes > 4096 * sizeof(HMODULE)) return false;
        if (bytes > modules.size() * sizeof(HMODULE)) {
            modules.resize(bytes / sizeof(HMODULE));
            if (!K32EnumProcessModules(GetCurrentProcess(), modules.data(), bytes, &bytes) ||
                bytes > modules.size() * sizeof(HMODULE)) return false;
        }
        modules.resize(bytes / sizeof(HMODULE));
        ScriptRuntime selected;
        for (HMODULE candidate : modules) {
            auto source = reinterpret_cast<Run>(GetProcAddress(candidate, "PyRun_SimpleString"));
            if (!source) continue;
            HMODULE owner{};
            if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                reinterpret_cast<LPCWSTR>(source), &owner)) continue;
            ScriptRuntime value{owner,
                reinterpret_cast<Ready>(GetProcAddress(owner, "Py_IsInitialized")),
                reinterpret_cast<Acquire>(GetProcAddress(owner, "PyGILState_Ensure")),
                reinterpret_cast<Release>(GetProcAddress(owner, "PyGILState_Release")), source,
                reinterpret_cast<Pending>(GetProcAddress(owner, "Py_AddPendingCall"))};
            if (!value.complete()) continue;
            if (selected.module && selected.module != owner) return false;
            selected = value;
        }
        if (!selected.complete() || !selected.ready()) return false;
        *this = selected;
        return true;
    }
    bool enqueue(Callback callback) const { return complete() && ready() && addPending(callback, nullptr) == 0; }
    bool imported(const char* name) const {
        using Modules = void* (__cdecl*)();
        using Item = void* (__cdecl*)(void*, const char*);
        if (!complete() || !ready() || !name) return false;
        const auto modules = reinterpret_cast<Modules>(GetProcAddress(module, "PyImport_GetModuleDict"));
        const auto item = reinterpret_cast<Item>(GetProcAddress(module, "PyDict_GetItemString"));
        if (!modules || !item) return false;
        const int state = acquire();
        void* dictionary = modules();
        const bool present = dictionary && item(dictionary, name) != nullptr;
        release(state);
        return present;
    }
    bool execute(const char* source) const {
        if (!complete() || !ready() || !source) return false;
        const int state = acquire();
        const int result = run(source);
        release(state);
        return result == 0;
    }
};
}
