#!/usr/bin/env python3
"""Compile the real port hooks and check the restricted MH4G runtime profile."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r'''#include "hooks.h"
#include "game_addr.h"
#include "mh4n/guest_sleep.h"
#include "mh4n/pacing_trace.h"
extern "C" {
#include "recomp.h"
}
#include <algorithm>
#include <array>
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
// Host boundary only: these scenarios must never call another guest function.
extern "C" void rc_call(RCtx*, u32) { check(false, "unexpected guest function call"); }

class Host final : public Port::Platform {
public:
    double refresh = 0;
    u32 rows = 0, width = 0;
    int layouts = 0;
    bool vblank = false;
    std::string hud_items;
    Port::NetSyncMode net = Port::NetSyncMode::Off;
    Port::ScreenOverlay overlay;
    void Log(Port::LogLevel, const std::string&) override {}
    std::string UserDir() override { return {}; }
    bool ReadTextLines(const std::string&, std::vector<std::string>& lines) override {
        lines = {"fps = 120", "refresh_rate = 120", "widescreen = 2",
                 "single_screen = on", "touch_overlay = on", "quest_overlay = map",
                 "target_overlay = on", "net_sync = all", "job_poll_us = 250",
                 "limiter_sleep = off", "gather_all = on"};
        lines.push_back(vblank ? "pace = vblank" : "pace = limiter");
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
static int install_hook(u32 addr, RHookFn fn) {
    if (std::find(allowed.begin(), allowed.end(), addr) == allowed.end()) return 0;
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
    std::cout << "MH4G basic/current hooks, item preview/cancel/reboot and USA restoration checks passed" << std::endl;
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
