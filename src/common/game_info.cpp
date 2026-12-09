#include "app/app.h"

#include <windows.h>

namespace {
// The renderer fills the whole window every frame, so the window is never erased or painted with GDI. Under Wine
// on X11 that paint lands on top of the Vulkan output and the window stays black.
bool Message(void* hwnd, uint32_t msg, uintptr_t, intptr_t, intptr_t* result) {
    if (msg == WM_ERASEBKGND) {
        *result = 1;
        return true;
    }
    if (msg == WM_PAINT) {
        ValidateRect(static_cast<HWND>(hwnd), nullptr);
        *result = 0;
        return true;
    }
    return false;
}
}  // namespace

// what the runtime asks of the game; strings must be set, hooks may stay null
const app::GameInfo app::kGame = {
    .title = L"Were-Rabbit Recomp",               // window and splash
    .short_title = L"Were-Rabbit",               // message boxes
    .name = L"WereRabbit",                      // window classes, crash dumps, handover event
    .log = "wererabbit",                        // log file prefix
    .settings = "settings.toml",          // settings file beside the exe
    .splash = L"splash",                  // optional splash.png or splash.bmp beside the exe
    .missing = L"Put the game in the assets folder: its disc image (.iso), or default.xbe with its folders beside it.",
    .images = {{"default.xbe", "WereRabbit"}},  // each recompiled xbe and its exe, for title launches
    .options = {},                        // game settings kept in the settings file
    .load = nullptr,                      // reads more from the settings file's toml::table
    .save = nullptr,                      // writes more into it
    .init = nullptr,                      // after the settings load, before the window and boot
    .loaded = nullptr,                    // image in memory, before its entry point runs
    .window = nullptr,                    // the game window is up
    .message = Message,                   // window messages first; true takes one
    .ui = nullptr,                        // ImGui drawing each frame
    .pad = nullptr,                       // changes a polled pad
    .rumble = nullptr,                    // changes a rumble before it is set
};
