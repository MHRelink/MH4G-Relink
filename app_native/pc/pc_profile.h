// PC game identity and paths stay separate from the shared UI and runtime.
#pragma once
#include <cstdint>
#include <string>

struct PcProfile {
    const char* key;
    const char* name;
    const char* library;
    const char* library_id;
    const char* tools_zip;
    const char* save_name;
    bool japanese;

    bool accepts_title(std::uint64_t title) const {
        const auto high = title >> 32;
        const auto low = title & 0xffffffffull;
        return (high == 0x00040000ull || high == 0x0004000eull) &&
               (japanese ? low == 0x0011d700ull : low == 0x00126300ull || low == 0x00126100ull);
    }
};

inline constexpr PcProfile kPcProfiles[] = {
    {"mh4u", "MH4U (USA / EUR)", "mh4u_code_native.dll", MH4U_PC_CODE_ID,
     "builder_tools_mh4u.zip", "MH4U", false},
    {"mh4g", "MH4G (JPN)", "mh4g_code_native.dll", MH4G_PC_CODE_ID,
     "builder_tools_mh4g.zip", "MH4G", true},
};
inline const PcProfile* g_pc_profile = &kPcProfiles[0];
inline const PcProfile& pc_profile() { return *g_pc_profile; }
inline bool pc_select_profile(const std::string& key) {
    for (const auto& profile : kPcProfiles) {
        if (key == profile.key) {
            g_pc_profile = &profile;
            return true;
        }
    }
    return false;
}
