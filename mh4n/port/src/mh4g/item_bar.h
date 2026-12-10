// Optional MH4G v1.2 item-bar placement; no other Japanese gameplay hooks are enabled here.
#pragma once

#include "../hooks.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <mutex>

extern "C" {
#include "recomp.h"
}

namespace Port::Mh4gItemBar {
namespace Detail {
constexpr u64 TITLE = 0x000400000011d700ull;
constexpr u32 TEXT_BASE = 0x00100000, TEXT_SIZE = 0x00ccdcd4;
constexpr u32 ORIGINAL_CRC = 0xabc3b6db, SINGLE_SCREEN_CRC = 0x88aec4ec;
constexpr u32 OBJECT_CONSTANTS = 0x00acf458;
constexpr int ITEMS = 6;
constexpr float WIDTH = 400, HEIGHT = 240;
// The unmodified Japanese ui205's selection, name and count; ammo follows the same move.
constexpr float BOX[] = {263, 191, 396, 240};

struct Configuration {
    float dx = 0, dy = 0;
    bool hidden = false;
};
struct State {
    std::mutex mutex;
    Configuration config;
    bool installed = false;
    std::chrono::steady_clock::time_point drawn_at{};
};
inline State& Get() {
    static State state;
    return state;
}
inline float ReadFloat(RCtx* ctx, u32 address) {
    const u32 bits = rd32(ctx, address);
    float value;
    std::memcpy(&value, &bits, sizeof value);
    return value;
}
inline void WriteFloat(RCtx* ctx, u32 address, float value) {
    u32 bits;
    std::memcpy(&bits, &value, sizeof bits);
    wr32(ctx, address, bits);
}
inline bool IsItemObject(u32 hash) {
    switch (hash) {
    case 0x3c598c15:  // ui205_name_base
    case 0x68dbff2a:  // ui205_bowgun_base
    case 0x18afcc8c:  // ui205_archer_base
    case 0x1833e2c8:  // ui205_shita_ita
    case 0xd329c787:  // ui205_suji_waku
        return true;
    default:
        return false;
    }
}
inline void Apply(RCtx* ctx, u32 object, u32 draw) {
    Configuration config;
    {
        auto& state = Get();
        const std::lock_guard<std::mutex> lock(state.mutex);
        if (!state.installed) return;
        config = state.config;
    }
    if (!object || !draw || ((rd32(ctx, draw + 0x1bc) >> 1) & 0x1f) != 0 ||
        !IsItemObject(rd32(ctx, object))) return;
    const u32 constants = rd32(ctx, draw + 0x83c);
    if (!constants) return;
    // The original rebuilds these constants each draw; move them once, without accumulating.
    WriteFloat(ctx, constants, ReadFloat(ctx, constants) - config.dx);
    WriteFloat(ctx, constants + 4, ReadFloat(ctx, constants + 4) - config.dy + (config.hidden ? 2000.0f : 0.0f));
    auto& state = Get();
    const std::lock_guard<std::mutex> lock(state.mutex);
    state.drawn_at = std::chrono::steady_clock::now();
}
inline void Draw(RCtx* ctx, RFunc original) {
    const u32 object = ctx->r[0], draw = ctx->r[1];
    original(ctx);
    Apply(ctx, object, draw);
}
}  // namespace Detail

inline void Reset() {
    auto& state = Detail::Get();
    const std::lock_guard<std::mutex> lock(state.mutex);
    state.config = {};
    state.installed = false;
    state.drawn_at = {};
}

inline bool Install(const RCodeInfo& info, std::vector<std::string>& log) {
    Reset();
    if (info.title_id != Detail::TITLE || info.text_base != Detail::TEXT_BASE ||
        info.text_size != Detail::TEXT_SIZE ||
        (info.text_crc32 != Detail::ORIGINAL_CRC && info.text_crc32 != Detail::SINGLE_SCREEN_CRC)) {
        log.emplace_back("MH4G item bar: unsupported game code; placement hook disabled");
        return false;
    }
    bool found = false;
    if (info.hook_addrs && info.hook_names) {
        for (u32 i = 0; i < info.hook_count; ++i) {
            if (!info.hook_names[i] || std::strcmp(info.hook_names[i], "nLayout::objectConstants") != 0) continue;
            if (found || info.hook_addrs[i] != Detail::OBJECT_CONSTANTS) {
                log.emplace_back("MH4G item bar: incompatible hook metadata; placement hook disabled");
                return false;
            }
            found = true;
        }
    }
    if (!found || !info.set_hook || !info.set_hook(Detail::OBJECT_CONSTANTS, Detail::Draw)) {
        log.emplace_back("MH4G item bar: this game library has no placement hook; replace it with the rebuilt MH4G library");
        return false;
    }
    auto& state = Detail::Get();
    const std::lock_guard<std::mutex> lock(state.mutex);
    state.installed = true;
    log.emplace_back("MH4G item bar: independent Japanese placement hook enabled");
    return true;
}

inline void Configure(float dx, float dy, float scale, bool hidden) {
    // shortcut: Japanese projection scaling is not verified; keep the move frame at actual size.
    (void)scale;
    auto& state = Detail::Get();
    const std::lock_guard<std::mutex> lock(state.mutex);
    state.config = {std::isfinite(dx) ? dx : 0.0f, std::isfinite(dy) ? dy : 0.0f, hidden};
}

inline Hooks::GameState Snapshot() {
    Hooks::GameState result;
    auto& state = Detail::Get();
    const std::lock_guard<std::mutex> lock(state.mutex);
    if (!state.installed) return result;
    const auto& config = state.config;
    auto& item = result.hud[Detail::ITEMS];
    item.seen = 1;  // A stable move frame is available before the first quest.
    item.shown = state.drawn_at != std::chrono::steady_clock::time_point{} &&
                 std::chrono::steady_clock::now() - state.drawn_at <= std::chrono::milliseconds(250) && !config.hidden;
    item.offset[0] = config.dx;
    item.offset[1] = config.dy;
    item.scale = 1;
    item.resizable = false;
    item.hidden = config.hidden ? 1 : 0;
    item.anchor[0] = (Detail::WIDTH + config.dx) / Detail::WIDTH;
    item.anchor[1] = (Detail::HEIGHT + config.dy) / Detail::HEIGHT;
    for (int i = 0; i < 4; ++i) {
        item.rect[i] = (Detail::BOX[i] + (i % 2 ? config.dy : config.dx)) /
                       (i % 2 ? Detail::HEIGHT : Detail::WIDTH);
        result.item_bar[i] = std::clamp(item.rect[i], 0.0f, 1.0f);
    }
    result.item_bar_shown = item.shown;
    return result;
}
}  // namespace Port::Mh4gItemBar
