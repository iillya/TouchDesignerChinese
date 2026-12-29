#pragma once
// Bounded immutable snapshots and factory schemas; no host pointers or patching.
#include <windows.h>
#include <filesystem>
#include <fstream>
#include <set>
#include <string>
#include <string_view>

namespace TDCHResources {
inline bool readSnapshot(std::istream& input, size_t size, std::string& output) {
    // One extra byte detects a file growing after its size was checked. Never
    // let getline/iterators allocate to the size of a changing resource.
    std::string snapshot(size + 1, '\0');
    input.read(snapshot.data(), static_cast<std::streamsize>(snapshot.size()));
    if (input.bad() || input.gcount() != static_cast<std::streamsize>(size)) return false;
    snapshot.resize(size);
    output.swap(snapshot);
    return true;
}
inline bool readResource(const std::filesystem::path& path, uintmax_t maximum, std::string& output) {
    std::error_code error;
    const auto size = std::filesystem::file_size(path, error);
    if (error || !size || size > maximum) return false;
    std::ifstream input(path, std::ios::binary);
    return input && readSnapshot(input, static_cast<size_t>(size), output);
}
inline bool loadFactorySchemas(const std::filesystem::path& path, std::set<std::string, std::less<>>& schemas) {
    std::set<std::string, std::less<>> parsed;
    std::string snapshot;
    if (!readResource(path, 16 * 1024 * 1024, snapshot)) return false;
    auto lines = std::string_view(snapshot);
    const auto nextLine = [](std::string_view& rest) {
        const auto end = rest.find('\n');
        auto line = rest.substr(0, end);
        rest.remove_prefix(end == rest.npos ? rest.size() : end + 1);
        // Git can check out this text resource with Windows line endings.
        if (end != rest.npos && !line.empty() && line.back() == '\r') line.remove_suffix(1);
        return line;
    };
    if (nextLine(lines) != "TDCH_FACTORY_UI_V1") return false;
    while (!lines.empty()) {
        const auto line = nextLine(lines);
        if (line.empty() || line.size() > 131072 || line.size() % 2 || parsed.size() >= 4096) return false;
        std::string schema;
        schema.reserve(line.size() / 2);
        for (size_t index = 0; index < line.size(); index += 2) {
            unsigned value = 0;
            for (size_t digit = index; digit < index + 2; ++digit) {
                const char ch = line[digit];
                if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) return false;
                value = value * 16 + static_cast<unsigned>(ch <= '9' ? ch - '0' : ch - 'a' + 10);
            }
            schema.push_back(static_cast<char>(value));
        }
        size_t offset = 0, fields = 0;
        std::string_view previousKey;
        while (offset < schema.size()) {
            size_t length = 0, digits = 0;
            while (offset < schema.size() && schema[offset] >= '0' && schema[offset] <= '9') {
                length = length * 10 + static_cast<size_t>(schema[offset++] - '0');
                if (++digits > 5 || length > 4096) return false;
            }
            if (!digits || offset == schema.size() || schema[offset++] != ':' || length > schema.size() - offset ||
                (!(fields % 2) && length > 1024) || fields >= 8192)
                return false;
            const auto field = std::string_view(schema).substr(offset, length);
            if (field.find('\0') != std::string::npos || (!length && !(fields % 2)) ||
                (length && !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, field.data(),
                                               static_cast<int>(length), nullptr, 0))) return false;
            if (!(fields % 2)) {
                if (!previousKey.empty() && field <= previousKey) return false;
                previousKey = field;
            }
            ++fields;
            offset += length;
        }
        if (!fields || fields % 2 || !parsed.emplace(std::move(schema)).second) return false;
    }
    if (parsed.empty()) return false;
    schemas.swap(parsed);
    return true;
}
}
