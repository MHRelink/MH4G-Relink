// Verified MH4G v1.2 hooks for the shared layout arranger; no MH4U gameplay hooks.
#pragma once

#include "../game_addr.h"
#include <cstring>
#include <string>
#include <vector>

extern "C" {
#include "recomp.h"
}

namespace Port::Mh4gSingleScreen {

inline bool Install(const RCodeInfo& info, RHookFn frame, RHookFn draw, std::vector<std::string>& log) {
#if !__has_include("mh4g/onescreen_table.h")
    log.emplace_back("MH4G built-in single screen: Japanese layout table missing; disabled");
    return false;
#endif
    // A code MOD already moves these menus; only the original Japanese update is supported.
    if (info.title_id != 0x000400000011d700ull || info.text_base != 0x00100000 ||
        info.text_size != 0x00ccdcd4 || info.text_crc32 != 0xabc3b6db) {
        log.emplace_back("MH4G built-in single screen: original v1.2 code required; disabled for code MODs");
        return false;
    }
    constexpr std::pair<u32, u32> addresses[] = {
        {0x01057534, 0x01037ea0}, {0x00ae655c, 0x00acf410}, {0x0109cdc8, 0x0107bfb8},
        {0x00fb6b7c, 0x00f976b8}, {0x005deb68, 0x005c7c6c}, {0x00ae6b78, 0x00acfa2c},
    };
    for (const auto& address : addresses) {
        const auto& table = GameAddressTable();
        if (!std::binary_search(table.begin(), table.end(), address)) {
            log.emplace_back("MH4G built-in single screen: missing verified layout address; rebuild the game library");
            return false;
        }
    }
    const auto unique_hook = [&](const char* name, u32 address) {
        u32 count = 0;
        if (info.hook_names && info.hook_addrs) {
            for (u32 i = 0; i < info.hook_count; ++i) {
                if (!info.hook_names[i] || std::strcmp(info.hook_names[i], name)) continue;
                if (info.hook_addrs[i] != address) return false;
                ++count;
            }
        }
        return count == 1;
    };
    if (!unique_hook("sMhMain::frame", 0x00ade220) ||
        !unique_hook("nLayout::objectConstants", 0x00acf458) || !info.set_hook) {
        log.emplace_back("MH4G built-in single screen: incompatible hook metadata; rebuild the game library");
        return false;
    }
    if (!info.set_hook(0x00ade220, frame) || !info.set_hook(0x00acf458, draw)) {
        log.emplace_back("MH4G built-in single screen: could not register Japanese hooks; disabled");
        return false;
    }
    log.emplace_back("MH4G built-in single screen: verified Japanese frame 00ADE220 and layout 00ACF458 enabled");
    return true;
}

}  // namespace Port::Mh4gSingleScreen
