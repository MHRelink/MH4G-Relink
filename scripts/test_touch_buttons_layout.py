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
        "const char *const CONTROLS_KEY[",
    ]
    bodies = [
        "enum { TOUCH_AUTO", "enum { TB_ATTACKS", "struct Settings {", "struct EditPanel {",
        "enum Ctl {", "enum Icon {", "struct Def {", "enum { STYLE_PILL", "enum { KIND_OURS", "struct Layout {",
    ]
    functions = ["uint64_t combo_mask(", "std::string combo_text(", "void def_place(", "Layout defaults(",
                 "int ctl_by_key(", "void parse_layout(", "void write_layout_lines(",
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
namespace mh4n { using u32 = uint32_t; PADS }
struct UiGameState { HUD_PARTS };
std::string hud_value(const float *v);
ACTUAL_SOURCE
bool near(float a, float b) { return std::fabs(a - b) < .0001f; }
void single(const Layout &l) {
    assert(l.style == STYLE_SEPARATE && l.kind == KIND_OURS);
}
int main(int argc, char **argv) {
    assert(argc == 2);
    static_assert(g_style == STYLE_SEPARATE && g_kind == KIND_OURS && g_ranged == 0);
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
    for (int b = 0; b < TB_COUNT; ++b) assert(g_set.show[b] == TB_DEFAULT[b]);

    for (int old_style : {STYLE_PILL, STYLE_SEPARATE, STYLE_CORNER}) {
        std::string text = "attack_style " + std::to_string(old_style) + "\nlayout_kind 1\n";
        for (int b = TB_RANGED; b <= TB_AMMO; ++b)
            text += std::string("show_") + TB_KEY[b] + " 1\n";
        text += "profile 7\r\nheavy 0.24 0.52 1.4\nlight 0.41 0.28 0.8\n"
                "stick 0.36 0.31 1.2\nhold heavy\nhidden heavy\n"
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
    std::puts("Touch buttons layout: fixed A/X, legacy migration, save/reload, positions, combos, HUD and profile slots PASS");
}
'''.replace("PADS", pads).replace("HUD_PARTS", hud_parts).replace(
        "ACTUAL_SOURCE", "\n".join(piece for _, piece in sorted(pieces)))

    for retired in ("next_style(", "PA_NEW_EMU", "E_SET,", "E_SET ="):
        assert retired not in source, f"retired layout editor entry remains: {retired}"
    edit_button = re.sub(r"//[^\n]*|/\*.*?\*/", "", block(source, "void edit_button("), flags=re.DOTALL)
    assert re.search(r"\bcase\s+E_STYLE\s*:\s*break\s*;", edit_button), (
        "the read-only attack label must stop before the save/cancel dispatch")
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
        subprocess.run([compiler, "-std=c++17", str(target), "-o", str(exe)], check=True, env=env)
        subprocess.run([str(exe), str(work / "saved-layout.txt")], check=True, env=env)


if __name__ == "__main__":
    main()
