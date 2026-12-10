#pragma once

#include <cmath>
#include <cstdint>
#include <utility>

struct ImDrawList;
struct ImVec2;

namespace dpad_toggle_shortcut {

struct State {
    std::int64_t finger = 0;
    bool active = false, pressed = false;
};

enum class Phase { Down, Move, Up, Cancel };

inline bool hit(float x, float y, float cx, float cy, float radius) {
    const float dx = x - cx, dy = y - cy;
    return radius > 0 && dx * dx + dy * dy <= radius * radius;
}

template <class Toggle>
bool event(State& state, Phase phase, std::int64_t finger, float x, float y, float cx, float cy, float radius,
           bool enabled, Toggle&& toggle) {
    if (phase == Phase::Down) {
        if (state.active || !enabled || !hit(x, y, cx, cy, radius)) return false;
        state.finger = finger, state.active = state.pressed = true;
        return true;
    }
    if (!state.active || state.finger != finger) return false;
    const bool inside = enabled && hit(x, y, cx, cy, radius);
    if (phase == Phase::Move) {
        state.pressed = inside;
        return true;
    }
    const bool activate = phase == Phase::Up && state.pressed && inside;
    state = {};
    if (activate) std::forward<Toggle>(toggle)();
    return true;
}

void draw(ImDrawList* list, ImVec2 center, float radius, bool dpad_on, bool pressed, float opacity);

}  // namespace dpad_toggle_shortcut
