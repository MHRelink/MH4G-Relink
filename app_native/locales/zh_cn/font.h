#pragma once

struct ImFont;
struct ImFontAtlas;

namespace mh4n::zh_cn {

// Add the bundled CJK source to the existing fonts, without adding/reordering fonts.
bool merge_fonts(ImFontAtlas& atlas, ImFont* body, ImFont* titles, float size_pixels);

}  // namespace mh4n::zh_cn
