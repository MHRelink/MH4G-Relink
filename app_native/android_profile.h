#pragma once
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

// Supplied by the APK's GameProfile source set; the native engine has no game-specific defaults.
struct AndroidProfile {
    std::string name, display_name, version, library, save_marker, data_subdir;
    std::vector<uint32_t> titles;

    bool Accepts(uint64_t program) const {
        const uint32_t high = static_cast<uint32_t>(program >> 32);
        if (high != 0x00040000 && high != 0x0004000E) return false;
        for (uint32_t title : titles)
            if (title == static_cast<uint32_t>(program)) return true;
        return false;
    }

    bool Read(int argc, char* argv[]) {
        AndroidProfile next;
        std::string ids;
        for (int i = 1; i < argc; i += 2) {
            if (i + 1 >= argc) return false;
            const std::string key = argv[i], value = argv[i + 1];
            if (key == "--app-name") next.name = value;
            else if (key == "--display-name") next.display_name = value;
            else if (key == "--app-version") next.version = value;
            else if (key == "--game-code") next.library = value;
            else if (key == "--save-marker") next.save_marker = value;
            else if (key == "--game-titles") ids = value;
            else if (key == "--data-subdir") next.data_subdir = value;
            else return false;
        }
        if (next.name.empty() || next.version.empty() || next.library.empty() || next.save_marker.empty() || ids.empty())
            return false;
        for (const std::string* file : {&next.library, &next.save_marker})
            if (file->find_first_of("/\\") != std::string::npos || *file == "." || *file == "..") return false;
        if (!next.data_subdir.empty() &&
            (next.data_subdir.rfind("games/", 0) != 0 || next.data_subdir.size() <= 6 ||
             next.data_subdir.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_", 6) != std::string::npos)) return false;
        std::istringstream parts(ids);
        for (std::string id; std::getline(parts, id, ','); ) {
            if (id.size() != 8 || id.find_first_not_of("0123456789abcdefABCDEF") != std::string::npos) return false;
            next.titles.push_back(static_cast<uint32_t>(std::strtoul(id.c_str(), nullptr, 16)));
        }
        if (next.titles.empty() || ids.back() == ',') return false;
        if (next.display_name.empty()) next.display_name = next.name + " for Android";
        *this = std::move(next);
        return true;
    }
};

inline AndroidProfile& android_profile() {
    static AndroidProfile profile;
    return profile;
}

inline std::string android_profile_path(const char* base) {
    const std::string root = base ? base : ".";
    const auto& subdir = android_profile().data_subdir;
    return root + (subdir.empty() ? "" : "/" + subdir);
}

inline uint64_t android_prepared_title(const std::string& game) {
    std::ifstream in(game + "/exheader.bin", std::ios::binary);
    unsigned char bytes[0x208] = {};
    if (!in.read(reinterpret_cast<char*>(bytes), sizeof bytes)) return 0;
    uint64_t id = 0;
    for (int i = 7; i >= 0; --i) id = (id << 8) | bytes[0x200 + i];
    return id;
}
