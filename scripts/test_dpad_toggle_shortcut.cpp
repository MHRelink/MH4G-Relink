#include "../app_native/dpad_toggle_shortcut.h"

#include <cassert>

int main() {
    using dpad_toggle_shortcut::Phase;
    using dpad_toggle_shortcut::State;

    State state;
    int toggles = 0;
    auto toggle = [&] { ++toggles; };

    assert(dpad_toggle_shortcut::event(state, Phase::Down, 7, 50, 50, 50, 50, 10, true, toggle));
    assert(state.pressed);
    assert(dpad_toggle_shortcut::event(state, Phase::Move, 7, 70, 50, 50, 50, 10, true, toggle));
    assert(!state.pressed);
    assert(dpad_toggle_shortcut::event(state, Phase::Up, 7, 70, 50, 50, 50, 10, true, toggle));
    assert(toggles == 0);
    assert(!state.active && !state.pressed);

    assert(!dpad_toggle_shortcut::event(state, Phase::Down, 8, 50, 50, 50, 50, 0, true, toggle));
    assert(!dpad_toggle_shortcut::event(state, Phase::Down, 8, 50, 50, 50, 50, 10, false, toggle));
    assert(toggles == 0);

    assert(dpad_toggle_shortcut::event(state, Phase::Down, 9, 50, 50, 50, 50, 10, true, toggle));
    assert(!dpad_toggle_shortcut::event(state, Phase::Up, 10, 50, 50, 50, 50, 10, true, toggle));
    assert(state.finger == 9);
    assert(dpad_toggle_shortcut::event(state, Phase::Cancel, 9, 50, 50, 50, 50, 10, true, toggle));
    assert(!state.active && !state.pressed && toggles == 0);

    assert(dpad_toggle_shortcut::event(state, Phase::Down, -11, 50, 50, 50, 50, 10, true, toggle));
    assert(dpad_toggle_shortcut::event(state, Phase::Up, -11, 50, 50, 50, 50, 10, true, toggle));
    assert(toggles == 1);
}
