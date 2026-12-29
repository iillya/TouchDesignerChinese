#pragma once
// Adapted from NukeChinese/source/translation_templates.h. No Qt dependency:
// anchored literal segments replace regex; capture search has a work budget.
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <vector>

namespace TDTemplates {
struct Part { std::wstring literal; int capture{}; };
inline bool split(std::wstring_view text, std::vector<Part>& parts, std::map<int, int>& counts) {
    size_t offset = 0;
    for (size_t i = 0; i < text.size(); ++i) {
        if (text[i] != L'%' || i + 1 == text.size() || text[i + 1] < L'1' || text[i + 1] > L'9') continue;
        size_t end = i + 2;
        int capture = text[i + 1] - L'0';
        if (end < text.size() && text[end] >= L'0' && text[end] <= L'9') capture = capture * 10 + text[end++] - L'0';
        if (end < text.size() && text[end] >= L'0' && text[end] <= L'9') return false;
        parts.push_back({std::wstring(text.substr(offset, i - offset)), capture});
        ++counts[capture]; offset = end; i = end - 1;
    }
    parts.push_back({std::wstring(text.substr(offset)), 0});
    return !counts.empty();
}
class Catalog {
    struct Entry { std::vector<Part> source, target; bool undo{}, timestamp{}; };
    std::map<std::wstring, std::vector<Entry>, std::less<>> buckets_;
    std::set<size_t> lengths_;
    static bool captureValid(std::wstring_view text, const Entry& entry) {
        if (text.empty() || text.size() > 256u) return false;
        if (entry.timestamp) {
            // The main status line has a leading clock, not an arbitrary name
            // or path. Keep the exception tied to its complete sentence.
            if (text.size() != 8 || text[2] != L':' || text[5] != L':') return false;
            for (size_t i : {0u, 1u, 3u, 4u, 6u, 7u}) if (text[i] < L'0' || text[i] > L'9') return false;
            if ((text[0] - L'0') * 10 + text[1] - L'0' > 23 ||
                (text[3] - L'0') * 10 + text[4] - L'0' > 59 ||
                (text[6] - L'0') * 10 + text[7] - L'0' > 59) return false;
        } else if (entry.undo) {
            int words = 0; bool first = true;
            for (auto c : text) {
                if (c == L' ') { if (first || ++words > 5) return false; first = true; continue; }
                if (first) { if (!(c == L'_' || (c >= L'A' && c <= L'Z') || (c >= L'a' && c <= L'z'))) return false; first = false; }
                else if (!(c == L'_' || (c >= L'A' && c <= L'Z') || (c >= L'a' && c <= L'z') || (c >= L'0' && c <= L'9'))) return false;
            }
            if (first) return false;
        } else {
            for (auto c : text) if (c == L'\r' || c == L'\n' || c == L'<' || c == L'>') return false;
        }
        return true;
    }
    static bool match(const Entry& entry, std::wstring_view text, size_t index, size_t offset,
                      std::map<int, std::wstring>& captures, int& budget, std::wstring& result, bool& ambiguous) {
        if (--budget < 0) return false;
        const auto& part = entry.source[index];
        if (text.substr(offset, part.literal.size()) != part.literal) return false;
        offset += part.literal.size();
        if (!part.capture) {
            if (offset != text.size()) return false;
            std::wstring candidate;
            for (const auto& output : entry.target) {
                candidate += output.literal;
                if (output.capture) candidate += captures.at(output.capture);
            }
            if (!result.empty() && result != candidate) ambiguous = true;
            else result = std::move(candidate);
            return true;
        }
        const auto existing = captures.find(part.capture);
        if (existing != captures.end()) {
            if (text.substr(offset, existing->second.size()) != existing->second) return false;
            return match(entry, text, index + 1, offset + existing->second.size(), captures, budget, result, ambiguous);
        }
        const auto& next = entry.source[index + 1].literal;
        bool matched = false;
        for (size_t length = 1; length <= 256u && offset + length <= text.size(); ++length) {
            if (--budget < 0) return false;
            if (text.substr(offset + length, next.size()) != next) continue;
            const auto value = text.substr(offset, length);
            if (!captureValid(value, entry)) continue;
            captures[part.capture] = value;
            if (match(entry, text, index + 1, offset + length, captures, budget, result, ambiguous)) matched = true;
            captures.erase(part.capture);
            if (ambiguous || budget < 0) break;
        }
        return matched;
    }
public:
    void clear() { buckets_.clear(); lengths_.clear(); }
    void add(const std::wstring& source, const std::wstring& target) {
        if (source.size() > 1024 || source.find(L'\n') != source.npos) return;
        Entry entry;
        entry.undo = (source == L"Undo %1" && target == L"撤销 %1") || (source == L"Redo %1" && target == L"重做 %1");
        entry.timestamp = source == L"%1 Load errors." && target == L"%1 加载错误。";
        if (source.find_first_of(L"<>") != source.npos) return;
        static const std::vector<std::wstring_view> allowed = {
            L"When ", L"Show ", L"Select ", L"Would you like ", L"Are you sure ", L"Unable to ", L"Could not ", L"Cannot ",
            L"A ", L"An ", L"At least ", L"The ", L"This ", L"Load ", L"Save ", L"Loading ", L"Saving ", L"Create ",
            L"Creates ", L"Delete ", L"Remove ", L"Please ", L"Error ", L"File ", L"File: ", L"Script ", L"Participate ",
            L"Locate ", L"Choose ", L"Not enough ", L"Filter Weights ", L"Restore ", L"Undock ", L"Open in "};
        bool permitted = entry.undo || entry.timestamp;
        for (auto prefix : allowed) if (source.compare(0, prefix.size(), prefix) == 0) permitted = true;
        if (!permitted) return;
        std::map<int, int> sourceCounts, targetCounts;
        if (!split(source, entry.source, sourceCounts) || !split(target, entry.target, targetCounts) || sourceCounts != targetCounts || sourceCounts.size() > 4u) return;
        if (entry.timestamp && sourceCounts != std::map<int, int>{{1, 1}}) return;
        const auto& prefix = entry.source.front().literal;
        if (!entry.timestamp && prefix.size() < (entry.undo ? 3u : 8u)) return;
        size_t literals = 0;
        for (size_t i = 0; i < entry.source.size(); ++i) {
            literals += entry.source[i].literal.size();
            if (i && entry.source[i].capture && entry.source[i].literal.empty()) return;
        }
        if (literals < 18 && !entry.undo && !entry.timestamp) return;
        buckets_[prefix].push_back(std::move(entry)); lengths_.insert(prefix.size());
    }
    std::wstring translate(std::wstring_view text) const {
        if (text.size() > 2048) return {};
        std::wstring result;
        int candidates = 0, budget = 10000;
        for (auto length : lengths_) {
            if (length > text.size()) continue;
            auto bucket = buckets_.find(text.substr(0, length));
            if (bucket == buckets_.end()) continue;
            candidates += static_cast<int>(bucket->second.size());
            if (candidates > 32) return {};
            for (const auto& entry : bucket->second) {
                std::map<int, std::wstring> captures;
                std::wstring candidate;
                bool ambiguous = false;
                const bool found = match(entry, text, 0, 0, captures, budget, candidate, ambiguous);
                if (budget < 0 || ambiguous) return {};
                if (!found) continue;
                if (!result.empty() && result != candidate) return {};
                result = candidate;
            }
        }
        return result;
    }
};
}
