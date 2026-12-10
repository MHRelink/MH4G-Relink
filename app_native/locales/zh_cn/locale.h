// Optional Simplified Chinese settings text; game messages and fonts are separate.
#pragma once
#include <cstring>

inline const char* settings_zh_cn_text(const char* english) {
    static const struct { const char *en, *zh; } messages[] = {
#include "messages.inc"
#include "inline.inc"
#include "help.inc"
#include "native_ui.inc"
#include "touch_profiles.inc"
#if __has_include("pc_launcher.inc")
#include "pc_launcher.inc"
#endif
    };
    for (const auto& message : messages)
        if (!std::strcmp(english, message.en)) return message.zh;
    return english;
}
