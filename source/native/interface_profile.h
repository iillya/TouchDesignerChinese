#pragma once
#include <cstddef>

namespace TDInterfaces {
constexpr size_t count = 84;
constexpr size_t structuralCount = 12;
inline bool structural(size_t role) {
    switch (role) {
    case 13: case 27: case 29: case 30: case 38: case 48:
    case 53: case 63: case 64: case 65: case 66: case 70: return true;
    default: return false;
    }
}
}
