#pragma once

#include <string>

namespace mh4n::hub_backend {

inline constexpr char kDefaultServer[] = "hub.mekcck.online";
inline constexpr char kPreviousDefaultServer[] = "hunterhubid-gu-hub.duckdns.org";

inline std::string MigrateServerSetting(const std::string& value) {
    return value == kPreviousDefaultServer ? std::string{} : value;
}

constexpr const char* DefaultMatchmakingKey() {
#ifdef __ANDROID__
    return "public-phone";
#else
    return "";
#endif
}

}  // namespace mh4n::hub_backend
