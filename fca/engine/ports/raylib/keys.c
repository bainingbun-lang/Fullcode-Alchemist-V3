#include <raylib.h>

static const int keys[] = {FCA_KEYS};
static const char *labels[] = {FCA_LABELS};
static const int cells[] = {FCA_CELLS};
enum { COUNT = sizeof(keys) / sizeof(keys[0]) };
static bool held[COUNT];

void __real_EndDrawing(void);

static Rectangle area(int cell)
{
    float side = GetScreenHeight() / 7.0f;
    if (cell < 4) {
        static const float column[] = {0, 2, 1, 1}, row[] = {1, 1, 0, 2};
        return (Rectangle){side / 4 + column[cell] * side, GetScreenHeight() - side / 4 - (row[cell] + 1) * side, side, side};
    }
    int slot = cell - 4;
    return (Rectangle){GetScreenWidth() - side / 4 - (slot % 2 + 1) * side * 1.5f,
                       GetScreenHeight() - side / 4 - (slot / 2 + 1) * side, side * 1.5f, side};
}

void __wrap_EndDrawing(void)
{
    bool down[COUNT] = {0};
    for (int i = 0; i < COUNT; ++i) {
        Rectangle button = area(cells[i]);
        for (int touch = 0; touch < GetTouchPointCount(); ++touch)
            down[i] |= CheckCollisionPointRec(GetTouchPosition(touch), button);
        int font = (int)button.height / 3;
        DrawRectangleRec((Rectangle){button.x + 2, button.y + 2, button.width - 4, button.height - 4},
                         Fade(DARKGRAY, down[i] ? 0.8f : 0.4f));
        DrawText(labels[i], (int)(button.x + (button.width - MeasureText(labels[i], font)) / 2),
                 (int)(button.y + (button.height - font) / 2), font, Fade(WHITE, 0.8f));
    }
    __real_EndDrawing();
    for (int i = 0; i < COUNT; ++i) {
        if (down[i] == held[i]) continue;
        PlayAutomationEvent((AutomationEvent){.type = down[i] ? 2 : 1, .params = {keys[i]}});
        held[i] = down[i];
    }
}
