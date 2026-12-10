#!/usr/bin/env python3
"""Exercise the actual layout parser on the host; no SDL, Android device or game data."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from test_jpn_files import block

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = (ROOT / "app_native/touch.cpp").read_text(encoding="utf-8")
    panel = (ROOT / "app_native/settings_panel.cpp").read_text(encoding="utf-8")

    def declaration(signature):
        start = source.index(signature)
        equals = source.find("=", start, source.index("\n", start))
        if equals >= 0 and source[equals + 1:].lstrip().startswith("{"):
            opening = source.index("{", equals)
            return source[start:opening] + block(source[opening:], "{") + ";"
        return source[start:source.index(";", start) + 1]

    declarations = [
        "const uint64_t BTN_A =", "const char *const TB_KEY[", "const bool TB_DEFAULT[",
        "Settings g_set;", "const float EPANEL_MIN =", "EditPanel g_epanel;",
        "const int COMBOS =", "uint64_t g_combo[", "const struct { const char *name; uint64_t bit; } COMBO_NAMES[]",
        "const char *const HUD_KEY[", "const int HUD_V =", "const float HUD_K_MIN =",
        "const int C_LAID =", "const Def DEFS[", "constexpr int g_style =", "constexpr int g_kind =",
        "constexpr int g_ranged =", "const int IMAGE_NAME =", "const float ITEM_ZONE_MIN =",
        "const int PROFILES_N =", "const int HUD_N =", "const struct { int c; float x, y; } EMU_PLACES[]",
        "const size_t PROFILE_NAME_MAX =", "const char *const CONTROLS_KEY[",
        "bool g_profile_auto_enabled =", "std::string g_layout_path =",
    ]
    bodies = [
        "enum { TOUCH_AUTO", "enum { TB_ATTACKS", "struct Settings {", "struct EditPanel {",
        "enum Ctl {", "enum Icon {", "struct Def {", "enum { STYLE_PILL", "enum { KIND_OURS", "struct Layout {",
    ]
    functions = ["bool show(", "uint64_t combo_mask(", "std::string combo_text(", "void epanel_line(", "void def_place(",
                 "Layout defaults(", "bool profile_name_clean(", "int ctl_by_key(", "bool read_text(",
                 "void parse_layout(", "bool load_layout(", "void write_layout_lines(", "void save_layout(",
                 "std::string hud_value(const float *v) {"]
    # Keep source order so declarations retain their real dependencies.
    pieces = [(source.index(s), declaration(s)) for s in declarations]
    pieces += [(source.index(s), block(source, s) + ";") for s in bodies]
    pieces += [(source.index(s), block(source, s)) for s in functions]

    host = (ROOT / "mh4n/native/include/mh4n/host.h").read_text(encoding="utf-8")
    pads = "\n".join(line for line in host.splitlines() if line.startswith("inline constexpr u32 kPad"))
    ui = (ROOT / "app_native/ui.h").read_text(encoding="utf-8")
    hud_parts = next(line.strip() for line in ui.splitlines() if "static const int HUD_PARTS =" in line)
    cpp = r'''
#include <algorithm>
#include <cassert>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include "touch_profile_rules.h"
namespace mh4n { using u32 = uint32_t; PADS }
struct UiGameState { HUD_PARTS };
const char *const EPANEL_NOTE = "";
std::string hud_value(const float *v);
ACTUAL_SOURCE
bool near(float a, float b) { return std::fabs(a - b) < .0001f; }
struct Geo { struct { float x, y; } c; float r; };
enum { F_NONE, F_BUTTON, F_STICK };
struct Finger { int kind = F_NONE, ctl = -1; bool done = false; };
struct State {
    bool visible = true, edit = false, menu = false;
    float w = 1920, h = 1080;
    Layout layout = defaults(), saved = layout;
    Finger f[4];
};
int placed_id = -1, covered_id = -1, under_id = -1;
Geo place(const Layout &l, int c, float w, float h) {
    placed_id = c;
    return {{l.x[c] * h, (1 - l.y[c]) * h}, DEFS[c].r * l.scale[c] * h};
}
bool covered(const Layout &, int c, float, float) { return c == covered_id; }
bool under_mpad(const Layout &, int c, float, float) { return c == under_id; }
int recomputes = 0, publishes = 0, profile_writes = 0;
void recompute_held(State &) { ++recomputes; }
void publish(const Layout &) { ++publishes; }
void hud_now(float (*hud)[HUD_V]) { hud[0][0] = 42; }
void profile_write(int n, const Layout &l, const float (*hud)[HUD_V]) {
    assert(n == l.profile && near(hud[0][0], 42));
    ++profile_writes;
}
ACTUAL_SHORTCUT
ACTUAL_TOGGLE
void shortcut_geometry() {
    State s;
    Geo original, moved;
    bool shown = false;
    g_set.show[TB_DPAD] = true;
    assert(dpad_shortcut_geo(s, &original, &shown) && shown && placed_id == C_DPAD_TOGGLE);
    s.layout.x[C_HDPAD] = .8f, s.layout.y[C_HDPAD] = .2f, s.layout.scale[C_HDPAD] = 0;
    covered_id = C_HDPAD;
    g_set.show[TB_DPAD] = false;
    assert(dpad_shortcut_geo(s, &moved, &shown) && !shown && placed_id == C_DPAD_TOGGLE);
    assert(near(original.c.x, moved.c.x) && near(original.c.y, moved.c.y) && near(original.r, moved.r));
    covered_id = C_DPAD_TOGGLE;
    assert(!dpad_shortcut_geo(s, &moved, &shown));
    covered_id = -1;
    s.menu = true, under_id = C_HDPAD;
    assert(dpad_shortcut_geo(s, &moved, &shown));
    under_id = C_DPAD_TOGGLE;
    assert(!dpad_shortcut_geo(s, &moved, &shown));
    s.menu = false;
    assert(dpad_shortcut_geo(s, &moved, &shown));
    under_id = -1;
    s.layout.kind = KIND_EMU, s.layout.off = 1ull << C_EDPAD;
    assert(dpad_shortcut_geo(s, &moved, &shown) && !shown);
    s.layout.off = 0;
    assert(dpad_shortcut_geo(s, &moved, &shown) && shown);
    s.layout.scale[C_DPAD_TOGGLE] = 0;
    assert(!dpad_shortcut_geo(s, &moved, &shown));
    s.layout.scale[C_DPAD_TOGGLE] = 1, s.edit = true;
    assert(!dpad_shortcut_geo(s, &moved, &shown));
    s.edit = false, s.visible = false;
    assert(!dpad_shortcut_geo(s, &moved, &shown));
    s.visible = true, s.h = 0;
    assert(!dpad_shortcut_geo(s, &moved, &shown));
}
void shortcut_toggle() {
    State s;
    s.f[0] = {F_BUTTON, C_HEAVY, false}, s.f[1] = {F_BUTTON, C_R, false};
    s.f[2] = {F_BUTTON, C_HDPAD, false}, s.f[3] = {F_STICK, C_HDPAD, false};
    g_set.show[TB_DPAD] = false;
    dpad_shortcut_toggle(s);
    assert(g_set.show[TB_DPAD] && !s.f[2].done && recomputes == 1);
    assert(!s.f[0].done && !s.f[1].done && !s.f[3].done && s.saved.off == s.layout.off);
    Layout reloaded;
    assert(load_layout(&reloaded) && g_set.show[TB_DPAD]);
    dpad_shortcut_toggle(s);
    assert(!g_set.show[TB_DPAD] && s.f[2].done && recomputes == 2);
    assert(!s.f[0].done && !s.f[1].done && !s.f[3].done);
    assert(load_layout(&reloaded) && !g_set.show[TB_DPAD] && publishes == 0 && profile_writes == 0);

    s.layout.kind = KIND_EMU, s.layout.off = (1ull << C_EA) | (1ull << C_EDPAD);
    s.f[2] = {F_BUTTON, C_EDPAD, false};
    dpad_shortcut_toggle(s);
    assert(s.layout.off == (1ull << C_EA) && !s.f[2].done && !g_set.show[TB_DPAD]);
    assert(recomputes == 3 && publishes == 1 && profile_writes == 1 && s.saved.off == s.layout.off);
    dpad_shortcut_toggle(s);
    assert(s.layout.off == ((1ull << C_EA) | (1ull << C_EDPAD)) && s.f[2].done);
    assert(!s.f[0].done && !s.f[1].done && !s.f[3].done && !g_set.show[TB_DPAD]);
    assert(recomputes == 4 && publishes == 2 && profile_writes == 2 && s.saved.off == s.layout.off);
}
void single(const Layout &l) {
    assert(l.style == STYLE_SEPARATE && l.kind == KIND_OURS);
}
int main(int argc, char **argv) {
    assert(argc == 2);
    static_assert(g_style == STYLE_SEPARATE && g_kind == KIND_OURS && g_ranged == 0);
    static_assert(C_DPAD_TOGGLE == 10 && C_STICK == 59 && C_TREE == 63 && C_COUNT == 64);
    assert(touch_profile_rules::valid_weapon(0) && touch_profile_rules::valid_weapon(14));
    for (int weapon : {-1, 5, 6, 15, 99}) assert(!touch_profile_rules::valid_weapon(weapon));
    int bindings[PROFILES_N] = {-1, 4, 10, 4, -1, -1, -1, -1, -1, -1};
    assert(touch_profile_rules::first_profile_for_weapon(bindings, 4) == 2);
    assert(touch_profile_rules::first_profile_for_weapon(bindings, 10) == 3);
    assert(touch_profile_rules::first_profile_for_weapon(bindings, 8) == -1);
    assert(touch_profile_rules::profile_for_weapon_or_current(bindings, 4, 7) == 2);
    assert(touch_profile_rules::profile_for_weapon_or_current(bindings, 8, 7) == 7);
    for (int invalid : {-1, 5, 6, 15})
        assert(touch_profile_rules::profile_for_weapon_or_current(bindings, invalid, 7) == 7);

    std::string clean;
    assert(profile_name_clean("  Bow layout  ", &clean) && clean == "Bow layout");
    assert(profile_name_clean(std::string(63, 'x'), &clean) && clean.size() == PROFILE_NAME_MAX);
    std::string chinese;
    for (int i = 0; i < 21; ++i) chinese += "\xE4\xB8\xAD";
    assert(chinese.size() == PROFILE_NAME_MAX && profile_name_clean(chinese, &clean));
    assert(!profile_name_clean(std::string(64, 'x'), &clean));
    assert(!profile_name_clean("bad\tname", &clean));
    assert(!profile_name_clean(std::string("bad\x7fname", 8), &clean));
    assert(profile_name_clean("   ", &clean) && clean.empty());

    Layout l = defaults();
    single(l);
    assert(l.profile == 1 && !l.profile_line && !l.has_combos && !l.has_hud);
    for (int i = 0; i < C_COUNT; ++i) {
        assert(near(l.x[i], DEFS[i].x) && near(l.y[i], DEFS[i].y));
        assert(near(l.scale[i], 1));
    }
    for (int k = 0; k < HUD_N; ++k) assert(near(l.hud[k][2], 1));
    parse_layout("", &l, true);
    single(l);
    assert(l.profile == 1 && !l.profile_line);
    assert(g_profile_auto_enabled);
    for (int b = 0; b < TB_COUNT; ++b) assert(g_set.show[b] == TB_DEFAULT[b]);
    shortcut_geometry();
    g_layout_path = argv[1];
    shortcut_toggle();
    for (int b = 0; b < TB_COUNT; ++b) g_set.show[b] = TB_DEFAULT[b];

    assert(ctl_by_key("dpad_toggle") == C_DPAD_TOGGLE && ctl_by_key("layout") == -1);
    Layout shortcut;
    parse_layout("layout 0.8 0.2 2\ndpad_hunt 0.7 0.3 1.8\n", &shortcut, false);
    assert(near(shortcut.x[C_DPAD_TOGGLE], .17f) && near(shortcut.y[C_DPAD_TOGGLE], .67f));
    assert(near(shortcut.scale[C_DPAD_TOGGLE], 1) && near(DEFS[C_DPAD_TOGGLE].r, .04f));
    parse_layout("dpad_toggle 0.23 0.72 1.3\ndpad_hunt 0.7 0.3 1.8\n", &shortcut, false);
    assert(near(shortcut.x[C_DPAD_TOGGLE], .23f) && near(shortcut.y[C_DPAD_TOGGLE], .72f));
    assert(near(shortcut.scale[C_DPAD_TOGGLE], 1.3f));
    parse_layout("dpad_toggle 0.23 0.72 1.3\ndpad_hunt 0.4 0.6 0.8\n", &shortcut, false);
    assert(near(shortcut.x[C_DPAD_TOGGLE], .23f) && near(shortcut.y[C_DPAD_TOGGLE], .72f));
    assert(near(shortcut.scale[C_DPAD_TOGGLE], 1.3f));
    assert(near(shortcut.x[C_HDPAD], .4f) && near(shortcut.scale[C_HDPAD], .8f));

    for (int old_style : {STYLE_PILL, STYLE_SEPARATE, STYLE_CORNER}) {
        std::string text = "attack_style " + std::to_string(old_style) + "\nlayout_kind 1\n";
        for (int b = TB_RANGED; b <= TB_AMMO; ++b)
            text += std::string("show_") + TB_KEY[b] + " 1\n";
        text += "profile 7\r\nheavy 0.24 0.52 1.4\nlight 0.41 0.28 0.8\n"
                "stick 0.36 0.31 1.2\nhold heavy\nhidden heavy\n"
                "dpad_toggle 0.23 0.72 1.3\ndpad_hunt 0.4 0.6 0.8\n"
                "combo 1 A+X\ncombo 2 -\ncombo 15 ZL+ZR\n"
                "hud_map 12 -8 1.25 1\nmonster_bars 0.75 0.2 1.5\n"
                "image heavy attack.png\nimage_knob stick.png\n"
                "editor_panel 0.35 0.4 0.8\nshow_dodge 0\n";
        parse_layout(text, &l, true);
        single(l);
        assert(l.profile == 7 && l.profile_line);
        assert(near(l.x[C_HEAVY], .24f) && near(l.y[C_HEAVY], .52f) && near(l.scale[C_HEAVY], 1.4f));
        assert(near(l.x[C_LIGHT], .41f) && near(l.y[C_LIGHT], .28f) && near(l.scale[C_LIGHT], .8f));
        assert(near(l.x[C_STICK], .36f) && near(l.y[C_STICK], .31f) && near(l.scale[C_STICK], 1.2f));
        assert(near(l.x[C_DPAD_TOGGLE], .23f) && near(l.y[C_DPAD_TOGGLE], .72f));
        assert(near(l.scale[C_DPAD_TOGGLE], 1.3f));
        assert(l.hold == (1ull << C_HEAVY) && l.off == 0);
        assert(l.has_combos && l.combo[0] == (BTN_A | BTN_X) && l.combo[1] == 0);
        assert(l.combo[14] == (BTN_ZL | BTN_ZR));
        assert(l.has_hud && near(l.hud[4][0], 12) && near(l.hud[4][1], -8));
        assert(near(l.hud[4][2], 1.25f) && near(l.hud[4][3], 1));
        assert(near(l.bars_x, .75f) && near(l.bars_y, .2f) && near(l.bars_k, 1.5f));
        assert(!std::strcmp(l.image[C_HEAVY], "attack.png") && !std::strcmp(l.knob, "stick.png"));
        assert(near(g_epanel.x, .35f) && near(g_epanel.y, .4f) && near(g_epanel.k, .8f));
        assert(!g_set.show[TB_DODGE]);
        for (int b = TB_RANGED; b <= TB_AMMO; ++b) assert(!g_set.show[b]);

        FILE *file = std::fopen(argv[1], "wb");
        assert(file);
        write_layout_lines(file, l, l.hud);
        assert(std::fclose(file) == 0);
        std::ifstream saved(argv[1]);
        const std::string text_saved((std::istreambuf_iterator<char>(saved)), {});
        assert(text_saved.find("attack_style 1\n") != std::string::npos);
        assert(text_saved.find("layout_kind 0\n") != std::string::npos);
        assert(text_saved.find("dpad_toggle 0.2300 0.7200 1.300\n") != std::string::npos);
        assert(text_saved.find("\nlayout ") == std::string::npos);
        Layout reloaded;
        parse_layout(text_saved, &reloaded, false);
        single(reloaded);
        assert(reloaded.profile == l.profile && reloaded.profile_line);
        assert(reloaded.hold == l.hold && reloaded.off == l.off);
        for (int i = 0; i < C_COUNT; ++i) {
            assert(near(reloaded.x[i], l.x[i]) && near(reloaded.y[i], l.y[i]));
            assert(near(reloaded.scale[i], l.scale[i]));
            assert(!std::strcmp(reloaded.image[i], l.image[i]));
        }
        assert(!std::strcmp(reloaded.knob, l.knob));
        for (int i = 0; i < COMBOS; ++i) assert(reloaded.combo[i] == l.combo[i]);
        for (int k = 0; k < HUD_N; ++k)
            for (int v = 0; v < HUD_V; ++v) assert(near(reloaded.hud[k][v], l.hud[k][v]));
        assert(near(reloaded.bars_x, l.bars_x) && near(reloaded.bars_y, l.bars_y));
        assert(near(reloaded.bars_k, l.bars_k));
    }

    for (int weapon = 0; weapon < 15; ++weapon) {
        parse_layout("profile_weapon " + std::to_string(weapon), &l, false);
        assert(l.profile_weapon == (touch_profile_rules::valid_weapon(weapon) ? weapon : -1));
    }
    parse_layout("profile 4\nprofile_name   Bow / Set  \nprofile_weapon 14\nauto_weapon_layout 0\n", &l, true);
    assert(l.profile == 4 && l.profile_name == "Bow / Set" && l.profile_weapon == 14);
    assert(!g_profile_auto_enabled);
    parse_layout("profile_name bad\tname\nprofile_weapon 6\nauto_weapon_layout -1\n", &l, true);
    assert(l.profile_name.empty() && l.profile_weapon == -1 && g_profile_auto_enabled);
    parse_layout("profile_weapon 14 trailing\nauto_weapon_layout 0\n", &l, true);
    assert(l.profile_weapon == -1 && !g_profile_auto_enabled);
    g_profile_auto_enabled = false;
    parse_layout("profile_name ignored\nprofile_weapon 4\nauto_weapon_layout 1\n", &l, false);
    assert(l.profile_name == "ignored" && l.profile_weapon == 4 && !g_profile_auto_enabled);

    parse_layout("profile 3\nprofile_name  Bound profile  \nprofile_weapon 4\nauto_weapon_layout 0\n",
                 &l, true);
    assert(l.profile_name == "Bound profile" && l.profile_weapon == 4);
    g_layout_path = argv[1];
    save_layout(l);
    std::string saved_settings;
    assert(read_text(g_layout_path, &saved_settings));
    assert(saved_settings.find("profile_name Bound profile") != std::string::npos);
    assert(saved_settings.find("profile_weapon 4") != std::string::npos);
    assert(saved_settings.find("auto_weapon_layout 0") != std::string::npos);
    Layout reloaded;
    assert(load_layout(&reloaded));
    assert(reloaded.profile_name == "Bound profile" && reloaded.profile_weapon == 4);
    assert(!g_profile_auto_enabled);

    g_profile_auto_enabled = true;
    save_layout(l);
    assert(read_text(g_layout_path, &saved_settings));
    assert(saved_settings.find("auto_weapon_layout 1") != std::string::npos);
    assert(load_layout(&reloaded) && g_profile_auto_enabled);
    l.profile_weapon = 6;
    save_layout(l);
    assert(read_text(g_layout_path, &saved_settings));
    assert(saved_settings.find("profile_weapon ") == std::string::npos);
    assert(load_layout(&reloaded) && reloaded.profile_weapon == -1);
    parse_layout("profile_name " + std::string(64, 'x') + "\nprofile_weapon 5\n", &reloaded, true);
    assert(reloaded.profile_name.empty() && reloaded.profile_weapon == -1);

    for (int slot : {1, PROFILES_N}) {
        parse_layout("profile " + std::to_string(slot), &l, false);
        assert(l.profile == slot && l.profile_line);
    }
    for (int slot : {0, PROFILES_N + 1}) {
        parse_layout("profile " + std::to_string(slot), &l, false);
        assert(l.profile == 1 && !l.profile_line);
    }
    parse_layout("combo_buttons 1 B+Y\ncombo_buttons 6 L+R\ncontrols on", &l, true);
    assert(!l.has_combos && l.combo[0] == (BTN_B | BTN_Y) && l.combo[5] == (BTN_L | BTN_R));
    assert(l.combo[6] == 0 && g_set.controls == TOUCH_ON);
    g_epanel = {.3f, .4f, .8f};
    g_set.show[TB_DODGE] = true;
    g_set.opacity = .7f;
    parse_layout("layout_kind 1\nattack_style 2\nshow_dodge 0\nshow_ranged 1\n"
                 "opacity 0.2\neditor_panel 0.1 0.2 0.6\ncombo_buttons 1 A\n", &l, false);
    single(l);
    assert(g_set.show[TB_DODGE] && !g_set.show[TB_RANGED] && near(g_set.opacity, .7f));
    assert(near(g_epanel.x, .3f) && near(g_epanel.y, .4f) && near(g_epanel.k, .8f));
    assert(l.combo[0] == (BTN_B | BTN_Y));
    std::puts("Touch buttons layout: metadata, auto-switch, independent d-pad shortcut and save/reload PASS");
}
'''.replace("PADS", pads).replace("HUD_PARTS", hud_parts).replace(
        "ACTUAL_SOURCE", "\n".join(piece for _, piece in sorted(pieces))).replace(
        "ACTUAL_SHORTCUT", block(source, "bool dpad_shortcut_geo(")).replace(
        "ACTUAL_TOGGLE", block(source, "void dpad_shortcut_toggle("))

    for retired in ("next_style(", "PA_NEW_EMU", "E_SET,", "E_SET ="):
        assert retired not in source, f"retired layout editor entry remains: {retired}"
    edit_button = re.sub(r"//[^\n]*|/\*.*?\*/", "", block(source, "void edit_button("), flags=re.DOTALL)
    assert re.search(r"\bcase\s+E_STYLE\s*:\s*break\s*;", edit_button), (
        "the read-only attack label must stop before the save/cancel dispatch")
    weapon_change = re.sub(r"//[^\n]*|/\*.*?\*/", "", block(
        source, "void profile_weapon_changed(const UiGameState &state) {"), flags=re.DOTALL)
    for required in ("state.place != Port::Hooks::GameState::PLACE_QUEST",
                     "!touch_profile_rules::valid_weapon(state.weapon)",
                     "!g_profile_auto_enabled || s.edit",
                     "touch_profile_rules::profile_for_weapon_or_current(bindings, state.weapon, s.layout.profile)",
                     "if (n != s.layout.profile) touch_profile_use(n)"):
        assert required in weapon_change, f"automatic weapon profile switching lost: {required}"
    for retired in ('touch_setting("attack_style")', "rows_controls_touch_20", 'armed("ps.emu"',
                    '"Bows and bowguns"', '"show_ranged"', '"show_fire"', '"show_second"',
                    '"show_aim"', '"show_ranged_special"', '"show_ammo"'):
        assert retired not in panel, f"retired settings entry remains: {retired}"

    compiler = shutil.which("g++") or "D:/Tools/msys64/ucrt64/bin/g++.exe"
    scratch = ROOT / "build"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="touch-buttons-layout-", dir=scratch) as temporary:
        work = Path(temporary)
        target, exe = work / "test.cpp", work / "test.exe"
        target.write_text(cpp, encoding="utf-8")
        env = dict(os.environ)
        env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
        subprocess.run([compiler, "-std=c++17", "-I", str(ROOT / "app_native"),
                        str(target), "-o", str(exe)], check=True, env=env)
        subprocess.run([str(exe), str(work / "saved-layout.txt")], check=True, env=env)


if __name__ == "__main__":
    main()
