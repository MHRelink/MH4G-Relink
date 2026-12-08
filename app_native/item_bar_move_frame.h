// Optional layout-editor affordance; placement and saving stay in the existing HUD editor.
#pragma once

#include <algorithm>
#include <cmath>

namespace ItemBarMoveFrame {
struct Box {
    float x0 = 0, y0 = 0, x1 = 0, y1 = 0;
    bool valid = false;
};

inline Box frame(float x0, float y0, float x1, float y1, bool valid, float height) {
    if (!valid || !std::isfinite(x0) || !std::isfinite(y0) || !std::isfinite(x1) || !std::isfinite(y1) ||
        !std::isfinite(height) || x1 <= x0 || y1 <= y0 || height <= 0)
        return {};
    const float margin = .008f * height;
    return {x0 - margin, y0 - margin, x1 + margin, y1 + margin, true};
}

inline bool hit(const Box &box, float x, float y) {
    return box.valid && x >= box.x0 && x <= box.x1 && y >= box.y0 && y <= box.y1;
}

#ifdef IMGUI_VERSION
inline void draw(ImDrawList *dl, const Box &box, bool selected, float height) {
    if (!box.valid) return;
    const ImU32 color = selected ? IM_COL32(115, 240, 255, 255) : IM_COL32(85, 205, 225, 235);
    const float line = std::max(1.0f, height * .003f);
    const ImVec2 center((box.x0 + box.x1) * .5f, (box.y0 + box.y1) * .5f);
    const float arm = std::min(height * .022f, std::min(box.x1 - box.x0, box.y1 - box.y0) * .28f);
    const float head = arm * .35f;
    dl->AddRect(ImVec2(box.x0, box.y0), ImVec2(box.x1, box.y1), color, height * .006f, line);
    dl->AddCircleFilled(center, arm * 1.25f, IM_COL32(15, 35, 40, 210), 24);
    dl->AddLine(ImVec2(center.x - arm, center.y), ImVec2(center.x + arm, center.y), color, line);
    dl->AddLine(ImVec2(center.x, center.y - arm), ImVec2(center.x, center.y + arm), color, line);
    for (float sign : {-1.0f, 1.0f}) {
        const ImVec2 x_tip(center.x + sign * arm, center.y), y_tip(center.x, center.y + sign * arm);
        dl->AddLine(x_tip, ImVec2(x_tip.x - sign * head, center.y - head), color, line);
        dl->AddLine(x_tip, ImVec2(x_tip.x - sign * head, center.y + head), color, line);
        dl->AddLine(y_tip, ImVec2(center.x - head, y_tip.y - sign * head), color, line);
        dl->AddLine(y_tip, ImVec2(center.x + head, y_tip.y - sign * head), color, line);
    }
}
#endif
}  // namespace ItemBarMoveFrame
