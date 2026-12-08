#!/usr/bin/env python3
"""Exercise the actual optional Japanese item-bar hook in flat and paged builds."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

CPP = r'''
#include "mh4g/item_bar.h"
#include <cassert>
#include <limits>
#include <thread>
using namespace Port::Mh4gItemBar;

extern "C" u32 rc_slow_read(RCtx*, u32, u32) { assert(false); return 0; }
extern "C" void rc_slow_write(RCtx*, u32, u32, u32) { assert(false); }

static RHookFn installed = nullptr;
static int installs = 0, originals = 0;
static bool accept = true;
static bool null_constants = false;
static constexpr u32 OBJECT = 0x1000, DRAW = 0x2000, CONSTANTS = 0x4000;
static int SetHook(u32 address, RHookFn hook) {
    assert(address == 0x00acf458);
    ++installs;
    if (!accept) return 0;
    installed = hook;
    return 1;
}
static void Original(RCtx* ctx) {
    ++originals;
    wr32(ctx, DRAW + 0x83c, null_constants ? 0 : CONSTANTS);
    Detail::WriteFloat(ctx, CONSTANTS, 10);
    Detail::WriteFloat(ctx, CONSTANTS + 4, 20);
    ctx->r[0] = 0;
    ctx->r[1] = 0;
}
static void Draw(RCtx* ctx, u32 hash, u32 screen = 0) {
    ctx->r[0] = OBJECT;
    ctx->r[1] = DRAW;
    wr32(ctx, OBJECT, hash);
    wr32(ctx, DRAW + 0x1bc, screen << 1);
    installed(ctx, Original);
}
static bool Near(float a, float b) { return std::abs(a - b) < .00001f; }

int main() {
    std::vector<u8> memory(0x10000);
    std::vector<u8*> pages(memory.size() / 4096);
    for (std::size_t i = 0; i < pages.size(); ++i) pages[i] = memory.data() + i * 4096;
    RCtx ctx{};
    ctx.mem = memory.data();
    ctx.pages = pages.data();
    const u32 addresses[] = {0x0062d8c0, 0x00acf458};
    const char* names[] = {"sMain::updateFrameTiming", "nLayout::objectConstants"};
    RCodeInfo info{};
    info.text_base = 0x00100000;
    info.text_size = 0x00ccdcd4;
    info.text_crc32 = 0x88aec4ec;
    info.title_id = 0x000400000011d700ull;
    info.hook_addrs = addresses;
    info.hook_names = names;
    info.hook_count = 2;
    info.set_hook = SetHook;
    std::vector<std::string> log;
    assert(Snapshot().hud[6].seen == 0);
    assert(Install(info, log));
    assert(installs == 1 && installed);
    auto state = Snapshot();
    assert(state.hud[6].seen == 1 && state.hud[6].shown == 0);
    assert(state.hud[6].scale == 1 && !state.hud[6].resizable);
    assert(Near(state.hud[6].rect[0], 263.0f / 400) && Near(state.hud[6].rect[3], 1));
    for (int i = 0; i < 6; ++i) assert(state.hud[i].seen == 0 && state.hud[i].shown == 0);
    assert(state.place == -1 && state.weapon == -1 && state.menu == -1);

    Configure(40, -30, 2, false);
    for (u32 hash : {0x3c598c15u, 0x68dbff2au, 0x18afcc8cu, 0x1833e2c8u, 0xd329c787u}) {
        Draw(&ctx, hash);
        assert(Detail::ReadFloat(&ctx, CONSTANTS) == -30);
        assert(Detail::ReadFloat(&ctx, CONSTANTS + 4) == 50);
    }
    assert(originals == 5);
    Draw(&ctx, 0x3c598c15);
    assert(originals == 6 && Detail::ReadFloat(&ctx, CONSTANTS) == -30);
    Draw(&ctx, 0x11223344);
    assert(originals == 7 && Detail::ReadFloat(&ctx, CONSTANTS) == 10);
    Draw(&ctx, 0x3c598c15, 1);
    assert(originals == 8 && Detail::ReadFloat(&ctx, CONSTANTS + 4) == 20);
    null_constants = true;
    Draw(&ctx, 0x3c598c15);
    assert(originals == 9 && Detail::ReadFloat(&ctx, CONSTANTS) == 10);
    null_constants = false;
    ctx.r[0] = 0; ctx.r[1] = DRAW; installed(&ctx, Original);
    assert(originals == 10 && Detail::ReadFloat(&ctx, CONSTANTS) == 10);
    ctx.r[0] = OBJECT; ctx.r[1] = 0; installed(&ctx, Original);
    assert(originals == 11 && Detail::ReadFloat(&ctx, CONSTANTS) == 10);
    state = Snapshot();
    const auto item = state.hud[6];
    assert(item.shown == 1 && state.item_bar_shown == 1 && item.offset[0] == 40 && item.offset[1] == -30);
    assert(item.scale == 1 && !item.resizable);
    assert(Near(item.rect[0], 303.0f / 400) && Near(item.rect[1], 161.0f / 240));
    assert(Near(item.anchor[0], 440.0f / 400) && Near(item.anchor[1], 210.0f / 240));
    assert(state.item_bar[2] == 1);
    Configure(40, -30, 1, true);
    Draw(&ctx, 0x1833e2c8);
    assert(Detail::ReadFloat(&ctx, CONSTANTS + 4) == 2050);
    state = Snapshot();
    assert(state.hud[6].hidden && !state.hud[6].shown && state.item_bar_shown == 0);
    assert(state.hud[6].rect[1] == item.rect[1]);
    Configure(-24, -12, .5f, false);
    assert(Snapshot().hud[6].offset[0] == -24);
    Configure(item.offset[0], item.offset[1], item.scale, false);
    Draw(&ctx, 0xd329c787);
    assert(Snapshot().hud[6].offset[0] == 40);
    Configure(std::numeric_limits<float>::infinity(), std::numeric_limits<float>::quiet_NaN(), 1, false);
    assert(Snapshot().hud[6].offset[0] == 0 && Snapshot().hud[6].offset[1] == 0);
    std::this_thread::sleep_for(std::chrono::milliseconds(300));
    assert(Snapshot().hud[6].shown == 0 && Snapshot().hud[6].seen == 1);

    const auto rejected = [&](RCodeInfo bad) {
        const int before = installs;
        assert(!Install(bad, log));
        assert(installs == before && Snapshot().hud[6].seen == 0);
    };
    auto bad = info; bad.title_id ^= 1; rejected(bad);
    bad = info; ++bad.text_base; rejected(bad);
    bad = info; ++bad.text_size; rejected(bad);
    bad = info; ++bad.text_crc32; rejected(bad);
    bad = info; bad.hook_count = 1; rejected(bad);
    bad = info; bad.hook_addrs = nullptr; rejected(bad);
    bad = info; bad.hook_names = nullptr; rejected(bad);
    bad = info; bad.set_hook = nullptr; rejected(bad);
    const u32 wrong_addresses[] = {0x0062d8c0, 0x00acf45c};
    bad = info; bad.hook_addrs = wrong_addresses; rejected(bad);
    const char* duplicate_names[] = {"nLayout::objectConstants", "nLayout::objectConstants"};
    bad = info; bad.hook_names = duplicate_names; rejected(bad);
    accept = false; assert(!Install(info, log) && Snapshot().hud[6].seen == 0);
    accept = true; info.text_crc32 = 0xabc3b6db; assert(Install(info, log));
    Reset();
    assert(Snapshot().hud[6].seen == 0);
    Draw(&ctx, 0x3c598c15);
    assert(Detail::ReadFloat(&ctx, CONSTANTS) == 10);
    assert(Snapshot().hud[6].seen == 0);
}
'''


def main():
    compiler = shutil.which("g++") or "D:/Tools/msys64/ucrt64/bin/g++.exe"
    env = dict(os.environ)
    env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
    with tempfile.TemporaryDirectory(prefix="mh4g-item-bar-", dir=ROOT / "build") as directory:
        work = Path(directory)
        env["TMP"] = env["TEMP"] = env["TMPDIR"] = str(work)
        source = work / "test.cpp"
        source.write_text(CPP, encoding="utf-8")
        for mode in ("flat", "paged"):
            exe = work / (mode + ".exe")
            args = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                    "-I", str(ROOT / "mh4n/port/src"),
                    "-isystem", str(ROOT / "mh4n/tools/recomp/runtime")]
            if mode == "paged":
                args.append("-DRC_PAGED")
            subprocess.run(args + [str(source), "-o", str(exe)], check=True, env=env)
            subprocess.run([str(exe)], check=True, env=env)
    print("MH4G item bar: flat/paged metadata guards, originals, root filtering, placement, snapshots and reset PASS")


if __name__ == "__main__":
    main()
