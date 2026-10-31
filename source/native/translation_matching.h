#pragma once
// Adapted from NukeChinese/source/translation_matching.h, without Qt.
// Same ambiguity rules, critical-word guard, threshold and work limits.
#include <algorithm>
#include <array>
#include <cmath>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace TDMatching {
inline bool space(wchar_t c) {
    return (c >= 9 && c <= 13) || c == 32 || c == 0x85 || c == 0xa0 || c == 0x1680 ||
        (c >= 0x2000 && c <= 0x200a) || c == 0x2028 || c == 0x2029 || c == 0x202f || c == 0x205f || c == 0x3000;
}
inline std::wstring normalize(std::wstring_view source) {
    std::wstring result;
    bool pending = false;
    for (auto c : source) {
        if ((c >= 0xff10 && c <= 0xff19) || (c >= 0xff21 && c <= 0xff3a) || (c >= 0xff41 && c <= 0xff5a)) c -= 0xfee0;
        if (space(c)) { pending = !result.empty(); continue; }
        if (pending) result += L' ';
        pending = false;
        if (c >= L'A' && c <= L'Z') c += L'a' - L'A';
        result += c;
    }
    return result;
}
inline std::wstring nameKey(std::wstring_view text) {
    if (text.size() > 64) return {};
    std::wstring key;
    for (auto c : text) {
        if (c >= L'a' && c <= L'z') key += c;
        else if (c != L' ' && c != L'_' && c != L'-') return {};
    }
    return key.size() >= 3 ? key : std::wstring{};
}
inline bool eligible(std::wstring_view text) {
    if (text.size() <= 5 || text.size() > 192) return false;
    int letters = 0;
    for (auto c : text) {
        if (c >= L'a' && c <= L'z') ++letters;
        else if (!(c >= L'0' && c <= L'9') && c != L' ' && c != L'_' && c != L'-') return false;
    }
    return letters > 5;
}
inline std::wstring signature(std::wstring_view text) {
    static const std::vector<std::wstring_view> critical = {
        L"enable", L"enabled", L"disable", L"disabled", L"on", L"off", L"not", L"no", L"with", L"without", L"true", L"false",
        L"input", L"output", L"minimum", L"maximum", L"min", L"max", L"left", L"right", L"up", L"down", L"before", L"after",
        L"include", L"exclude", L"add", L"remove", L"upper", L"lower", L"high", L"low", L"front", L"back", L"forward",
        L"backward", L"show", L"hide", L"more", L"less", L"increase", L"decrease", L"positive", L"negative"};
    std::wstring result;
    size_t start = 0;
    for (size_t end = 0; end <= text.size(); ++end) {
        if (end != text.size() && text[end] != L' ' && text[end] != L'_' && text[end] != L'-') continue;
        const auto word = text.substr(start, end - start);
        if (std::find(critical.begin(), critical.end(), word) != critical.end()) { result += word; result += L'|'; }
        start = end + 1;
    }
    bool inNumber = false;
    for (size_t i = 0; i < text.size(); ++i) {
        const auto c = text[i];
        if (c >= L'0' && c <= L'9') {
            if (!inNumber) { result += L'#'; if (i && text[i - 1] == L'-') result += L'-'; }
            result += c; inNumber = true;
        } else inNumber = false;
    }
    return result;
}
inline std::vector<unsigned> grams(std::wstring_view text) {
    std::vector<unsigned> result;
    for (size_t i = 2; i < text.size(); ++i)
        result.push_back((unsigned(text[i - 2]) << 16) | (unsigned(text[i - 1]) << 8) | unsigned(text[i]));
    std::sort(result.begin(), result.end());
    result.erase(std::unique(result.begin(), result.end()), result.end());
    return result;
}
struct Result { bool decided = false; std::wstring translation; };
inline bool technicalIdentifier(std::wstring_view text) {
    // Operator-family and protocol identifiers are case-sensitive names.
    // TOP must never fall through case folding into the positional word Top.
    static constexpr std::wstring_view identifiers[] = {
        L"TOP", L"CHOP", L"SOP", L"DAT", L"MAT", L"COMP", L"POP", L"GLSL",
        L"GPU", L"CPU", L"RGB", L"RGBA", L"HSV", L"XYZ", L"UV", L"NDI",
        L"MIDI", L"OSC", L"ASIO", L"TCP", L"UDP", L"JSON", L"XML", L"FBX", L"USD"};
    return std::find(std::begin(identifiers), std::end(identifiers), text) != std::end(identifiers);
}
class Catalog {
    struct Entry { std::wstring text, translation, guard; };
    std::map<std::wstring, std::wstring, std::less<>> normalized_, names_;
    std::map<unsigned, std::vector<int>> postings_;
    std::vector<Entry> entries_;
    static void insert(std::map<std::wstring, std::wstring, std::less<>>& map, const std::wstring& key, const std::wstring& value) {
        if (key.empty()) return;
        auto entry = map.emplace(key, value);
        if (!entry.second && entry.first->second != value) entry.first->second.clear();
    }
public:
    void clear() { normalized_.clear(); names_.clear(); postings_.clear(); entries_.clear(); }
    void add(const std::wstring& source, const std::wstring& target) {
        if (source.empty() || target.empty()) return;
        auto key = normalize(source);
        insert(normalized_, key, target); insert(names_, nameKey(key), target);
    }
    void finalize() {
        postings_.clear(); entries_.clear();
        for (const auto& pair : normalized_) {
            if (!eligible(pair.first)) continue;
            const int id = static_cast<int>(entries_.size());
            entries_.push_back({pair.first, pair.second, signature(pair.first)});
            for (auto gram : grams(pair.first)) postings_[gram].push_back(id);
        }
    }
    Result equivalent(std::wstring_view source) const {
        if (technicalIdentifier(source)) return {true, std::wstring(source)};
        const auto key = normalize(source);
        auto item = normalized_.find(key);
        if (item != normalized_.end()) return {true, item->second};
        item = names_.find(nameKey(key));
        return item == names_.end() ? Result{} : Result{true, item->second};
    }
    std::wstring fuzzy(std::wstring_view source) const {
        if (technicalIdentifier(source)) return {};
        const auto key = normalize(source);
        if (!eligible(key)) return {};
        constexpr int threshold = 90, margin = 5, floor = threshold - margin;
        const auto guard = signature(key);
        const auto queryGrams = grams(key);
        // Each posting contains an id once. Count shared grams directly rather
        // than allocating and sorting up to 200,000 repeated candidate ids.
        std::vector<unsigned> hits(entries_.size());
        std::vector<int> ids;
        size_t visited = 0;
        const int n = static_cast<int>(key.size());
        for (auto gram : queryGrams) {
            auto item = postings_.find(gram);
            if (item == postings_.end()) continue;
            visited += item->second.size();
            if (visited > 200000) return {};
            for (int id : item->second) {
                const int m = static_cast<int>(entries_[static_cast<size_t>(id)].text.size());
                if (std::abs(n - m) <= (100 - floor) * std::max(n, m) / 100 &&
                    hits[static_cast<size_t>(id)]++ == 0) ids.push_back(id);
            }
        }
        std::sort(ids.begin(), ids.end());
        std::vector<int> candidates;
        for (int id : ids) {
            const int maximum = std::max(n, static_cast<int>(entries_[static_cast<size_t>(id)].text.size()));
            const int limit = (100 - floor) * maximum / 100;
            const int required = std::max(1, static_cast<int>(queryGrams.size()) - 3 * limit);
            if (hits[static_cast<size_t>(id)] >= static_cast<unsigned>(required)) candidates.push_back(id);
        }
        if (candidates.size() > 8192) return {};
        double best = -1, second = -1;
        std::wstring winner;
        int cells = 0;
        for (int id : candidates) {
            const auto& entry = entries_[static_cast<size_t>(id)];
            const int m = static_cast<int>(entry.text.size()), maximum = std::max(n, m), limit = (100 - floor) * maximum / 100;
            if (m <= 0 || m > 192) continue;
            if (std::abs(n - m) > limit || entry.guard != guard) continue;
            std::array<int, 193> previous{}, current{};
            for (int j = 0; j <= m; ++j) previous[j] = j;
            bool rejected = false;
            for (int i = 1; i <= n; ++i) {
                current.fill(limit + 1); current[0] = i;
                int minimum = limit + 1;
                for (int j = std::max(1, i - limit); j <= std::min(m, i + limit); ++j) {
                    if (++cells > 1000000) return {};
                    current[j] = std::min({previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (key[i - 1] == entry.text[j - 1] ? 0 : 1)});
                    minimum = std::min(minimum, current[j]);
                }
                previous.swap(current);
                if (minimum > limit) { rejected = true; break; }
            }
            if (rejected) continue;
            const auto distance = previous.at(static_cast<size_t>(m));
            if (distance > limit) continue;
            const double score = 100.0 * (maximum - distance) / maximum;
            if (score > best) { if (entry.translation != winner) second = best; best = score; winner = entry.translation; }
            else if (entry.translation != winner) second = std::max(second, score);
        }
        return best > threshold && (second < 0 || best - second >= margin) ? winner : std::wstring{};
    }
};
}
