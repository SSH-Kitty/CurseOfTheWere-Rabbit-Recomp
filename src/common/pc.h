// PC features around the game: keyboard and mouse, control tweaks, window behaviour, audio volume, FPS counter,
// saves in the user's Saved Games folder. Settings live in settings.toml (game_info.cpp lists them).
#pragma once
#include <cstdint>
#include <filesystem>
#include <string>

namespace input {
struct Pad;
}

namespace pc {

struct Settings {
    bool keyboard = true;      // keyboard and mouse act as controller 1
    bool mouse_look = true;    // mouse moves the camera (right stick); hides and holds the cursor
    uint32_t mouse_sens = 5;   // 1..20
    bool mouse_invert_x = false;
    bool wheel_invert = false;  // wheel up zooms in, or out
    uint32_t cam_speed = 100;  // controller right stick, percent
    uint32_t deadzone = 0;     // controller sticks, percent of full; 0 leaves the game's own
    uint32_t rumble = 100;     // percent
    uint32_t volume = 100;     // master, percent
    bool bg_mute = true;       // silent while the window is not in front
    bool bg_pause = false;     // the game stops while the window is not in front
    bool show_fps = false;
    uint32_t monitor = 0;      // display the window opens on, index in EnumDisplayMonitors order
    bool skip_intro = true;    // the logo and legal movie at start
    bool dof = true;           // the game's depth of field
    bool glow = true;          // the game's glow (bloom)
    bool heat_haze = true;     // the game's heat haze
    uint32_t lod = 0;          // detail distance: 0 the game's, 1..3 detailed models further out
    uint32_t fov = 100;        // field of view, percent of the game's
    bool hints = false;        // the button hints bar at the bottom of the Pesto-Pal menus
    bool discord = true;       // Discord status, when discord_client_id is set (from the next start)
    bool hide_hud = false;     // F6 or Graphics: no HUD in play (menus still show)
    // Cheats section; not saved, every start begins without them
    bool free_cam = false;     // F5: the camera leaves Wallace and Gromit and flies, HUD hidden (devtools.cpp)
    uint32_t game_speed = 100; // percent of normal game time, 10..300 (the free camera keeps real time)
    bool particles = true;     // the game's "Show Particles"
    bool shadows = true;       // the game's "Entity Shadows"
};
Settings& Get();

uint32_t MonitorCount();
void MoveToMonitor(uint32_t index);  // then applies the display settings
void RequestDisplayApply();          // display settings applied once they stop changing for a moment

// GameInfo hooks
void Load(const void* table);
void Save(void* table);
void Window(void* hwnd);
#ifdef _WIN32
bool Message(void* hwnd, uint32_t msg, uintptr_t wp, intptr_t lp, intptr_t* result);
#else
bool Event(const void* sdl_event);  // Linux: SDL events on the window thread
#endif
void Ui(double fps);
void Pad(int port, input::Pad& pad);
void Rumble(int port, uint16_t& left, uint16_t& right);
void Frame();
std::filesystem::path Hdd();
bool HasSave();     // a saved game exists
void ResumeKeys();  // presses A twice, later, to load the saved game from the Saved Games screen

bool HideHud();  // the HUD is hidden now: Hide HUD or Free Camera on and no menu open
float GameSpeed();  // the game's time step scale now: Game Speed, 1 while a menu is open
// developer tools: F5 toggles the free camera. With it on, view = the free camera's view matrix (16 floats, D3D
// row-vector layout) built from the game's own (used once, to start where the game's camera is); false when off.
bool FreeCamView(const float* game_view, float* view);

void StartDiscord(const std::string& client_id);  // discord.cpp
void StartLocation();  // location.cpp: follows which district, arena or area the game loads
void LocationFrame();  // game thread, each frame
void NoteScreen(uint32_t screen);  // an overlay screen is drawing (devtools.cpp hook)
void ScreensFrame();  // game thread, each frame
// any thread: false while no level is loaded (title, main menu); else the place the last level load was ("Town
// Center", the game's map names; empty if not known) and "Day" / "Night"
bool Location(std::string& place, std::string& time);
bool InLevel();  // game thread: a level is loaded (not the title or main menu)

}  // namespace pc
