#include "../native/display_cache.h"
#include <iostream>
#include <cstdlib>
int checks{};
void check(bool value) { ++checks; if (!value) std::exit(1); }
int main() {
    tdch::DisplayCache<3> cache;
    std::string borrowed = "first";
    cache.put(borrowed, "translated"); borrowed.assign(1000, 'x');
    check(cache.find("first") && *cache.find("first") == "translated");
    cache.put("empty", ""); cache.put("third", "3");
    check(cache.find("empty") && cache.find("empty")->empty());
    check(cache.find("first") != nullptr);
    cache.put("fourth", "4");
    check(!cache.find("third") && cache.find("first") && cache.find("empty") && cache.size() == 3);
    cache.put("first", "updated");
    check(*cache.find("first") == "updated" && cache.size() == 3);
    bool hotRetained = true, bounded = true;
    for (int i = 0; i < 10000; ++i) {
        const auto* hot = cache.find("first");
        hotRetained = hotRetained && hot && *hot == "updated";
        cache.put("new-" + std::to_string(i), "");
        bounded = bounded && cache.size() == 3;
    }
    check(hotRetained); check(bounded);
    cache.clear(); check(cache.size() == 0 && !cache.find("first"));
    tdch::DisplayCache<1> singleton;
    singleton.put("a", "a"); singleton.put("b", "b");
    check(!singleton.find("a") && singleton.find("b") && singleton.size() == 1);
    std::cout << checks << " display cache ownership/recency/negative-result checks passed\n";
}
