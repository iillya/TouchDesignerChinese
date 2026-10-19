#pragma once
#include <cstddef>
#include <cstring>
#include <string_view>
#include <vector>

namespace TDSignatures {
inline std::vector<int> pattern(std::string_view value) {
    const auto space = [](char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == '\v' || c == '\f'; };
    const auto hex = [](char c) -> int {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        return c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
    };
    std::vector<int> result;
    for (size_t i = 0; i < value.size();) {
        if (space(value[i])) { ++i; continue; }
        if (i + 2 > value.size() || (i + 2 < value.size() && !space(value[i + 2]))) return {};
        if (value[i] == '?' && value[i + 1] == '?') result.push_back(-1);
        else {
            const int high = hex(value[i]), low = hex(value[i + 1]);
            if (high < 0 || low < 0) return {};
            result.push_back(high * 16 + low);
        }
        i += 2;
    }
    return result;
}
// Search the longest fixed run first. Still verify every byte and reject
// ambiguous matches; wildcards never weaken the minimum signature boundary.
inline const unsigned char* unique(const unsigned char* data, size_t size, const std::vector<int>& pattern) {
    if (!data || pattern.size() < 32 || pattern.front() < 0 || pattern.size() > size) return nullptr;
    size_t anchor = 0, length = 0;
    for (size_t start = 0; start < pattern.size();) {
        if (pattern[start] < 0) { ++start; continue; }
        size_t end = start + 1;
        while (end < pattern.size() && pattern[end] >= 0) ++end;
        if (end - start > length) { anchor = start; length = end - start; }
        start = end;
    }
    std::vector<unsigned char> literal;
    literal.reserve(length);
    for (size_t i = 0; i < length; ++i) literal.push_back(static_cast<unsigned char>(pattern[anchor + i]));
    const auto last = data + size - pattern.size() + anchor;
    auto cursor = data + anchor;
    const unsigned char* found = nullptr;
    while (cursor <= last) {
        const auto hit = static_cast<const unsigned char*>(std::memchr(cursor, literal.front(), last - cursor + 1));
        if (!hit) break;
        if (!std::memcmp(hit, literal.data(), length)) {
            const auto candidate = hit - anchor;
            bool matches = true;
            for (size_t i = 0; i < pattern.size(); ++i)
                if (pattern[i] >= 0 && candidate[i] != pattern[i]) { matches = false; break; }
            if (matches) {
                if (found) return nullptr;
                found = candidate;
            }
        }
        cursor = hit + 1;
    }
    return found;
}
}
