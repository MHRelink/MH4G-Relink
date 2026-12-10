#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace touch_swipe {
enum class Direction { None, Left, Right, Up, Down };

struct Gesture {
    float x = 0, y = 0;
    uint64_t next_ns = 0;
};

inline void add(Gesture& gesture, float dx, float dy) {
    gesture.x += dx, gesture.y += dy;
}

inline Direction take(Gesture& gesture, float threshold, uint64_t now, uint64_t interval) {
    if (now < gesture.next_ns) return Direction::None;
    const float ax = std::fabs(gesture.x), ay = std::fabs(gesture.y);
    if (std::max(ax, ay) < threshold) return Direction::None;
    const bool across = ax > ay;
    float& axis = across ? gesture.x : gesture.y;
    const Direction direction = across ? (axis > 0 ? Direction::Right : Direction::Left)
                                       : (axis > 0 ? Direction::Down : Direction::Up);
    axis = std::clamp(axis - std::copysign(threshold, axis), -threshold, threshold);
    if (across) gesture.y = 0; else gesture.x = 0;
    gesture.next_ns = now + interval;
    return direction;
}
}  // namespace touch_swipe
