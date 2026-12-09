#include "app/app.h"

#include "pc.h"

// what the runtime asks of the game; strings must be set, hooks may stay null
const app::GameInfo app::kGame = {
    .title = L"Curse of the Were-Rabbit Recompiled", // window and splash
    .short_title = L"Were-Rabbit",               // message boxes
    .name = L"WereRabbit",                      // window classes, crash dumps, handover event
    .log = "wererabbit",                        // log file prefix
    .settings = "settings.toml",          // settings file beside the exe
    .splash = L"splash",                  // optional splash.png or splash.bmp beside the exe
    .missing = L"Put the game in the assets folder: its disc image (.iso), or default.xbe with its folders beside it.",
    .images = {{"default.xbe", "WereRabbit"}},  // each recompiled xbe and its exe, for title launches
    .options =                            // game settings kept in the settings file
        {
            {"keyboard_mouse", &pc::Get().keyboard, nullptr},
            {"mouse_look", &pc::Get().mouse_look, nullptr},
            {"mouse_sensitivity", nullptr, &pc::Get().mouse_sens},
            {"mouse_invert_x", &pc::Get().mouse_invert_x, nullptr},
            {"wheel_invert", &pc::Get().wheel_invert, nullptr},
            {"camera_speed", nullptr, &pc::Get().cam_speed},
            {"stick_deadzone", nullptr, &pc::Get().deadzone},
            {"rumble", nullptr, &pc::Get().rumble},
            {"master_volume", nullptr, &pc::Get().volume},
            {"mute_in_background", &pc::Get().bg_mute, nullptr},
            {"pause_in_background", &pc::Get().bg_pause, nullptr},
            {"show_fps", &pc::Get().show_fps, nullptr},
            {"hide_hud", &pc::Get().hide_hud, nullptr},
            {"monitor", nullptr, &pc::Get().monitor},
            {"skip_intro", &pc::Get().skip_intro, nullptr},
            {"depth_of_field", &pc::Get().dof, nullptr},
            {"glow", &pc::Get().glow, nullptr},
            {"heat_haze", &pc::Get().heat_haze, nullptr},
            {"detail_distance", nullptr, &pc::Get().lod},
            {"field_of_view", nullptr, &pc::Get().fov},
            {"discord_status", &pc::Get().discord, nullptr},
            {"button_hints", &pc::Get().hints, nullptr},
        },
    .load = pc::Load,                     // reads more from the settings file's toml::table
    .save = pc::Save,                     // writes more into it
    .init = nullptr,                      // after the settings load, before the window and boot
    .loaded = nullptr,                    // image in memory, before its entry point runs
    .window = pc::Window,                 // the game window is up
#ifdef _WIN32
    .message = pc::Message,               // window messages first; true takes one
#else
    .event = pc::Event,                   // Linux: SDL events first; true takes one
#endif
    .ui = pc::Ui,                         // ImGui drawing each frame
    .pad = pc::Pad,                       // changes a polled pad
    .rumble = pc::Rumble,                 // changes a rumble before it is set
    .frame = pc::Frame,                   // game thread, after each present
    .hdd = pc::Hdd,                       // the console hard disk folder
};
