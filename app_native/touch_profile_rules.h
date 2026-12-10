#pragma once

#include <cstddef>

namespace touch_profile_rules {
constexpr bool valid_weapon(int weapon) { return weapon >= 0 && weapon < 15 && weapon != 5 && weapon != 6; }

template <std::size_t N> constexpr int first_profile_for_weapon(const int (&bindings)[N], int weapon) {
    if (!valid_weapon(weapon)) return -1;
    for (std::size_t i = 0; i < N; ++i)
        if (bindings[i] == weapon) return static_cast<int>(i) + 1;
    return -1;
}

template <std::size_t N> constexpr int profile_for_weapon_or_current(const int (&bindings)[N], int weapon, int current) {
    const int match = first_profile_for_weapon(bindings, weapon);
    return match > 0 ? match : current;
}

static_assert(valid_weapon(0) && valid_weapon(14) && !valid_weapon(-1) && !valid_weapon(5) && !valid_weapon(6));
static_assert(first_profile_for_weapon({-1, 4, 10}, 4) == 2);
static_assert(first_profile_for_weapon({-1, 4, 10}, 8) == -1);
static_assert(first_profile_for_weapon({-1, 4, 10}, 5) == -1);
static_assert(profile_for_weapon_or_current({-1, 4, 10}, 4, 1) == 2);
static_assert(profile_for_weapon_or_current({-1, 4, 10}, 8, 3) == 3);
static_assert(profile_for_weapon_or_current({-1, 4, 10}, 5, 3) == 3);
}  // namespace touch_profile_rules
