#include "font.h"

#include "imgui.h"

#include <cstdint>

extern "C" {
extern const unsigned char mh4n_ui_sc_data_start[];
extern const unsigned char mh4n_ui_sc_data_end[];
}

namespace mh4n::zh_cn {

bool merge_fonts(ImFontAtlas& atlas, ImFont* body, ImFont* titles, float size_pixels) {
    if (!body || size_pixels <= 0.0f) return false;
    const int size = static_cast<int>(reinterpret_cast<std::uintptr_t>(mh4n_ui_sc_data_end) -
                                      reinterpret_cast<std::uintptr_t>(mh4n_ui_sc_data_start));
    auto merge = [&](ImFont* destination) {
        ImFontConfig cfg;
        cfg.MergeMode = true;
        cfg.DstFont = destination;
        cfg.FontDataOwnedByAtlas = false;  // The embedded read-only bytes live for the whole process.
        return atlas.AddFontFromMemoryTTF(const_cast<unsigned char*>(mh4n_ui_sc_data_start), size, size_pixels, &cfg) != nullptr;
    };
    const bool body_ok = merge(body);
    const bool titles_ok = !titles || titles == body || merge(titles);
    return body_ok && titles_ok;
}

}  // namespace mh4n::zh_cn
