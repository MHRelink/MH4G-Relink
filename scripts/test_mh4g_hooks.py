#!/usr/bin/env python3
"""Compile real port hooks and check MH4G timing, item placement and built-in menus."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r'''#include "hooks.h"
#include "game_addr.h"
#include "onescreen.h"
#include "mh4n/guest_sleep.h"
#include "mh4n/pacing_trace.h"
extern "C" {
#include "recomp.h"
}
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <vector>

static void check(bool ok, const char* why) {
    if (!ok) { std::cerr << why << std::endl; std::exit(1); }
}
// Only the verified Japanese draw-list invalidation is allowed in the menu fixture.
static bool allow_layout_calls = false;
static std::vector<u32> layout_calls;
extern "C" void rc_call(RCtx* ctx, u32 address) {
    check(allow_layout_calls && address == 0x00acf410, "unexpected guest function call");
    check(ctx->r[0] == 0x4000 || ctx->r[0] == 0x4100, "draw-list update received another object");
    layout_calls.push_back(ctx->r[0]);
    ctx->r[0] = ctx->r[1] = 0;
    ctx->fn = ctx->fz = ctx->fc = ctx->fv = 0;
    ctx->expect_next = 1;
}

class Host final : public Port::Platform {
public:
    double refresh = 0;
    u32 rows = 0, width = 0;
    int layouts = 0;
    bool vblank = false, single_screen = true;
    std::string hud_items;
    Port::NetSyncMode net = Port::NetSyncMode::Off;
    Port::ScreenOverlay overlay;
    void Log(Port::LogLevel, const std::string&) override {}
    std::string UserDir() override { return {}; }
    bool ReadTextLines(const std::string&, std::vector<std::string>& lines) override {
        lines = {"fps = 120", "refresh_rate = 120", "widescreen = 2",
                 "touch_overlay = on", "quest_overlay = map",
                 "target_overlay = on", "net_sync = all", "job_poll_us = 250",
                 "limiter_sleep = off", "gather_all = on"};
        lines.push_back(vblank ? "pace = vblank" : "pace = limiter");
        lines.push_back(single_screen ? "single_screen = on" : "single_screen = off");
        if (!hud_items.empty()) lines.push_back("hud_items = " + hud_items);
        return true;
    }
    void SetRefreshRate(double hz) override { refresh = hz; }
    void SetTopScreenRows(u32 n) override { rows = n; }
    void SetTopScreenWidth(u32 n) override { width = n; }
    double GameSeconds() override { return 0; }
    bool IsRunning() override { return true; }
    void RefreshScreenLayout() override { ++layouts; }
    void SetScreenOverlay(const Port::ScreenOverlay& o) override { overlay = o; }
    bool SetOption(const std::string&, const std::string&) override { return false; }
    std::string GetOption(const std::string&) override { return {}; }
    void InstallNetSync(Port::NetSyncMode mode, double, std::vector<std::string>&) override { net = mode; }
    void VoteEndSkip(bool) override {}
    bool EndSkipAgreed() override { return true; }
};

static std::map<u32, RHookFn> installed;
static std::vector<u32> allowed;
static u32 denied_hook = 0;
static int install_hook(u32 addr, RHookFn fn) {
    if (addr == denied_hook || std::find(allowed.begin(), allowed.end(), addr) == allowed.end()) return 0;
    installed[addr] = fn;
    return 1;
}
static int originals = 0;
static float original_cap = 0;
static void original(RCtx* ctx) {
    ++originals;
    std::memcpy(&original_cap, ctx->mem + ctx->r[0] + 0x30, sizeof(float));
}
static void check_timing(RHookFn timing, float cap) {
    std::array<u8, 256> memory;
    memory.fill(0xa5);
    RCtx ctx{};
    ctx.mem = memory.data();
    ctx.r[0] = 0x40;
    const float old_cap = 30;
    std::memcpy(memory.data() + 0x70, &old_cap, sizeof(float));
    const auto before = memory;
    const int calls_before = originals;
    timing(&ctx, original);
    check(originals == calls_before + 1, "timing hook must run original exactly once");
    check(original_cap == cap, "timing hook gave original the wrong frame cap");
    for (std::size_t i = 0; i < memory.size(); ++i) {
        if (i < 0x70 || i >= 0x74) check(memory[i] == before[i], "timing wrote unrelated guest memory");
    }
}

// Two real layout root hashes: ui015_l_bg starts below, ui015_YN_window starts above.
// The fixture checks the Japanese pointer chain and both groups' original screen/priority.
struct MenuMemory {
    static constexpr u32 LAYOUT = 0x1000, MAIN = 0x2000, LIST = 0x3000;
    static constexpr u32 BOTTOM = 0x4000, TOP = 0x4100, ITEM = 0x4200;
    static constexpr u32 DRAW = 0x7000, SHADER = 0x8000, DESCRIPTION = 0x8800;
    static constexpr u32 CONSTANTS = 0x9000, VIEWPORT = 0x9100, ROOM = 0xa000;
    std::vector<u8> memory = std::vector<u8>(0x01100000);
    RCtx ctx{};
    MenuMemory() {
        ctx.mem = memory.data();
        wr32(&ctx, 0x01037ea0, LAYOUT);
        wr32(&ctx, LAYOUT + 0x100, MAIN);
        wr32(&ctx, MAIN + 0x154, LIST);
        wr32(&ctx, MAIN + 0x160, 2);
        wr32(&ctx, LIST, BOTTOM);
        wr32(&ctx, LIST + 4, TOP);
        wr32(&ctx, BOTTOM, 0x0bf501dd);
        wr32(&ctx, TOP, 0xabf6a35b);
        wr32(&ctx, ITEM, 0x3c598c15);
        Group(BOTTOM, 7, 9);
        Group(TOP, 0, 13);
        wr32(&ctx, DRAW + 8, SHADER);
        wr32(&ctx, SHADER + 0x614, DESCRIPTION);
        wr32(&ctx, DESCRIPTION + 0x14, 40);
        Float(VIEWPORT + 64, 2);
        Float(VIEWPORT + 84, 3);
        PrepareDraw();
    }
    void Group(u32 group, u32 screen, u32 priority) {
        wr32(&ctx, group + 0x44, 0x410 | (screen << 14));
        wr32(&ctx, group + 0x18, 0x15555 | (priority << 19));
    }
    void Float(u32 address, float value) {
        u32 bits; std::memcpy(&bits, &value, 4); wr32(&ctx, address, bits);
    }
    float Float(u32 address) {
        const u32 bits = rd32(&ctx, address);
        float value; std::memcpy(&value, &bits, 4); return value;
    }
    u32 View(u32 group) { return (rd32(&ctx, group + 0x44) >> 14) & 15; }
    u32 Priority(u32 group) { return (rd32(&ctx, group + 0x18) >> 19) & 255; }
    void PrepareDraw() {
        wr32(&ctx, DRAW + 0x824, VIEWPORT);
        wr32(&ctx, DRAW + 0x14, ROOM);
        wr32(&ctx, DRAW + 0x18, ROOM + 0x1000);
    }
};
static int frame_originals = 0, draw_originals = 0;
static void menu_frame_original(RCtx* ctx) {
    ++frame_originals;
    check(ctx->r[0] == 0xcafebabe && ctx->r[1] == 0x12345678 && ctx->expect_next == 77 &&
          ctx->fn == 1 && ctx->fz == 0 && ctx->fc == 1 && ctx->fv == 0,
          "Japanese frame lost guest registers or flags while invalidating layout groups");
}
static void run_menu_frame(MenuMemory& m, RHookFn frame) {
    m.ctx.r[0] = 0xcafebabe; m.ctx.r[1] = 0x12345678; m.ctx.expect_next = 77;
    m.ctx.fn = 1; m.ctx.fz = 0; m.ctx.fc = 1; m.ctx.fv = 0;
    const int before = frame_originals;
    frame(&m.ctx, menu_frame_original);
    check(frame_originals == before + 1, "Japanese frame called original more than once");
}
static void menu_draw_original(RCtx* ctx) {
    ++draw_originals;
    wr32(ctx, MenuMemory::DRAW + 0x83c, MenuMemory::CONSTANTS);
    const float x = 10, y = 20;
    std::memcpy(ctx->mem + MenuMemory::CONSTANTS, &x, 4);
    std::memcpy(ctx->mem + MenuMemory::CONSTANTS + 4, &y, 4);
    ctx->r[0] = ctx->r[1] = 0;  // A guest original may clobber its arguments.
}
static void run_menu_draw(MenuMemory& m, RHookFn draw, u32 object, u32 screen = 0) {
    m.ctx.r[0] = object; m.ctx.r[1] = MenuMemory::DRAW;
    wr32(&m.ctx, MenuMemory::DRAW + 0x1bc, screen << 1);
    const int before = draw_originals;
    draw(&m.ctx, menu_draw_original);
    check(draw_originals == before + 1, "Japanese layout composition called original more than once");
}
static void check_builtin_menus(Host& host, const RCodeInfo& usa, const std::vector<u32>& usa_addrs) {
    constexpr u32 FRAME = 0x00ade220, DRAW = 0x00acf458, TIMING = 0x0062d8c0;
    const std::vector<u32> maps_usa = {0x0010d934, 0x005deb68, 0x006442f8, 0x00ae655c, 0x00ae6b78,
                                     0x00fb6b7c, 0x010571d4, 0x01057534, 0x0109cdc8};
    const std::vector<u32> maps_here = {0x0010d934, 0x005c7c6c, TIMING, 0x00acf410, 0x00acfa2c,
                                      0x00f976b8, 0x01037bfc, 0x01037ea0, 0x0107bfb8};
    const u32 addresses[] = {TIMING, FRAME, DRAW};
    const char* names[] = {"sMain::updateFrameTiming", "sMhMain::frame", "nLayout::objectConstants"};
    RCodeInfo pristine{};
    pristine.title_id = 0x000400000011d700ull;
    pristine.text_base = 0x00100000; pristine.text_size = 0x00ccdcd4; pristine.text_crc32 = 0xabc3b6db;
    pristine.hook_addrs = addresses; pristine.hook_names = names; pristine.hook_count = 3;
    pristine.set_hook = install_hook;
    const auto boot = [&](const RCodeInfo& info, const auto& us, const auto& jp) {
        Port::SetGameAddresses(us.data(), jp.data(), us.size());
        installed.clear(); allowed.assign(addresses, addresses + 3);
        return Port::Hooks::Install(info);
    };
    host.hud_items = "16 -9 1 0";
    const auto log = boot(pristine, maps_usa, maps_here);
    check(Port::GameAddressTable().size() == 9, "pristine fixture must have exactly nine verified addresses");
    check(installed.size() == 3 && installed.count(TIMING) && installed.count(FRAME) && installed.count(DRAW),
          "pristine Japanese library did not install its three verified hooks");
    check(std::any_of(log.begin(), log.end(), [](const auto& line) {
              return line.find("verified Japanese frame 00ADE220") != std::string::npos;
          }), "pristine Japanese library did not report built-in menu support");
    check_timing(installed.at(TIMING), 60);
    const auto frame = installed.at(FRAME), draw = installed.at(DRAW);
    MenuMemory m;
    allow_layout_calls = true; layout_calls.clear();
    run_menu_frame(m, frame);
    check(m.View(m.BOTTOM) == 0 && m.View(m.TOP) == 0 &&
          m.Priority(m.BOTTOM) == 65 && m.Priority(m.TOP) == 69 && layout_calls.size() == 2,
          "Japanese built-in arrangement did not combine both screens or update draw priority");
    run_menu_frame(m, frame);
    check(m.Priority(m.BOTTOM) == 65 && m.Priority(m.TOP) == 69 && layout_calls.size() == 2,
          "Japanese single-screen priority accumulated across frames");
    run_menu_draw(m, draw, m.BOTTOM);
    check(rd32(&m.ctx, m.DRAW + 0x824) == m.ROOM &&
          m.Float(m.ROOM + 64) == 2.5f && m.Float(m.ROOM + 84) == 3.75f &&
          m.Float(m.VIEWPORT + 64) == 2 && m.Float(m.VIEWPORT + 84) == 3,
          "Japanese layout draw did not compose a scaled viewport while preserving game constants");
    run_menu_draw(m, draw, m.ITEM);
    check(rd32(&m.ctx, m.DRAW + 0x824) == m.VIEWPORT &&
          m.Float(m.CONSTANTS) == -6 && m.Float(m.CONSTANTS + 4) == 29,
          "combined Japanese draw lost item placement or leaked another group's projection");
    check(Port::Hooks::CurrentGameState().item_bar_shown == 1, "combined draw did not publish the item bar");
    run_menu_draw(m, draw, m.ITEM, 7);
    check(m.Float(m.CONSTANTS) == 10 && m.Float(m.CONSTANTS + 4) == 20,
          "Japanese item movement changed a bottom-screen draw");
    check(Port::Hooks::SetOption("single_screen", "off"), "Japanese single-screen off was rejected");
    run_menu_frame(m, frame);
    check(m.View(m.BOTTOM) == 7 && m.View(m.TOP) == 0 &&
          m.Priority(m.BOTTOM) == 9 && m.Priority(m.TOP) == 13 && layout_calls.size() == 4,
          "switching Japanese single screen off did not restore each screen and priority");
    check(rd32(&m.ctx, m.BOTTOM + 0x18) == (0x15555 | (9u << 19)) &&
          rd32(&m.ctx, m.BOTTOM + 0x44) == (0x410 | (7u << 14)),
          "restoring Japanese menus changed unrelated flag bits");
    m.PrepareDraw(); run_menu_draw(m, draw, m.BOTTOM);
    check(rd32(&m.ctx, m.DRAW + 0x824) == m.VIEWPORT, "off kept a previous frame's projected menu move");
    check(Port::Hooks::SetOption("single_screen", "on"), "Japanese single-screen on was rejected");
    run_menu_frame(m, frame);
    check(m.View(m.BOTTOM) == 0 && m.Priority(m.BOTTOM) == 65, "Japanese single screen did not enable live");

    // A new USA game and a fresh Japanese game must discard all pointers and draw history.
    Port::SetGameAddresses(nullptr, nullptr, 0); installed.clear(); allowed = usa_addrs;
    Port::Hooks::Install(usa);
    check(installed.size() == usa_addrs.size(), "USA profile lost hooks after built-in Japanese menus");
    m.PrepareDraw(); run_menu_draw(m, draw, m.BOTTOM);
    check(rd32(&m.ctx, m.DRAW + 0x824) == m.VIEWPORT, "USA boot retained Japanese menu moves");
    run_menu_draw(m, draw, m.ITEM);
    check(m.Float(m.CONSTANTS) == 10 && m.Float(m.CONSTANTS + 4) == 20, "USA boot retained Japanese item movement");
    boot(pristine, maps_usa, maps_here);
    check(!Port::Hooks::CurrentGameState().item_bar_shown, "Japanese reboot retained the old item draw time");
    m.PrepareDraw(); run_menu_draw(m, installed.at(DRAW), m.BOTTOM);
    check(rd32(&m.ctx, m.DRAW + 0x824) == m.VIEWPORT, "Japanese reboot retained the old menu move");
    host.single_screen = false;
    boot(pristine, maps_usa, maps_here);
    const auto before_off_boot = m.memory;
    run_menu_frame(m, installed.at(FRAME));
    check(m.memory == before_off_boot, "off after reboot restored stale pointers from the previous game");
    host.single_screen = true;

    // Old Japanese resource packs already move/scale the save cards. Only their exact
    // geometry is unwrapped before the shared native placement; original layouts stay put.
    for (int variant = 0; variant < 7; ++variant) {
        boot(pristine, maps_usa, maps_here);
        if (variant == 6) Port::OneScreen::Reset(false);
        MenuMemory saves;
        const bool legacy = variant != 0;
        for (int i = 0; i < 2; ++i) {
            const u32 group = i == 0 ? saves.BOTTOM : saves.TOP;
            const u32 child = 0x5000 + i * 0x100, data = 0x6000 + i * 0x100;
            wr32(&saves.ctx, group, i == 0 ? 0xab4fc26a : 0xddd60b95);
            saves.Group(group, 7, 9);
            saves.Float(group + 0x28, legacy ? 108.2f : 0);
            saves.Float(group + 0x2c, legacy ? 10.8f : 0);
            wr32(&saves.ctx, group + 8, child);
            wr32(&saves.ctx, child, i == 0 ? 0xd36070f9 : 0x201286b0);
            wr32(&saves.ctx, child + 8, data);
            wr8(&saves.ctx, child + 0x10, i == 0 ? 1 : 0);
            // Captured read-only from the isolated JP process, not serialized LYT offsets:
            // null coordinates start at +0, sprite coordinates at +0x10.
            const u8 null_data[] = {
                0x9a,0x99,0xab,0x42, 0x66,0x66,0x86,0x42, 0,0,0,0, 0,0,0,0,
                0,0,0x80,0x3f, 0,0,0x80,0x3f, 0xff,0xff,0xff,0xff, 0,0,0,0,
                0,0,0x80,0x3f, 0xc7,0x15,0,0, 0x80,0,0,0, 0,0,0,0};
            const u8 sprite_data[] = {
                0x10,0x11,7,0, 3,0,0,0, 0x7f,0,0,0, 0,0,0,0,
                0x34,0x33,0x53,0xc2, 0x34,0x33,0x6b,0x42, 0,0,0,0, 0,0,0,0,
                0xcc,0xcc,0x5c,0x42, 0x9a,0x99,0xc9,0x41, 0,0,0x80,0x3f, 0,0,0x80,0x3f};
            std::memcpy(saves.ctx.mem + data, i == 0 ? null_data : sprite_data, sizeof null_data);
            const u32 position = data + (i == 0 ? 0 : 0x10);
            if (!legacy) {
                saves.Float(position, i == 0 ? 143 : -88);
                saves.Float(position + 4, i == 0 ? 112 : 98);
            }
            if (variant == 2) saves.Float(group + 0x28, 100);
            if (variant == 3) wr32(&saves.ctx, child, 0x12345678);
            if (variant == 4) saves.Float(position, 80);
            if (variant == 5) saves.Float(group + 0x28, std::nanf(""));
        }
        const auto geometry = saves.memory;
        run_menu_frame(saves, installed.at(FRAME));
        run_menu_frame(saves, installed.at(FRAME));
        for (u32 group : {saves.BOTTOM, saves.TOP}) {
            saves.PrepareDraw();
            run_menu_draw(saves, installed.at(DRAW), group);
            const bool unwrap = variant == 1;
            const float scale = unwrap ? 1.35f : 0.81f;
            const float tx = unwrap ? 68.93f : -77.14f, ty = unwrap ? 34.57f : 19.99f;
            check(std::fabs(saves.Float(saves.ROOM + 64) - 2 * scale) < 0.001f &&
                  std::fabs(saves.Float(saves.ROOM + 84) - 3 * scale) < 0.001f &&
                  std::fabs(saves.Float(saves.ROOM + 112) + 2 * ty) < 0.001f &&
                  std::fabs(saves.Float(saves.ROOM + 116) + 3 * tx) < 0.001f,
                  "Japanese save cards did not select the original or known legacy placement");
            if (unwrap) {
                // Original visible bounds (54,1)-(334,182) after the old .6 resource transform.
                const float left = scale * ((200 - (0.6f * 146 + 108.2f)) - 200) + 200 + tx;
                const float right = left + scale * 0.6f * 280;
                const float top = scale * ((120 - (0.6f * 119 + 10.8f)) - 120) + 120 + ty;
                check(std::fabs(left - 4.6f) < 0.001f && right < 400 && std::fabs(top - 43.6f) < 0.001f,
                      "legacy save cards extend past the visible screen or miss their original anchor");
            }
        }
        Port::Hooks::SetOption("single_screen", "off");
        run_menu_frame(saves, installed.at(FRAME));
        for (u32 group : {saves.BOTTOM, saves.TOP}) {
            check(saves.View(group) == 7 && saves.Priority(group) == 9, "save cards did not restore their original screen");
            check(std::equal(saves.memory.begin() + group + 0x28, saves.memory.begin() + group + 0x30,
                             geometry.begin() + group + 0x28), "save placement changed resource geometry");
        }
        saves.PrepareDraw(); run_menu_draw(saves, installed.at(DRAW), saves.BOTTOM);
        check(rd32(&saves.ctx, saves.DRAW + 0x824) == saves.VIEWPORT, "disabled save correction retained its projection");
    }
    Port::Hooks::SetOption("single_screen", "on");

    const auto rejected = [&](const RCodeInfo& info, const auto& us, const auto& jp, bool item_expected) {
        const auto rejected_log = boot(info, us, jp);
        check(!installed.count(FRAME), "unsupported Japanese metadata installed a single-screen frame hook");
        check(bool(installed.count(DRAW)) == item_expected, "single-screen guard broke independent item-hook eligibility");
        check(std::any_of(rejected_log.begin(), rejected_log.end(), [](const auto& line) {
                  return line.find("MH4G built-in single screen:") == 0 && line.find("enabled") == std::string::npos;
              }), "unsupported Japanese metadata had no single-screen diagnostic");
        MenuMemory unchanged; const auto before = unchanged.memory;
        Port::Hooks::SetOption("single_screen", "on");
        run_menu_frame(unchanged, frame);
        check(unchanged.memory == before, "live single-screen option bypassed the Japanese compatibility guard");
        unchanged.PrepareDraw(); run_menu_draw(unchanged, draw, unchanged.BOTTOM);
        check(rd32(&unchanged.ctx, unchanged.DRAW + 0x824) == unchanged.VIEWPORT,
              "unsupported Japanese boot retained a previous menu's projection");
    };
    auto bad = pristine; bad.text_crc32 = 0x88aec4ec; rejected(bad, maps_usa, maps_here, true);
    bad = pristine; bad.title_id ^= 1ull << 32; rejected(bad, maps_usa, maps_here, false);
    bad = pristine; bad.text_crc32 ^= 1; rejected(bad, maps_usa, maps_here, false);
    bad = pristine; ++bad.text_base; rejected(bad, maps_usa, maps_here, false);
    bad = pristine; ++bad.text_size; rejected(bad, maps_usa, maps_here, false);
    for (std::size_t i : {1u, 3u, 4u, 5u, 7u, 8u}) {
        auto us = maps_usa, jp = maps_here; us.erase(us.begin() + i); jp.erase(jp.begin() + i);
        rejected(pristine, us, jp, true);
        jp = maps_here; ++jp[i]; rejected(pristine, maps_usa, jp, true);
    }
    const u32 duplicate_frame[] = {TIMING, FRAME, DRAW, FRAME};
    const char* duplicate_frame_names[] = {names[0], names[1], names[2], names[1]};
    bad = pristine; bad.hook_addrs = duplicate_frame; bad.hook_names = duplicate_frame_names; bad.hook_count = 4;
    rejected(bad, maps_usa, maps_here, true);
    const u32 duplicate_draw[] = {TIMING, FRAME, DRAW, DRAW};
    const char* duplicate_draw_names[] = {names[0], names[1], names[2], names[2]};
    bad.hook_addrs = duplicate_draw; bad.hook_names = duplicate_draw_names;
    rejected(bad, maps_usa, maps_here, false);
    const u32 wrong_frame[] = {TIMING, FRAME + 4, DRAW};
    bad = pristine; bad.hook_addrs = wrong_frame; rejected(bad, maps_usa, maps_here, true);
    const u32 wrong_draw[] = {TIMING, FRAME, DRAW + 4};
    bad = pristine; bad.hook_addrs = wrong_draw; rejected(bad, maps_usa, maps_here, false);
    bad = pristine; bad.hook_count = 2; rejected(bad, maps_usa, maps_here, false);
    bad = pristine; bad.hook_names = nullptr; rejected(bad, maps_usa, maps_here, false);
    bad = pristine; bad.hook_addrs = nullptr; rejected(bad, maps_usa, maps_here, false);
    bad = pristine; bad.set_hook = nullptr; rejected(bad, maps_usa, maps_here, false);
    // A registrar may reject the second hook after accepting the frame: that frame stays inert.
    denied_hook = DRAW;
    boot(pristine, maps_usa, maps_here);
    check(installed.count(FRAME) && !installed.count(DRAW), "registration failure fixture did not exercise a partial install");
    MenuMemory partial; const auto before_partial = partial.memory;
    Port::Hooks::SetOption("single_screen", "on");
    run_menu_frame(partial, installed.at(FRAME));
    check(partial.memory == before_partial && !Port::Hooks::CurrentGameState().hud[6].seen,
          "partially installed Japanese hooks bypassed the single-screen or item guard");
    denied_hook = 0;
    allow_layout_calls = false;
    host.hud_items.clear();
}

int main(int argc, char** argv) {
    check(argc == 2, "hooks.txt path required");
    std::ifstream input(argv[1]);
    check(bool(input), "cannot read hook configuration");
    std::vector<std::pair<u32, std::string>> hooks;
    std::string line, addr, name;
    while (std::getline(input, line)) {
        std::istringstream fields(line);
        if (fields >> addr >> name && addr[0] != '#') hooks.emplace_back(std::stoul(addr, nullptr, 0), name);
    }
    std::sort(hooks.begin(), hooks.end());
    std::vector<const char*> names;
    for (const auto& hook : hooks) { allowed.push_back(hook.first); names.push_back(hook.second.c_str()); }
    check(hooks.size() > 1, "full profile must have multiple configured hook points");
    const auto usa_addrs = allowed;
    Host host;
    Port::Hooks::SetPlatform(&host);
    RCodeInfo usa{};
    usa.title_id = 0x0004000000126300ull;
    usa.hook_addrs = usa_addrs.data();
    usa.hook_names = names.data();
    usa.hook_count = names.size();
    usa.set_hook = install_hook;
    Port::SetGameAddresses(nullptr, nullptr, 0);
    Port::Hooks::Install(usa);
    check(installed.size() == hooks.size(), "USA profile lost configured hooks");
    check(Port::Hooks::MissingHookPoints() == 0, "USA hook registration failed");
    check(host.net == Port::NetSyncMode::All, "USA net sync option was lost");
    check(mh4n::g_sleep_filter != nullptr, "USA did not install its job sleep filter");
    check(mh4n::g_sleep_filter(0x00bfa898, 1000000) == 250000, "USA job sleep filter lost its setting");
    check_timing(installed.at(0x006442f8), 120);

    const u32 jp_usa[] = {0x0010d934, 0x006442f8, 0x010571d4};
    const u32 jp_here[] = {0x0010d934, 0x0062d8c0, 0x01037bfc};
    const u32 jp_hook[] = {0x0062d8c0};
    const char* jp_name[] = {"sMain::updateFrameTiming"};
    RCodeInfo jp{};
    jp.title_id = 0x000400000011d700ull;
    jp.hook_addrs = jp_hook;
    jp.hook_names = jp_name;
    jp.hook_count = 1;
    jp.set_hook = install_hook;
    for (int boot = 0; boot < 2; ++boot) {
        const auto missing = Port::SetGameAddresses(jp_usa, jp_here, 3);
        check(!missing.empty() && Port::GameAddressTable().size() == 3, "JP test must use only three verified addresses");
        installed.clear();
        allowed.assign(jp_hook, jp_hook + 1);
        host.refresh = 120;
        Port::Hooks::Install(jp);
        check(installed.size() == 1 && installed.count(jp_hook[0]), "JP installed unverified hooks");
        check(Port::Hooks::MissingHookPoints() == 0, "JP timing hook registration failed");
        check(host.rows == 400 && host.width == 400, "JP retained MH4U screen geometry");
        check(host.refresh == 0, "JP did not reset a previous host refresh rate");
        check(host.net == Port::NetSyncMode::Off, "JP retained MH4U network synchronization");
        check(mh4n::g_sleep_filter == nullptr, "JP retained the MH4U guest sleep filter");
        check(Port::Hooks::CurrentGameState().place == Port::Hooks::GameState::PLACE_UNKNOWN, "JP retained a previous game state");
        const int layouts_before = host.layouts;
        check_timing(installed.at(jp_hook[0]), 60);
        check(host.layouts == layouts_before + 1, "JP did not refresh its initial screen layout");
        Port::Hooks::SetOption("fps", "144");
        Port::Hooks::SetOption("refresh_rate", "144");
        Port::Hooks::SetOption("net_sync", "all");
        check_timing(installed.at(jp_hook[0]), 60);
        check(host.refresh == 0, "JP live options changed host refresh");
        check(host.net == Port::NetSyncMode::Off, "JP live options enabled unverified network sync");
        Port::SetGameAddresses(nullptr, nullptr, 0);
        installed.clear();
        allowed = usa_addrs;
        Port::Hooks::Install(usa);
        check(installed.size() == hooks.size(), "USA profile did not restore after JP");
        check(mh4n::g_sleep_filter != nullptr, "USA sleep filter did not restore after JP");
        check_timing(installed.at(0x006442f8), 120);
    }

    // First frame on a 60 Hz VBlank grid: the host paces it, so the original limiter gets 90.
    host.vblank = true;
    Port::SetGameAddresses(jp_usa, jp_here, 3);
    installed.clear();
    allowed.assign(jp_hook, jp_hook + 1);
    mh4n::pacing::g_next_vblank_ns.store(1);
    mh4n::pacing::g_vblank_period_ns.store(16666667);
    Port::Hooks::Install(jp);
    check_timing(installed.at(jp_hook[0]), 90);
    check(mh4n::pacing::g_frame_vblanks.load() == 1, "JP pacing did not select one VBlank per frame");
    check(host.refresh == 0 && mh4n::g_sleep_filter == nullptr, "JP pacing changed restricted host settings");
    mh4n::pacing::g_next_vblank_ns.store(0);
    mh4n::pacing::g_vblank_period_ns.store(0);
    host.vblank = false;

    // The current MH4G library adds only its verified item-bar hook to the basic timing profile.
    const u32 current_usa[] = {0x0010d934, 0x006442f8, 0x00ae65a4, 0x010571d4};
    const u32 current_here[] = {0x0010d934, 0x0062d8c0, 0x00acf458, 0x01037bfc};
    const u32 current_hooks[] = {0x0062d8c0, 0x00acf458};
    const char* current_names[] = {"sMain::updateFrameTiming", "nLayout::objectConstants"};
    RCodeInfo current = jp;
    current.text_base = 0x00100000;
    current.text_size = 0x00ccdcd4;
    current.text_crc32 = 0x88aec4ec;
    current.hook_addrs = current_hooks;
    current.hook_names = current_names;
    current.hook_count = 2;
    host.hud_items = "16 -9 1.75 0";
    const auto boot_current = [&] {
        Port::SetGameAddresses(current_usa, current_here, 4);
        installed.clear();
        allowed.assign(current_hooks, current_hooks + 2);
        Port::Hooks::Install(current);
        check(installed.size() == 2 && installed.count(current_hooks[0]) && installed.count(current_hooks[1]),
              "current JP did not install exactly timing and item-bar hooks");
        check(Port::Hooks::MissingHookPoints() == 0, "current JP timing hook registration failed");
    };
    const auto check_item = [](float x, float y, bool hidden) {
        const auto state = Port::Hooks::CurrentGameState();
        const auto& item = state.hud[6];
        check(state.place == Port::Hooks::GameState::PLACE_UNKNOWN, "JP item hook exposed unverified game state");
        check(item.seen == 1 && item.offset[0] == x && item.offset[1] == y && item.hidden == hidden,
              "JP item-bar position or visibility did not follow its configuration");
        check(item.scale == 1 && !item.resizable, "JP offered an unverified item-bar size");
        check(item.shown == 0 && state.item_bar_shown == 0, "JP reported an item bar before it was drawn");
        for (int part = 0; part < 6; ++part)
            check(state.hud[part].seen == 0 && state.hud[part].shown == 0, "JP item hook exposed another HUD part");
    };
    boot_current();
    check_item(16, -9, false);
    check_timing(installed.at(current_hooks[0]), 60);
    check(Port::Hooks::SetOption("hud_items", "44 -22 2.5 0"), "JP item preview was rejected");
    check_item(44, -22, false);
    check(Port::Hooks::SetOption("hud_items", host.hud_items), "JP item cancel was rejected");
    check_item(16, -9, false);
    host.hud_items = "-66 -12 0.7 1";
    check(Port::Hooks::SetOption("hud_items", host.hud_items), "JP saved item value was rejected");
    check_item(-66, -12, true);
    check(Port::Hooks::SetOption("item_bar", "20 30"), "JP legacy item-bar option was rejected");
    check_item(20, 30, true);  // The legacy alias changes position alone, preserving visibility.
    boot_current();
    check_item(-66, -12, true);
    check(Port::Hooks::SetOption("hud_items", "100 40"), "JP last preview was rejected");
    check_item(100, 40, false);
    Port::SetGameAddresses(nullptr, nullptr, 0);
    installed.clear();
    allowed = usa_addrs;
    Port::Hooks::Install(usa);
    check(installed.size() == hooks.size(), "USA lost hooks after the current JP profile");
    const auto usa_state = Port::Hooks::CurrentGameState();
    check(usa_state.hud[6].seen == 0 && usa_state.hud[6].offset[0] == 0 && usa_state.hud[6].resizable,
          "USA retained JP item-bar state");
    check_timing(installed.at(0x006442f8), 120);
    boot_current();
    check_item(-66, -12, true);
    host.hud_items.clear();
    check_builtin_menus(host, usa, usa_addrs);

    // A library with no verified named timing hook must fail closed.
    Port::SetGameAddresses(jp_usa, jp_here, 3);
    installed.clear();
    allowed.assign(jp_hook, jp_hook + 1);
    jp.hook_names = nullptr;
    Port::Hooks::Install(jp);
    check(installed.empty() && Port::Hooks::MissingHookPoints() == 1, "JP accepted an unverified hook library");
    jp.hook_names = jp_name;
    Port::SetGameAddresses(jp_usa + 1, jp_here + 1, 2);
    Port::Hooks::Install(jp);
    check(installed.empty() && Port::Hooks::MissingHookPoints() == 1, "JP accepted a missing required address");
    Port::Hooks::SetPlatform(nullptr);
    std::cout << "MH4G basic/current/built-in hooks: composition, on/off restore, guards, live toggles and USA reset passed" << std::endl;
}
'''


def main():
    compiler = os.environ.get("CXX") or shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise SystemExit("Set CXX to a C++20 compiler to run the hook checks.")
    env = {key: value for key, value in os.environ.items() if not key.startswith(("MH4U_", "MH4N_"))}
    env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
    # Keep compiler outputs and temporary files on the same drive as the source.
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mh4g-hooks-", dir=build) as folder:
        work = Path(folder)
        env["TMP"] = env["TEMP"] = env["TMPDIR"] = str(work)
        source = work / "hooks_check.cpp"
        source.write_text(HARNESS, encoding="utf-8")
        executable = work / ("hooks_check.exe" if os.name == "nt" else "hooks_check")
        port = ROOT / "mh4n/port/src"
        sources = [port / (name + ".cpp") for name in
                   ("hooks", "gather", "onescreen", "hunt_aids", "presence", "weapon_tree", "swkbd_bridge")]
        command = [compiler, "-std=c++20", "-O0", "-DFMT_HEADER_ONLY",
                   "-I" + str(port), "-I" + str(ROOT / "mh4n/tools/recomp/runtime"),
                   "-I" + str(ROOT / "mh4n/native/include"),
                   "-I" + str(ROOT / "mh4n/native/third_party/fmt/include"),
                   str(source), *(str(path) for path in sources), "-o", str(executable)]
        subprocess.run(command, env=env, check=True)
        subprocess.run([str(executable), str(ROOT / "mh4n/config/hooks.txt")], env=env, check=True)


if __name__ == "__main__":
    main()
