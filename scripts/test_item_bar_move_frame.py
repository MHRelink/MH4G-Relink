#!/usr/bin/env python3
"""Compile the actual frame and HUD movement code, with small frontend stubs."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_jpn_files import block

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = (ROOT / "app_native/touch.cpp").read_text(encoding="utf-8")
    hud_functions = "\n".join(block(source, signature) for signature in (
        "std::string hud_value(const float *v) {", "void hud_preview(", "Rect hud_rect(",
        "void hud_drag(", "void hud_size_set("))
    cpp = r'''
#include "item_bar_move_frame.h"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <string>
#include <utility>
#include <vector>
using namespace ItemBarMoveFrame;

struct WindowRect { float x = 0, y = 0, w = 0, h = 0; };
struct Point { float x = 0, y = 0; };
struct Rect { float x0 = 0, y0 = 0, x1 = 0, y1 = 0; bool ok = false; };
struct UiGameState {
    struct HudPart {
        WindowRect r;
        Point anchor;
        float dx = 0, dy = 0, scale = 1;
        bool resizable = true;
    };
    int top_width = 400;
    HudPart hud[7];
};
struct State {
    bool edit = true;
    float hud_at[7][4] = {}, hud_drag_rest[2] = {};
};
UiGameState g_game;
WindowRect g_top;
float g_hud_size = 1;
constexpr float HUD_K_MIN = .5f, HUD_K_MAX = 2;
constexpr int ITEMS = 6;
const char *const HUD_KEY[] = {"clock", "bars", "sharpness", "party", "map", "target", "items"};
uint64_t g_hud_moved_ns = 0;
std::vector<std::pair<std::string, std::string>> previews;
uint64_t SDL_GetTicksNS() { return 1234; }
bool game_option_preview(const std::string &key, const std::string &value) {
    previews.emplace_back(key, value);
    return true;
}
HUD_FUNCTIONS

bool near(float a, float b) { return std::abs(a - b) < .0001f; }
void check_rect(const Rect &r, float x0, float y0, float x1, float y1) {
    assert(r.ok && near(r.x0, x0) && near(r.y0, y0) && near(r.x1, x1) && near(r.y1, y1));
}
State reset_ui(bool resizable = false) {
    g_game = {};
    g_top = {100, 50, 800, 480};  // 400x240 game pixels at twice their size, with window margins.
    auto &p = g_game.hud[ITEMS];
    p.r = {300, 210, 200, 60};
    p.anchor = {900, 530};
    p.dx = 10;
    p.dy = -5;
    p.resizable = resizable;
    g_hud_size = .6f;
    g_hud_moved_ns = 0;
    previews.clear();
    State s;
    for (auto &value : s.hud_at) value[2] = 1;
    s.hud_at[ITEMS][0] = 10;
    s.hud_at[ITEMS][1] = -5;
    s.hud_at[ITEMS][2] = 1.75f;  // A saved scale from an older/shared layout.
    return s;
}
void check_hud_movement() {
    State s = reset_ui();
    check_rect(hud_rect(s, ITEMS), 300, 210, 500, 270);
    const Rect actual = hud_rect(s, ITEMS);
    const Box fixed = frame(actual.x0, actual.y0, actual.x1, actual.y1, actual.ok, 1000);
    assert(fixed.x1 - fixed.x0 == 216 && fixed.y1 - fixed.y0 == 76);
    hud_size_set(s, ITEMS, .5f);
    assert(s.hud_at[ITEMS][2] == 1.75f && previews.empty() && g_hud_moved_ns == 0);

    hud_drag(s, ITEMS, 30, -20);
    assert(s.hud_at[ITEMS][0] == 25 && s.hud_at[ITEMS][1] == -15);
    assert(previews.size() == 1 && previews.back().first == "hud_items");
    assert(previews.back().second == "25 -15 1.75 0" && g_hud_moved_ns == 1234);
    check_rect(hud_rect(s, ITEMS), 330, 190, 530, 250);
    // The next snapshot has caught up: its new rectangle already includes the offset.
    auto &p = g_game.hud[ITEMS];
    p.r = {330, 190, 200, 60};
    p.dx = 25;
    p.dy = -15;
    check_rect(hud_rect(s, ITEMS), 330, 190, 530, 250);
    hud_drag(s, ITEMS, 8, 6);
    assert(s.hud_at[ITEMS][0] == 29 && s.hud_at[ITEMS][1] == -12);
    check_rect(hud_rect(s, ITEMS), 338, 196, 538, 256);
    p.r = {338, 196, 200, 60};
    p.dx = 29;
    p.dy = -12;
    check_rect(hud_rect(s, ITEMS), 338, 196, 538, 256);

    s = reset_ui();
    hud_drag(s, ITEMS, 2000, 2000);
    assert(s.hud_at[ITEMS][0] == 210 && s.hud_at[ITEMS][1] == 125);
    check_rect(hud_rect(s, ITEMS), 700, 470, 900, 530);
    hud_drag(s, ITEMS, 2000, 2000);
    assert(previews.size() == 1);
    hud_drag(s, ITEMS, -4000, -4000);
    assert(s.hud_at[ITEMS][0] == -90 && s.hud_at[ITEMS][1] == -85);
    check_rect(hud_rect(s, ITEMS), 100, 50, 300, 110);
    hud_drag(s, ITEMS, -4000, -4000);
    assert(previews.size() == 2);

    s = reset_ui();
    for (int i = 0; i < 2; ++i) hud_drag(s, ITEMS, .75f, -.75f);
    assert(s.hud_at[ITEMS][0] == 10 && s.hud_at[ITEMS][1] == -5 && previews.empty());
    hud_drag(s, ITEMS, .75f, -.75f);
    assert(s.hud_at[ITEMS][0] == 11 && s.hud_at[ITEMS][1] == -6 && previews.size() == 1);
    assert(s.hud_drag_rest[0] == .125f && s.hud_drag_rest[1] == -.125f);
    check_rect(hud_rect(s, ITEMS), 302, 208, 502, 268);
    g_game.hud[ITEMS].r.w = 0;
    assert(!hud_rect(s, ITEMS).ok);
    hud_drag(s, ITEMS, 30, 30);
    assert(previews.size() == 1 && s.hud_at[ITEMS][0] == 11);

    s = reset_ui(true);
    g_hud_size = .75f;
    g_game.hud[ITEMS].scale = .75f;
    s.hud_at[ITEMS][2] = 1.4f;
    check_rect(hud_rect(s, ITEMS), 60, 82, 340, 166);
    hud_size_set(s, ITEMS, 1.246f);
    assert(s.hud_at[ITEMS][2] == 1.25f && previews.size() == 1);
    assert(previews.back().second == "10 -5 1.25 0");
    check_rect(hud_rect(s, ITEMS), 150, 130, 400, 205);
    hud_size_set(s, ITEMS, 30);
    assert(s.hud_at[ITEMS][2] == 2 && previews.size() == 2);
    hud_size_set(s, ITEMS, 0);
    assert(s.hud_at[ITEMS][2] == .5f && previews.size() == 3);
    hud_size_set(s, ITEMS, .5f);
    assert(previews.size() == 3);
    s.edit = false;
    s.hud_at[ITEMS][0] = 80;
    s.hud_at[ITEMS][1] = 50;
    check_rect(hud_rect(s, ITEMS), 300, 210, 500, 270);
}
int main() {
    const Box box = frame(100, 200, 300, 260, true, 1000);
    assert(box.valid && box.x0 == 92 && box.y0 == 192 && box.x1 == 308 && box.y1 == 268);
    assert(hit(box, 200, 230) && hit(box, 92, 192) && hit(box, 308, 268));
    assert(!hit(box, 91, 230) && !hit(box, 309, 230) && !hit(box, 200, 269));
    for (const Box invalid : {frame(0, 0, 100, 20, false, 1000), frame(0, 0, 0, 20, true, 1000),
                              frame(0, 20, 100, 0, true, 1000), frame(0, 0, 100, 20, true, 0),
                              frame(std::numeric_limits<float>::infinity(), 0, 100, 20, true, 1000)}) {
        assert(!invalid.valid && !hit(invalid, 0, 0));
    }
    const Box moved = frame(140, 170, 340, 230, true, 1000);
    assert(moved.x0 - box.x0 == 40 && moved.y0 - box.y0 == -30);
    assert(!hit(box, std::numeric_limits<float>::quiet_NaN(), 230));
    check_hud_movement();
}
'''.replace("HUD_FUNCTIONS", hud_functions)
    event = block(source, "void edit_event(")
    assert event.index("if (s.prof_open || s.img_open)") < event.index("ItemBarMoveFrame::hit")
    assert event.index("if (strip(0.0f))") < event.index("ItemBarMoveFrame::hit") < event.index("int c = hit(")
    assert "!panel.in(x, y) && hud_offered(HP_ITEMS)" in event
    assert 'f->ctl = ZONE_SEL + HP_ITEMS' in event
    assert 'hud_drag(s, f->ctl - ZONE_SEL, dx, dy)' in event
    assert '#if __has_include("item_bar_move_frame.h")' in source
    draw = block(source, "void draw_editor(")
    assert draw.index("ItemBarMoveFrame::draw") < draw.index("plate(dl, panel")
    compiler = shutil.which("g++") or "D:/Tools/msys64/ucrt64/bin/g++.exe"
    with tempfile.TemporaryDirectory(prefix="item-bar-frame-", dir=ROOT / "build") as directory:
        work = Path(directory)
        target, exe = work / "test.cpp", work / "test.exe"
        target.write_text(cpp, encoding="utf-8")
        env = dict(os.environ)
        env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
        env["TMP"] = env["TEMP"] = env["TMPDIR"] = str(work)
        subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        "-I", str(ROOT / "app_native"), str(target), "-o", str(exe)],
                       check=True, env=env)
        subprocess.run([str(exe)], check=True, env=env)
    print("Item bar move frame: geometry, hit priority, actual HUD drag/bounds/fractions/snapshots, "
          "fixed JP size and USA scaling PASS")


if __name__ == "__main__":
    main()
