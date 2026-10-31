#pragma once
#include <list>
#include <map>
#include <string>
#include <string_view>

namespace tdch {
// One cache per display thread and qualification scope. Empty results are
// cached too. Evict only the least recently used entry, never the whole menu
// working set. Index views borrow stable list keys; clear the index first.
template<size_t Capacity = 2048> class DisplayCache {
    static_assert(Capacity > 0, "cache requires a positive capacity");
    using Entries = std::list<std::pair<std::string, std::string>>;
    Entries entries_;
    std::map<std::string_view, typename Entries::iterator, std::less<>> index_;
public:
    DisplayCache() = default;
    DisplayCache(const DisplayCache&) = delete;
    DisplayCache& operator=(const DisplayCache&) = delete;
    const std::string* find(std::string_view key) {
        const auto found = index_.find(key);
        if (found == index_.end()) return nullptr;
        entries_.splice(entries_.begin(), entries_, found->second);
        return &found->second->second;
    }
    void put(std::string_view key, const std::string& value) {
        const auto found = index_.find(key);
        if (found != index_.end()) {
            found->second->second = value;
            entries_.splice(entries_.begin(), entries_, found->second);
            return;
        }
        entries_.emplace_front(std::string(key), value);
        try { index_.emplace(entries_.front().first, entries_.begin()); }
        catch (...) { entries_.pop_front(); throw; }
        if (entries_.size() > Capacity) {
            index_.erase(std::string_view(entries_.back().first));
            entries_.pop_back();
        }
    }
    void clear() { index_.clear(); entries_.clear(); }
    size_t size() const { return entries_.size(); }
};
}
