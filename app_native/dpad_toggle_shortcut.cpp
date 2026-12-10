#include "dpad_toggle_shortcut.h"

#include "imgui.h"

namespace dpad_toggle_shortcut {

void draw(ImDrawList* list, ImVec2 center, float radius, bool dpad_on, bool pressed, float opacity) {
    if (radius <= 0) return;
    const ImU32 face = ImGui::GetColorU32(pressed ? ImVec4(.48f, .31f, .12f, opacity)
                                                   : ImVec4(.12f, .10f, .08f, opacity * .88f));
    const ImU32 rim = ImGui::GetColorU32(ImVec4(dpad_on ? .94f : .60f, dpad_on ? .70f : .56f, .30f, opacity));
    const ImU32 ink = ImGui::GetColorU32(ImVec4(.96f, .87f, .68f, opacity));
    list->AddCircleFilled(center, radius, face, 20);
    list->AddCircle(center, radius, rim, 20, radius * .12f);
    const float arm = radius * .38f, half = radius * .20f;
    list->AddRectFilled(ImVec2(center.x - half, center.y - arm), ImVec2(center.x + half, center.y + arm), ink, half * .35f);
    list->AddRectFilled(ImVec2(center.x - arm, center.y - half), ImVec2(center.x + arm, center.y + half), ink, half * .35f);
    list->AddCircleFilled(center, radius * .16f, dpad_on ? rim : face, 12);
}

}  // namespace dpad_toggle_shortcut
