#include "font.h"
#include "imgui.h"

#include <cassert>
#include <cstdio>
#include <initializer_list>

int main() {
    for (bool with_titles : {false, true}) {
        ImGui::CreateContext();
        ImGuiIO& io = ImGui::GetIO();
        io.BackendFlags |= ImGuiBackendFlags_RendererHasTextures;
        ImFontConfig cfg;
        cfg.SizePixels = 32.0f;
        ImFont* body = io.Fonts->AddFontDefaultVector(&cfg);
        ImFont* titles = with_titles ? io.Fonts->AddFontDefaultVector(&cfg) : nullptr;
        const float latin_advance = body->GetFontBaked(32.0f)->FindGlyphNoFallback('A')->AdvanceX;
        const int font_count = io.Fonts->Fonts.Size;
        assert(mh4n::zh_cn::merge_fonts(*io.Fonts, body, titles, 32.0f));
        assert(io.Fonts->Fonts.Size == font_count && io.Fonts->Fonts[0] == body);
        if (titles) assert(io.Fonts->Fonts[1] == titles);
        for (int i = 0; i < font_count; ++i) {
            ImFont* font = io.Fonts->Fonts[i];
            assert(font->Sources.Size == 2);
            assert(!font->Sources[1]->FontDataOwnedByAtlas);
            assert(body->Sources[1]->FontData == font->Sources[1]->FontData);
            assert(font->GetFontBaked(32.0f)->FindGlyphNoFallback('A')->AdvanceX == latin_advance);
            for (float size : {20.0f, 32.0f, 48.0f}) {
                for (ImWchar cp : {0x4E2D, 0x6587, 0x7B80, 0x4F53, 0x9F99, 0x9F98, 0xFF1A}) {
                    assert(font->IsGlyphInFont(cp));
                    const ImFontGlyph* glyph = font->GetFontBaked(size)->FindGlyphNoFallback(cp);
                    assert(glyph && glyph->Visible && glyph->AdvanceX > 0.0f && glyph->SourceIdx == 1);
                }
            }
        }
        ImGui::DestroyContext();
    }
    std::puts("PASS: CJK rasterization at 20/32/48px; body/title identities and Latin metrics preserved; shared static font lifetime");
}
