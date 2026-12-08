// Stable language settings; deleting the optional zh_cn directory restores the original choices.
#pragma once
#include <algorithm>
#include <cctype>
#include <string>
#include "settings_locale.h"

namespace SettingsLanguage {
enum { English, Spanish, SimplifiedChinese };
inline constexpr const char* keys[] = {
    "auto", "en", "es",
#if SETTINGS_HAS_ZH_CN
    "zh-CN",
#endif
};

inline int from_locale(const char* language, const char* country = nullptr) {
    std::string tag = language ? language : "";
    std::string region = country ? country : "";
    auto normalize = [](std::string& value) {
        std::transform(value.begin(), value.end(), value.begin(), [](unsigned char c) {
            return c == '_' ? '-' : static_cast<char>(std::tolower(c));
        });
    };
    normalize(tag);
    normalize(region);
    if (tag == "es" || tag.rfind("es-", 0) == 0) return Spanish;
#if SETTINGS_HAS_ZH_CN
    if (tag == "zh" || tag.rfind("zh-", 0) == 0) {
        const bool traditional = tag.find("hant") != std::string::npos ||
            tag.find("-tw") != std::string::npos || tag.find("-hk") != std::string::npos ||
            tag.find("-mo") != std::string::npos || region == "tw" || region == "hk" || region == "mo";
        if (!traditional) return SimplifiedChinese;
    }
#endif
    return English;
}

inline int resolve(int choice, int system_language) {
    if (choice == 0) return system_language;
    if (choice == 2) return Spanish;
#if SETTINGS_HAS_ZH_CN
    if (choice == 3) return SimplifiedChinese;
#endif
    return English;
}
}  // namespace SettingsLanguage
