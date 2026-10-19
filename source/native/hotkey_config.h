#pragma once
#include <windows.h>
#include <filesystem>
#include <string>

namespace tdch::hotkey {
constexpr UINT defaultKey = VK_F12;
inline bool valid(UINT key) {
    if ((key >= 'A' && key <= 'Z') || (key >= '0' && key <= '9') ||
        (key >= VK_F1 && key <= VK_F24)) return true;
    switch (key) {
    case VK_SPACE: case VK_TAB: case VK_RETURN: case VK_BACK:
    case VK_INSERT: case VK_DELETE: case VK_HOME: case VK_END:
    case VK_PRIOR: case VK_NEXT: case VK_LEFT: case VK_UP: case VK_RIGHT: case VK_DOWN:
        return true;
    default: return false;
    }
}
inline std::wstring name(UINT key) {
    if ((key >= 'A' && key <= 'Z') || (key >= '0' && key <= '9')) return std::wstring(1, static_cast<wchar_t>(key));
    if (key >= VK_F1 && key <= VK_F24) return L"F" + std::to_wstring(key - VK_F1 + 1);
    switch (key) {
    case VK_SPACE: return L"Space"; case VK_TAB: return L"Tab"; case VK_RETURN: return L"Return";
    case VK_BACK: return L"Backspace"; case VK_INSERT: return L"Insert"; case VK_DELETE: return L"Delete";
    case VK_HOME: return L"Home"; case VK_END: return L"End"; case VK_PRIOR: return L"Page Up";
    case VK_NEXT: return L"Page Down"; case VK_LEFT: return L"Left"; case VK_UP: return L"Up";
    case VK_RIGHT: return L"Right"; case VK_DOWN: return L"Down";
    default: return L"";
    }
}
inline UINT load(const std::filesystem::path& path) {
    WIN32_FILE_ATTRIBUTE_DATA info{};
    if (path.empty() || !GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &info) ||
        (info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || info.nFileSizeHigh || info.nFileSizeLow > 4096) return defaultKey;
    wchar_t version[8]{}, text[16]{};
    GetPrivateProfileStringW(L"Hotkeys", L"Version", L"", version, 8, path.c_str());
    GetPrivateProfileStringW(L"Hotkeys", L"ToggleVirtualKey", L"", text, 16, path.c_str());
    if (std::wstring(version) != L"1" || !text[0]) return defaultKey;
    UINT key = 0;
    for (const wchar_t* c = text; *c; ++c) {
        if (*c < L'0' || *c > L'9' || key > 255) return defaultKey;
        key = key * 10 + static_cast<UINT>(*c - L'0');
    }
    return valid(key) ? key : defaultKey;
}
inline bool save(const std::filesystem::path& path, UINT key, std::wstring& error) {
    error.clear();
    if (path.empty() || !valid(key)) { error = L"无效的配置路径或快捷键。"; return false; }
    std::error_code directoryError;
    std::filesystem::create_directories(path.parent_path(), directoryError);
    if (directoryError) { error = L"无法创建快捷键配置目录。"; return false; }
    static unsigned serial{};
    const auto temporary = path.wstring() + L".tmp-" + std::to_wstring(GetCurrentProcessId()) + L"-" +
        std::to_wstring(GetTickCount64()) + L"-" + std::to_wstring(++serial);
    HANDLE file = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) { error = L"无法创建临时配置文件。"; return false; }
    const std::string data = "[Hotkeys]\r\nVersion=1\r\nToggleVirtualKey=" + std::to_string(key) + "\r\n";
    DWORD written{};
    const bool flushed = WriteFile(file, data.data(), static_cast<DWORD>(data.size()), &written, nullptr) &&
        written == data.size() && FlushFileBuffers(file);
    const bool closed = CloseHandle(file) != FALSE;
    const bool committed = flushed && closed && MoveFileExW(temporary.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
    if (!committed) {
        DeleteFileW(temporary.c_str()); // Only the exact file created above.
        error = L"无法保存快捷键配置，请检查目录是否可写。";
    }
    return committed;
}
}
