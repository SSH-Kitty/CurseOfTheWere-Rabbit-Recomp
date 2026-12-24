#include "pc.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <shlobj.h>
#else
#include <strings.h>

#include <thread>

#include <SDL3/SDL.h>
#endif

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cfloat>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

#include <imgui.h>
#include <toml++/toml.hpp>

#include "app/app.h"
#include "audio/audio.h"
#include "core/diag.h"
#include "core/input.h"
#include "core/log.h"
#include "gpu/backend.h"
#include "gpu/texturedumper.h"
#include "kernel/kernel.h"

#ifdef _WIN32
#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "ole32.lib")
#endif

namespace pc {

std::filesystem::path DataDir();

Settings& Get() {
    static Settings s;
    return s;
}

namespace {

using clock = std::chrono::steady_clock;

#ifdef _WIN32
HWND Hwnd() { return static_cast<HWND>(app::Window()); }
bool InFront() { return GetForegroundWindow() == Hwnd(); }
bool KeyDown(int vk) { return (GetAsyncKeyState(vk) & 0x8000) != 0; }
#else
// Linux: binds keep Windows' virtual key codes, so settings.toml reads the same everywhere; SDL tells their state
enum : int {
    VK_LBUTTON = 0x01, VK_RBUTTON = 0x02, VK_MBUTTON = 0x04, VK_XBUTTON1 = 0x05, VK_XBUTTON2 = 0x06,
    VK_BACK = 0x08, VK_TAB = 0x09, VK_RETURN = 0x0D, VK_SHIFT = 0x10, VK_CONTROL = 0x11, VK_MENU = 0x12,
    VK_ESCAPE = 0x1B, VK_SPACE = 0x20, VK_LEFT = 0x25, VK_UP = 0x26, VK_RIGHT = 0x27, VK_DOWN = 0x28,
    VK_F1 = 0x70, VK_F2, VK_F3, VK_F4, VK_F5, VK_F6, VK_F7, VK_F8, VK_F9, VK_F10, VK_F11, VK_F12,
};
#define _stricmp strcasecmp

SDL_Window* Win() { return static_cast<SDL_Window*>(app::Window()); }
bool InFront() { return Win() && (SDL_GetWindowFlags(Win()) & SDL_WINDOW_INPUT_FOCUS); }

bool KeyDown(int vk) {
    SDL_MouseButtonFlags mouse = SDL_GetMouseState(nullptr, nullptr);
    switch (vk) {
        case VK_LBUTTON: return mouse & SDL_BUTTON_LMASK;
        case VK_RBUTTON: return mouse & SDL_BUTTON_RMASK;
        case VK_MBUTTON: return mouse & SDL_BUTTON_MMASK;
        case VK_XBUTTON1: return mouse & SDL_BUTTON_X1MASK;
        case VK_XBUTTON2: return mouse & SDL_BUTTON_X2MASK;
    }
    const bool* k = SDL_GetKeyboardState(nullptr);
    if (vk >= 'A' && vk <= 'Z') return k[SDL_SCANCODE_A + (vk - 'A')];
    if (vk >= '1' && vk <= '9') return k[SDL_SCANCODE_1 + (vk - '1')];
    if (vk >= VK_F1 && vk <= VK_F12) return k[SDL_SCANCODE_F1 + (vk - VK_F1)];
    switch (vk) {
        case '0': return k[SDL_SCANCODE_0];
        case VK_BACK: return k[SDL_SCANCODE_BACKSPACE];
        case VK_TAB: return k[SDL_SCANCODE_TAB];
        case VK_RETURN: return k[SDL_SCANCODE_RETURN] || k[SDL_SCANCODE_KP_ENTER];
        case VK_SHIFT: return k[SDL_SCANCODE_LSHIFT] || k[SDL_SCANCODE_RSHIFT];
        case VK_CONTROL: return k[SDL_SCANCODE_LCTRL] || k[SDL_SCANCODE_RCTRL];
        case VK_MENU: return k[SDL_SCANCODE_LALT] || k[SDL_SCANCODE_RALT];
        case VK_ESCAPE: return k[SDL_SCANCODE_ESCAPE];
        case VK_SPACE: return k[SDL_SCANCODE_SPACE];
        case VK_LEFT: return k[SDL_SCANCODE_LEFT];
        case VK_UP: return k[SDL_SCANCODE_UP];
        case VK_RIGHT: return k[SDL_SCANCODE_RIGHT];
        case VK_DOWN: return k[SDL_SCANCODE_DOWN];
    }
    return false;
}

// mouse look moves in relative mode: the window thread adds up the motion (Event), polls take it
std::atomic<int> g_mouse_dx{0}, g_mouse_dy{0};
#endif

// ---- keyboard and mouse bindings ----

// what a key drives on the pad
enum Target : int {
    kUp, kDown, kLeft, kRight, kStart, kBack, kLStick, kRStick,  // buttons bits 0..7
    kA, kB, kX, kY, kBlack, kWhite, kLT, kRT,                    // analog 0..7
    kMoveUp, kMoveDown, kMoveLeft, kMoveRight,                   // left stick
    kLookUp, kLookDown, kLookLeft, kLookRight,                   // right stick
    kTargets
};
const char* kTargetNames[kTargets] = {"dpad_up",   "dpad_down",  "dpad_left",  "dpad_right", "start",     "back",
                                      "left_stick", "right_stick", "a",         "b",          "x",         "y",
                                      "black",      "white",      "left_trigger", "right_trigger", "move_up", "move_down",
                                      "move_left",  "move_right", "look_up",    "look_down",  "look_left", "look_right"};

struct KeyName {
    const char* name;
    int vk;
};
const KeyName kKeys[] = {
    {"Space", VK_SPACE},     {"Enter", VK_RETURN},       {"Escape", VK_ESCAPE},  {"Tab", VK_TAB},
    {"Backspace", VK_BACK},  {"Shift", VK_SHIFT},        {"Ctrl", VK_CONTROL},   {"Alt", VK_MENU},
    {"Up", VK_UP},           {"Down", VK_DOWN},          {"Left", VK_LEFT},      {"Right", VK_RIGHT},
    {"MouseLeft", VK_LBUTTON}, {"MouseRight", VK_RBUTTON}, {"MouseMiddle", VK_MBUTTON},
    {"Mouse4", VK_XBUTTON1}, {"Mouse5", VK_XBUTTON2},
    {"F1", VK_F1}, {"F2", VK_F2}, {"F3", VK_F3}, {"F4", VK_F4}, {"F5", VK_F5}, {"F6", VK_F6}, {"F7", VK_F7}, {"F8", VK_F8},
    {"F9", VK_F9}, {"F10", VK_F10},
};

int KeyOf(const std::string& name) {
    if (name.size() == 1 && std::isalnum(static_cast<unsigned char>(name[0])))
        return std::toupper(static_cast<unsigned char>(name[0]));
    for (const KeyName& k : kKeys)
        if (_stricmp(k.name, name.c_str()) == 0) return k.vk;
    return 0;
}
std::string NameOf(int vk) {
    if ((vk >= 'A' && vk <= 'Z') || (vk >= '0' && vk <= '9')) return std::string(1, char(vk));
    for (const KeyName& k : kKeys)
        if (k.vk == vk) return k.name;
    return "";
}

std::vector<int> g_binds[kTargets];
std::string g_discord_id;  // discord_client_id: the Discord application whose name shows as the game, empty: ours
// the project's own Discord application ("Curse of the Were-Rabbit Recompiled", art asset "logo"); an application id
// is public, every game with a Discord status ships its own
constexpr char kDiscordApp[] = "1581743914300215448";
bool g_binds_loaded = false;  // Load runs only when a settings file exists

void DefaultBinds() {
    auto set = [](Target t, std::initializer_list<int> keys) { g_binds[t] = keys; };
    set(kMoveUp, {'W'});
    set(kMoveDown, {'S'});
    set(kMoveLeft, {'A'});
    set(kMoveRight, {'D'});
    set(kLookUp, {'I'});
    set(kLookDown, {'K'});
    set(kLookLeft, {'J'});
    set(kLookRight, {'L'});
    set(kUp, {VK_UP});
    set(kDown, {VK_DOWN});
    set(kLeft, {VK_LEFT});
    set(kRight, {VK_RIGHT});
    set(kA, {VK_SPACE, VK_RETURN});
    set(kB, {'Q', VK_BACK});
    set(kX, {'E'});
    set(kY, {'R'});
    set(kWhite, {'Z'});
    set(kBlack, {'C'});
    set(kLT, {VK_RBUTTON});
    set(kRT, {VK_LBUTTON});
    set(kStart, {VK_ESCAPE});
    set(kBack, {VK_TAB});
    set(kLStick, {VK_SHIFT});
    set(kRStick, {VK_MBUTTON});
}

bool Held(Target t) {
    for (int vk : g_binds[t])
        if (KeyDown(vk)) return true;
    return false;
}

// Mouse look: the cursor goes back to the window's centre after each poll and its distance from there is the
// movement. Raw input would stop at the screen edge on XWayland (no pointer lock without a centred, hidden cursor),
// so this works the same on Windows, Wine and Proton.
std::atomic<int> g_wheel{0};  // notches, window thread to game thread

// A game menu is open: the UI manager (0x3AA578) has a focused widget (+0x190); in play it has none. Menus get the
// cursor and clicks, play gets mouse look.
std::atomic<bool> g_in_menu{true};
bool InMenu() {
    uint32_t ui = *static_cast<uint32_t*>(kernel::HostPtr(0x3AA578));
    return ui && *static_cast<uint32_t*>(kernel::HostPtr(ui + 0x190));
}

// In play: the game built its 3D view lately (FreeCamView runs on every view build; the paused game builds none and
// draws its Pesto-Pal with the stored one) and no menu has focus. A focused widget alone misses the Options pages.
std::atomic<int64_t> g_view_built{0};  // steady clock ticks
bool InPlay() {
    return !InMenu() && clock::now().time_since_epoch().count() - g_view_built < std::chrono::duration_cast<clock::duration>(std::chrono::milliseconds(200)).count();
}

// In a level: the camera entity [0x391A80] exists (0 on the title and main menu, set once a level is loaded)
}  // namespace
bool InLevel() { return *static_cast<uint32_t*>(kernel::HostPtr(0x391A80)) != 0; }
namespace {

// the cursor shows in menus and hides in play (WM_SETCURSOR reads g_in_menu)
#ifndef _WIN32
// window thread: relative mouse (hidden, held) in play with mouse look, the cursor hidden in play when fullscreen
void ApplyCursor() {
    const Settings& s = Get();
    bool play = s.keyboard && !g_in_menu;
    SDL_SetWindowRelativeMouseMode(Win(), play && s.mouse_look);
    if (play && (s.mouse_look || app::Get().display_mode != app::DisplayMode::Windowed)) SDL_HideCursor();
    else SDL_ShowCursor();
}

void SetMenuCursor(bool menu) {
    if (menu == g_in_menu.exchange(menu)) return;
    SDL_RunOnMainThread([](void*) { ApplyCursor(); }, nullptr, false);
}

bool MouseDelta(int& dx, int& dy) {
    dx = g_mouse_dx.exchange(0);
    dy = g_mouse_dy.exchange(0);
    return true;
}
#else
void SetMenuCursor(bool menu) {
    if (menu == g_in_menu.exchange(menu)) return;
    PostMessageW(Hwnd(), WM_SETCURSOR, WPARAM(Hwnd()), MAKELPARAM(HTCLIENT, WM_MOUSEMOVE));
    if (menu) ClipCursor(nullptr);
}

bool MouseDelta(int& dx, int& dy) {
    RECT r;
    if (!GetClientRect(Hwnd(), &r)) return false;
    POINT c{(r.right - r.left) / 2, (r.bottom - r.top) / 2}, p;
    ClientToScreen(Hwnd(), &c);
    if (!GetCursorPos(&p)) return false;
    dx = p.x - c.x;
    dy = p.y - c.y;
    if (dx || dy) SetCursorPos(c.x, c.y);
    return true;
}
#endif

// ---- display apply after a pause in changes ----
std::atomic<int64_t> g_display_due{0};  // steady clock ticks, 0 none

int64_t Now() { return clock::now().time_since_epoch().count(); }

int16_t Clamp16(float v) { return int16_t(std::clamp(v, -32767.0f, 32767.0f)); }

// radial deadzone, the rest scaled back to full range
void Deadzone(int16_t& x, int16_t& y, float dz) {
    float fx = x, fy = y, mag = std::sqrt(fx * fx + fy * fy);
    if (mag <= dz * 32767.0f) {
        x = y = 0;
        return;
    }
    float scale = std::min((mag - dz * 32767.0f) / (32767.0f * (1.0f - dz)), 1.0f) * 32767.0f / mag;
    x = Clamp16(fx * scale);
    y = Clamp16(fy * scale);
}

// Dev aid: XBE_PAD_FILE=<path> presses the button named in that file (up down left right start back a b x y,
// sleft sright for the left stick), or "shot" for an F11 capture, "freecam" / "hud" for F5 / F6, on port 0 for 150 ms, then deletes the file, so an
// agent can drive the menus without a controller.
// Resume (main menu): A presses queued by ResumeKeys, to open the saved game and press Load on the Saved Games screen
clock::time_point g_resume_at[2];
int g_resume_n = 0;

// a short note in the bottom right corner ("Screenshot saved"), shown for 1.5 s; written by the game thread, read by
// the render thread
std::atomic<const char*> g_note{nullptr};
std::atomic<int64_t> g_note_at{0};
void Note(const char* text) {
    g_note = text;
    g_note_at = Now();
}

// F12: the next frame as a PNG in <data folder>/screenshots
void Screenshot() {
    std::filesystem::path dir = DataDir();
    gpu::texturedumper::RequestScreenshot((dir.empty() ? app::ExeDir() : dir) / "screenshots");
    Note("Screenshot saved");
}

void DevPad(input::Pad& pad) {
    auto t0 = clock::now();
    if (g_resume_n && t0 > g_resume_at[g_resume_n - 1] + std::chrono::milliseconds(400)) {
        g_resume_n = 0;
        gpu::g_hide = false;
    }
    for (int i = 0; i < g_resume_n; i++)
        if (t0 >= g_resume_at[i] && t0 < g_resume_at[i] + std::chrono::milliseconds(150)) {
            pad.connected = true;
            pad.analog[0] = 255;
        }
    static const char* file = std::getenv("XBE_PAD_FILE");
    if (!file) return;
    static clock::time_point until{}, checked{};
    static uint16_t buttons = 0;
    static int analog = -1;
    static int16_t lx = 0, ly = 0, rx = 0, ry = 0;
    auto now = clock::now();
    if (now >= until && now - checked > std::chrono::milliseconds(50)) {
        checked = now;
        buttons = 0;
        analog = -1;
        lx = ly = rx = ry = 0;
        if (FILE* f = std::fopen(file, "r")) {
            char name[16] = {};
            std::fscanf(f, "%15s", name);
            std::fclose(f);
            std::remove(file);
            if (!std::strcmp(name, "shot")) gpu::g_capture = true;  // an F11 capture of the next frame
            if (!std::strcmp(name, "f12")) Screenshot();
            if (!std::strcmp(name, "freecam")) Get().free_cam = !Get().free_cam;  // F5
            if (!std::strcmp(name, "hud")) Get().hide_hud = !Get().hide_hud;      // F6
            const char* names[] = {"up", "down", "left", "right", "start", "back"};
            for (int i = 0; i < 6; i++)
                if (!std::strcmp(name, names[i])) buttons = uint16_t(1u << i);
            const char* faces[] = {"a", "b", "x", "y", "black", "white", "lt", "rt"};
            for (int i = 0; i < 8; i++)
                if (!std::strcmp(name, faces[i])) analog = i;
            if (!std::strcmp(name, "sleft")) lx = -32767;
            if (!std::strcmp(name, "sright")) lx = 32767;
            if (!std::strcmp(name, "sup")) ly = 32767;      // walk forward, 1 s
            if (!std::strcmp(name, "sdown")) ly = -32767;
            if (!std::strcmp(name, "rleft")) rx = -32767;   // turn the camera, 1 s
            if (!std::strcmp(name, "rright")) rx = 32767;
            if (!std::strcmp(name, "rup")) ry = 32767;
            if (!std::strcmp(name, "rdown")) ry = -32767;
            until = now + std::chrono::milliseconds(ly || rx || ry ? 1000 : 150);
        }
    }
    if (now < until) {
        pad.connected = true;
        pad.buttons |= buttons;
        if (analog >= 0) pad.analog[analog] = 255;
        if (lx) pad.lx = lx;
        if (ly) pad.ly = ly;
        if (rx) pad.rx = rx;
        if (ry) pad.ry = ry;
    }
}

#ifndef _WIN32
// the display list belongs to the main thread, which changes it when a monitor is plugged in; asked there (at once
// when this already is the main thread)
std::vector<SDL_DisplayID> Monitors() {
    std::vector<SDL_DisplayID> v;
    SDL_RunOnMainThread(
        [](void* out) {
            int n = 0;
            if (SDL_DisplayID* ids = SDL_GetDisplays(&n)) {
                static_cast<std::vector<SDL_DisplayID>*>(out)->assign(ids, ids + n);
                SDL_free(ids);
            }
        },
        &v, true);
    return v;
}
#else
std::vector<HMONITOR> Monitors() {
    std::vector<HMONITOR> v;
    EnumDisplayMonitors(
        nullptr, nullptr,
        [](HMONITOR m, HDC, LPRECT, LPARAM p) -> BOOL {
            reinterpret_cast<std::vector<HMONITOR>*>(p)->push_back(m);
            return TRUE;
        },
        reinterpret_cast<LPARAM>(&v));
    return v;
}
#endif

app::DisplayMode g_last_full = app::DisplayMode::Borderless;  // Alt+Enter returns to it from windowed

// The game's own debug options (registered by sub_000C9xxx with these names), set from ours each frame. Only a
// change is written, so the game may still switch an effect off itself (cutscenes) while ours is on.
void GameOptions() {
    struct Flag {
        uint32_t va;
        bool Settings::*on;
        int last;
    };
    static Flag flags[] = {{0x38C7E0, &Settings::dof, -1},  // "Depth Of Field"
                           {0x38C7E1, &Settings::glow, -1},  // "Glow"
                           {0x389791, &Settings::heat_haze, -1},   // "Heat Haze"
                           {0x389790, &Settings::particles, -1},   // "Show Particles"
                           {0x3880D0, &Settings::shadows, -1}};    // "Entity Shadows"
    const Settings& s = Get();
    for (Flag& f : flags) {
        int want = s.*f.on;
        // off is held every frame (level loads set the flags again), on is written once
        if (!want || want != f.last) *static_cast<uint8_t*>(kernel::HostPtr(f.va)) = uint8_t(want);
        f.last = want;
    }
    // "MeshDistanceFudge": distance times this picks the model detail (sub_00261890); the game's 1.4, lower keeps
    // the detailed models further out
    static const float kLod[] = {1.4f, 1.0f, 0.7f, 0.4f};
    float lod = kLod[std::min<uint32_t>(s.lod, 3)];
    std::memcpy(kernel::HostPtr(0x38D078), &lod, 4);
}

// ---- developer tools: F5 free camera ----
// While on, the pad reaches the game empty (Start and Back kept, so the game can be paused and the camera still
// flies), and the input moves the camera instead: WASD / left stick, mouse / right stick, Space / right trigger up,
// Ctrl / left trigger down, Shift / left stick click faster, wheel changes the speed. devtools.cpp swaps the view.
struct Vec {
    float x, y, z;
    Vec operator+(Vec o) const { return {x + o.x, y + o.y, z + o.z}; }
    Vec operator*(float s) const { return {x * s, y * s, z * s}; }
};
float Dot(Vec a, Vec b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
Vec Cross(Vec a, Vec b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
Vec Norm(Vec a) {
    float l = std::sqrt(Dot(a, a));
    return l > 1e-6f ? a * (1 / l) : Vec{0, 0, 1};
}
// a rotated about unit axis k by angle t (Rodrigues)
Vec Rotate(Vec a, Vec k, float t) {
    float c = std::cos(t), s = std::sin(t);
    return a * c + Cross(k, a) * s + k * (Dot(k, a) * (1 - c));
}

struct FreeCam {
    std::mutex lock;       // the rest: the pad poll writes input, the view hook reads it
    bool started = false;  // pos/fwd taken from the game's camera
    Vec pos{}, fwd{}, up_world{};
    float right_sign = 1;  // right = right_sign * cross(up_world, fwd), matched to the game's camera at start
    Vec move{};            // x right, y up, z forward, -1..1
    float look_x = 0, look_y = 0;  // radians to turn
    float speed = 4;               // world units per second
    bool fast = false;
    clock::time_point last{};
    float game_view[16] = {};  // the game's own view matrix, last seen
} g_cam;

// a key's press, once per press
bool Pressed(int vk) {
    static bool down[256];
    bool now = InFront() && KeyDown(vk), was = down[vk & 0xFF];
    down[vk & 0xFF] = now;
    return now && !was;
}

void DevKeys() {
    Settings& s = Get();
    if (Pressed(VK_F12)) Screenshot();
    // F11: the runtime saves a debug capture of the next frame (every draw and target) when XBE_CAPTURE_DIR is set
    if (Pressed(VK_F11)) Note(diag::CaptureDir().empty() ? "Debug capture is off (XBE_CAPTURE_DIR)" : "Debug capture saved");
    if (Pressed(VK_F5)) {
        s.free_cam = !s.free_cam;
        LOGR("devtools: free camera %s", s.free_cam ? "on" : "off");
    }
    if (Pressed(VK_F6)) {
        s.hide_hud = !s.hide_hud;
        LOGR("devtools: HUD %s", s.hide_hud ? "hidden" : "shown");
    }
}

// the pad while the free camera flies: its input goes to the camera, Back ends it, the game gets only Start
void FreeCamPad(input::Pad& pad) {
    std::lock_guard l(g_cam.lock);
    auto stick = [](int16_t v) { return std::abs(v) < 6000 ? 0.0f : v / 32767.0f; };
    Vec m{stick(pad.lx), (pad.analog[7] - pad.analog[6]) / 255.0f, stick(pad.ly)};
    float lx = stick(pad.rx) * 2.5f, ly = stick(pad.ry) * 2.0f;  // radians per second at full stick
    const Settings& s = Get();
    bool keys = s.keyboard && InFront();
    if (keys) {
        m.x += float(KeyDown('D')) - float(KeyDown('A'));
        m.z += float(KeyDown('W')) - float(KeyDown('S'));
        m.y += float(KeyDown(VK_SPACE)) - float(KeyDown(VK_CONTROL));
        int dx = 0, dy = 0;
        if (MouseDelta(dx, dy)) {
            float k = 0.0006f * float(std::clamp(s.mouse_sens, 1u, 20u));
            g_cam.look_x += dx * k;
            g_cam.look_y -= dy * k;
        }
        if (int notches = g_wheel.exchange(0))
            g_cam.speed = std::clamp(g_cam.speed * std::pow(1.25f, float(notches)), 0.05f, 500.0f);
    }
    auto now = clock::now();
    float dt = g_cam.last == clock::time_point{} ? 0 : std::min(std::chrono::duration<float>(now - g_cam.last).count(), 0.1f);
    g_cam.last = now;
    g_cam.look_x += lx * dt;
    g_cam.look_y += ly * dt;
    g_cam.move = {std::clamp(m.x, -1.0f, 1.0f), std::clamp(m.y, -1.0f, 1.0f), std::clamp(m.z, -1.0f, 1.0f)};
    g_cam.fast = (keys && KeyDown(VK_SHIFT)) || (pad.buttons & (1u << 6));
    static bool back_was = true;  // Back held when the camera started does not end it
    bool back = pad.buttons & (1u << kBack);
    if (back && !back_was) {  // controller: Back ends the free camera
        Get().free_cam = false;
        LOGR("devtools: free camera off (Back)");
    }
    back_was = back;
    uint16_t keep = pad.buttons & (1u << kStart);
    bool connected = pad.connected;
    pad = {};
    pad.connected = connected;
    pad.buttons = keep;
}

// A menu opened while the camera flies: the paused game draws the Pesto-Pal with the view matrix it stored last
// (0x3964B0, the main pass's), which is the free camera's, so the game's own goes back there
void FreeCamMenu() {
    static bool was = false;
    bool menu = Get().free_cam && !InPlay();
    if (menu && !was) {
        std::lock_guard l(g_cam.lock);
        if (g_cam.started) std::memcpy(kernel::HostPtr(0x3964B0), g_cam.game_view, sizeof(g_cam.game_view));
    }
    was = menu;
}

}  // namespace

bool HideHud() { return (Get().hide_hud || Get().free_cam) && InPlay(); }

float GameSpeed() { return !InPlay() ? 1.0f : std::clamp(Get().game_speed, 10u, 300u) / 100.0f; }

bool FreeCamView(const float* game, float* view) {
    g_view_built = Now();
    std::lock_guard l(g_cam.lock);
    if (!Get().free_cam) {
        g_cam.started = false;  // the next start takes the game's camera again
        return false;
    }
    std::memcpy(g_cam.game_view, game, sizeof(g_cam.game_view));
    if (InMenu()) return false;  // menus (the Pesto-Pal) are drawn through this view too; the camera waits where it is
    // the game's view matrix is the inverse of the camera's: its 3x3 columns are the camera's right, up, forward
    Vec r{game[0], game[4], game[8]}, u{game[1], game[5], game[9]}, f{game[2], game[6], game[10]};
    if (!g_cam.started) {
        g_cam.started = true;
        g_cam.pos = (r * game[12] + u * game[13] + f * game[14]) * -1;
        g_cam.fwd = Norm(f);
        // world up: the axis the game camera's up leans on most
        float ax = std::abs(u.x), ay = std::abs(u.y), az = std::abs(u.z);
        g_cam.up_world = ax >= ay && ax >= az ? Vec{u.x > 0 ? 1.0f : -1.0f, 0, 0}
                         : ay >= az          ? Vec{0, u.y > 0 ? 1.0f : -1.0f, 0}
                                             : Vec{0, 0, u.z > 0 ? 1.0f : -1.0f};
        g_cam.right_sign = Dot(Cross(g_cam.up_world, g_cam.fwd), r) >= 0 ? 1.0f : -1.0f;
        g_cam.look_x = g_cam.look_y = 0;
        LOGR("devtools: free camera from pos %.2f %.2f %.2f fwd %.2f %.2f %.2f up %.2f %.2f %.2f, right sign %.0f",
             g_cam.pos.x, g_cam.pos.y, g_cam.pos.z, f.x, f.y, f.z, u.x, u.y, u.z, g_cam.right_sign);
    }
    static clock::time_point last = clock::now();
    auto now = clock::now();
    float dt = std::min(std::chrono::duration<float>(now - last).count(), 0.1f);
    last = now;
    const Vec up = g_cam.up_world;
    const float rs = g_cam.right_sign;
    // turn: yaw about world up, pitch about right, kept short of straight up or down
    g_cam.fwd = Norm(Rotate(g_cam.fwd, up, g_cam.look_x * rs));
    Vec right = Norm(Cross(up, g_cam.fwd)) * rs;
    Vec pitched = Norm(Rotate(g_cam.fwd, right, -g_cam.look_y * rs));
    if (std::abs(Dot(pitched, up)) < 0.985f) g_cam.fwd = pitched;
    g_cam.look_x = g_cam.look_y = 0;
    Vec cam_up = Norm(Cross(g_cam.fwd, right)) * rs;
    float step = g_cam.speed * (g_cam.fast ? 4.0f : 1.0f) * dt;
    g_cam.pos = g_cam.pos + (right * g_cam.move.x + up * g_cam.move.y + g_cam.fwd * g_cam.move.z) * step;
    // view = inverse of the camera matrix [right; up; forward; pos]
    const Vec& p = g_cam.pos;
    const Vec& fw = g_cam.fwd;
    float m[16] = {right.x, cam_up.x, fw.x, 0, right.y, cam_up.y, fw.y, 0,
                   right.z, cam_up.z, fw.z, 0, -Dot(p, right), -Dot(p, cam_up), -Dot(p, fw), 1};
    std::memcpy(view, m, sizeof(m));
    return true;
}

uint32_t MonitorCount() { return uint32_t(std::max<size_t>(Monitors().size(), 1)); }

void MoveToMonitor(uint32_t index) {
#ifndef _WIN32
    static uint32_t target;
    target = index;
    SDL_RunOnMainThread([](void*) {
        std::vector<SDL_DisplayID> mons = Monitors();
        if (target < mons.size()) {
            SDL_Rect r{};
            if (SDL_GetDisplayUsableBounds(mons[target], &r)) SDL_SetWindowPosition(Win(), r.x, r.y);
        }
        app::ApplyDisplay();
    }, nullptr, false);
    return;
#else
    std::vector<HMONITOR> mons = Monitors();
    if (index < mons.size()) {
        MONITORINFO mi{};
        mi.cbSize = sizeof(mi);
        GetMonitorInfoW(mons[index], &mi);
        SetWindowPos(Hwnd(), nullptr, mi.rcWork.left, mi.rcWork.top, 0, 0,
                     SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
    }
    app::ApplyDisplay();
#endif
}

void RequestDisplayApply() {
    g_display_due = Now() + std::chrono::duration_cast<clock::duration>(std::chrono::milliseconds(400)).count();
}

void Load(const void* table) {
    DefaultBinds();
    g_binds_loaded = true;
    const toml::table& t = *static_cast<const toml::table*>(table);
    // a Discord application id is a number; anything else would go into the IPC handshake as it is
    g_discord_id = t["discord_client_id"].value_or(std::string());
    if (g_discord_id.size() > 32 || !std::all_of(g_discord_id.begin(), g_discord_id.end(), [](char c) { return c >= '0' && c <= '9'; }))
        g_discord_id.clear();
    Get().volume = std::min(Get().volume, 100u);
    const toml::table* keys = t["keys"].as_table();
    if (!keys) return;
    for (int i = 0; i < kTargets; i++) {
        const toml::node* n = keys->get(kTargetNames[i]);
        if (!n) continue;
        g_binds[i].clear();
        auto add = [&](const toml::node& v) {
            if (auto s = v.value<std::string>())
                if (int vk = KeyOf(*s)) g_binds[i].push_back(vk);
        };
        if (const toml::array* a = n->as_array()) a->for_each([&](const toml::node& v) { add(v); });
        else add(*n);
    }
}

void Save(void* table) {
    toml::table keys;
    for (int i = 0; i < kTargets; i++) {
        toml::array a;
        for (int vk : g_binds[i])
            if (std::string n = NameOf(vk); !n.empty()) a.push_back(n);
        keys.insert(kTargetNames[i], std::move(a));
    }
    static_cast<toml::table*>(table)->insert("keys", std::move(keys));
    static_cast<toml::table*>(table)->insert("discord_client_id", g_discord_id);
}

void Window(void* hwnd) {
    if (!g_binds_loaded) DefaultBinds();
    {
        // the overlay leaves the cursor to us (WM_SETCURSOR reaches Message), so mouse look can hide it
        std::lock_guard lock(app::UiLock());
        ImGui::GetIO().ConfigFlags |= ImGuiConfigFlags_NoMouseCursorChange;
    }
    (void)hwnd;
    if (Get().monitor) MoveToMonitor(Get().monitor);
    audio::SetVolume(Get().volume / 100.0f);
    StartDiscord(g_discord_id.empty() ? kDiscordApp : g_discord_id);
    StartLocation();
}

#ifndef _WIN32
// Alt+Enter: windowed and back
void ToggleWindowed() {
    app::Settings& a = app::Get();
    if (a.display_mode == app::DisplayMode::Windowed) {
        a.display_mode = g_last_full;
    } else {
        g_last_full = a.display_mode;
        a.display_mode = app::DisplayMode::Windowed;
    }
    app::ApplyDisplay();
    app::Save();
}

bool Event(const void* sdl_event) {
    const SDL_Event& e = *static_cast<const SDL_Event*>(sdl_event);
    const Settings& s = Get();
    switch (e.type) {
        case SDL_EVENT_MOUSE_WHEEL:
            if (s.keyboard) g_wheel += int(e.wheel.integer_y);
            return false;
        case SDL_EVENT_MOUSE_MOTION: {
            if (!SDL_GetWindowRelativeMouseMode(Win())) return false;
            static float fx = 0, fy = 0;  // the fractions kept for the next motion
            fx += e.motion.xrel;
            fy += e.motion.yrel;
            int ix = int(fx), iy = int(fy);
            fx -= float(ix);
            fy -= float(iy);
            g_mouse_dx += ix;
            g_mouse_dy += iy;
            return false;
        }
        case SDL_EVENT_KEY_DOWN:
            if (e.key.scancode == SDL_SCANCODE_RETURN && (e.key.mod & SDL_KMOD_ALT) && !e.key.repeat) {
                ToggleWindowed();
                return true;
            }
            return false;
        case SDL_EVENT_WINDOW_FOCUS_GAINED:
            ApplyCursor();
            return false;
    }
    return false;
}
#else
bool Message(void* hwnd, uint32_t msg, uintptr_t wp, intptr_t lp, intptr_t* result) {
    const Settings& s = Get();
    switch (msg) {
        // the renderer fills the whole window every frame, so the window is never erased or painted with GDI;
        // under Wine on X11 that paint lands on top of the Vulkan output and the window stays black
        case WM_ERASEBKGND:
            *result = 1;
            return true;
        case WM_PAINT:
            ValidateRect(static_cast<HWND>(hwnd), nullptr);
            *result = 0;
            return true;
        case WM_MOUSEWHEEL:
            if (s.keyboard) g_wheel += GET_WHEEL_DELTA_WPARAM(wp) / WHEEL_DELTA;
            return false;
        case WM_SETCURSOR:
            if (LOWORD(lp) == HTCLIENT && s.keyboard && InFront() && g_in_menu) {
                SetCursor(LoadCursorW(nullptr, IDC_ARROW));
                *result = TRUE;
                return true;
            }
            if (LOWORD(lp) == HTCLIENT && s.keyboard && InFront() &&
                (s.mouse_look || app::Get().display_mode != app::DisplayMode::Windowed)) {
                SetCursor(nullptr);
                *result = TRUE;
                return true;
            }
            return false;
        case WM_ACTIVATE:
            if (LOWORD(wp) == WA_INACTIVE) ClipCursor(nullptr);
            return false;
        case WM_SYSKEYDOWN:
            // Alt+Enter: windowed and back
            if (wp == VK_RETURN && (lp & (1 << 29))) {
                app::Settings& a = app::Get();
                if (a.display_mode == app::DisplayMode::Windowed) {
                    a.display_mode = g_last_full;
                } else {
                    g_last_full = a.display_mode;
                    a.display_mode = app::DisplayMode::Windowed;
                }
                app::ApplyDisplay();
                app::Save();
                *result = 0;
                return true;
            }
            return false;
        case WM_SYSCHAR:
            if (wp == VK_RETURN) {  // no beep for Alt+Enter
                *result = 0;
                return true;
            }
            return false;
    }
    return false;
}
#endif

void Ui(double fps) {
    const char* note = g_note;
    if (int64_t at = g_note_at;
        note && Now() - at < std::chrono::duration_cast<clock::duration>(std::chrono::milliseconds(1500)).count()) {
        ImDrawList* d = ImGui::GetForegroundDrawList();
        ImVec2 size = ImGui::GetIO().DisplaySize;
        float w = ImGui::GetFont()->CalcTextSizeA(28.0f, FLT_MAX, 0, note).x;
        d->AddText(nullptr, 28.0f, ImVec2(size.x - w - 15, size.y - 41), IM_COL32(0, 0, 0, 200), note);
        d->AddText(nullptr, 28.0f, ImVec2(size.x - w - 16, size.y - 42), IM_COL32(255, 230, 80, 255), note);
    }
    if (!Get().show_fps) return;
    char text[32];
    std::snprintf(text, sizeof(text), "%.0f FPS", fps);
    ImDrawList* d = ImGui::GetForegroundDrawList();
    d->AddText(nullptr, 28.0f, ImVec2(13, 11), IM_COL32(0, 0, 0, 200), text);
    d->AddText(nullptr, 28.0f, ImVec2(12, 10), IM_COL32(255, 230, 80, 255), text);
}

void Pad(int port, input::Pad& pad) {
    const Settings& s = Get();
    if (s.deadzone) {
        float dz = std::min(s.deadzone, 90u) / 100.0f;
        Deadzone(pad.lx, pad.ly, dz);
        Deadzone(pad.rx, pad.ry, dz);
    }
    if (s.cam_speed != 100) {
        pad.rx = Clamp16(pad.rx * (s.cam_speed / 100.0f));
        pad.ry = Clamp16(pad.ry * (s.cam_speed / 100.0f));
    }
    if (port) return;
    DevPad(pad);
    DevKeys();
    if (s.free_cam && InPlay()) {  // in a menu the pad works the menu
        SetMenuCursor(false);        // the cursor hides as in play
        return FreeCamPad(pad);
    }
    if (!s.keyboard) return;
    pad.connected = true;  // keyboard and mouse are controller 1 even with no controller plugged in
    if (!InFront()) return;
    for (int i = 0; i < 8; i++)
        if (Held(Target(kUp + i))) pad.buttons |= uint16_t(1u << i);
    bool menu = InMenu();
    SetMenuCursor(menu);
    for (int i = 0; i < 8; i++)
        if (Held(Target(kA + i))) pad.analog[i] = 255;
    if (menu) {  // in menus the mouse buttons select and go back instead of the triggers
        if (Held(kLT) && std::find(g_binds[kLT].begin(), g_binds[kLT].end(), VK_RBUTTON) != g_binds[kLT].end()) {
            pad.analog[kLT - kA] = 0;
            pad.analog[kB - kA] = 255;
        }
        if (Held(kRT) && std::find(g_binds[kRT].begin(), g_binds[kRT].end(), VK_LBUTTON) != g_binds[kRT].end()) {
            pad.analog[kRT - kA] = 0;
            pad.analog[kA - kA] = 255;
        }
        // Q and E (B and X in play) switch the Pesto-Pal tabs as the triggers do, in the pause menu only (the main
        // menu keeps Q as back); Backspace and right click still go back. Only while they keep their default binding.
        const struct { int vk; Target from, to; } tabs[] = {{'Q', kB, kLT}, {'E', kX, kRT}};
        for (const auto& t : tabs) {
            const std::vector<int>& b = g_binds[t.from];
            if (!InLevel() || !KeyDown(t.vk) || std::find(b.begin(), b.end(), t.vk) == b.end()) continue;
            pad.analog[t.to - kA] = 255;
            if (std::none_of(b.begin(), b.end(), [&](int vk) { return vk != t.vk && KeyDown(vk); }))
                pad.analog[t.from - kA] = 0;
        }
    }
    auto axis = [](Target neg, Target pos) { return (Held(pos) ? 32767 : 0) - (Held(neg) ? 32767 : 0); };
    if (int x = axis(kMoveLeft, kMoveRight), y = axis(kMoveDown, kMoveUp); x || y) {
        float n = (x && y) ? 0.7071f : 1.0f;
        pad.lx = Clamp16(x * n);
        pad.ly = Clamp16(y * n);
    }
    if (int x = axis(kLookLeft, kLookRight), y = axis(kLookDown, kLookUp); x || y) {
        pad.rx = int16_t(x);
        pad.ry = int16_t(y);
    }
    // mouse: speed in counts per second to right stick, measured over at least 8 ms so polls within one frame agree
    static bool was_menu = true;
    if (s.mouse_look && !menu) {
        if (was_menu) {  // back in play: the cursor's walk in the menu is no camera movement
            int dx, dy;
            MouseDelta(dx, dy);
            MouseDelta(dx, dy);
        }
        static clock::time_point last = clock::now();
        static float sx = 0, sy = 0;
        static int ax = 0, ay = 0;  // movement since the last measurement
        int dx = 0, dy = 0;
        if (MouseDelta(dx, dy)) {
            ax += dx;
            ay += dy;
        }
        auto now = clock::now();
        float dt = std::chrono::duration<float>(now - last).count();
        if (dt >= 0.008f) {
            last = now;
            float full = 6000.0f / float(std::clamp(s.mouse_sens, 1u, 20u));  // pixels per second at full stick
            sx = std::clamp(ax / dt / full, -1.0f, 1.0f);
            sy = std::clamp(ay / dt / full, -1.0f, 1.0f);
            ax = ay = 0;
        }
        // the game's camera orbits: stick right swings it left of the player, so mouse right is stick left for the
        // view to follow the mouse. The stick's up/down zooms, so mouse up/down is left out and the wheel zooms.
        (void)sy;
        if (sx) pad.rx = Clamp16((s.mouse_invert_x ? sx : -sx) * 32767.0f);
    }
    was_menu = menu;
    // wheel: each notch holds the stick up (zoom in) or down for 80 ms; in menus the d-pad up or down
    {
        static clock::time_point until{};
        static int16_t dir = 0;
        auto now = clock::now();
        if (int notches = g_wheel.exchange(0)) {
            dir = int16_t((notches > 0) != s.wheel_invert ? 32767 : -32767);
            until = std::max(until, now) + std::chrono::milliseconds(80 * std::abs(notches));
        }
        if (now < until) {
            if (menu) pad.buttons |= uint16_t((dir > 0) != s.wheel_invert ? 1u << kUp : 1u << kDown);
            else pad.ry = dir;
        }
    }
}

void Rumble(int, uint16_t& left, uint16_t& right) {
    uint32_t r = std::min(Get().rumble, 100u);
    left = uint16_t(left * r / 100);
    right = uint16_t(right * r / 100);
}

void Frame() {
    const Settings& s = Get();
    bool front = InFront();
    audio::SetVolume(front || !s.bg_mute ? s.volume / 100.0f : 0.0f);
    // the game thread waits here while the window is behind others
    if (s.bg_pause && !front) {
        audio::SetVolume(0.0f);
#ifdef _WIN32
        ClipCursor(nullptr);
        // ends when the window closes too, or the game thread would hold the exit
        while (Get().bg_pause && !InFront() && IsWindow(Hwnd()) && IsWindowVisible(Hwnd())) Sleep(50);
#else
        while (Get().bg_pause && !InFront() && Win() && !(SDL_GetWindowFlags(Win()) & SDL_WINDOW_HIDDEN))
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
#endif
        audio::SetVolume(s.volume / 100.0f);
    }
#ifdef _WIN32
    // hold the cursor inside the window while the mouse moves the camera (relative mode holds it on Linux)
    static int frames = 0;
    if (s.keyboard && s.mouse_look && front && !g_in_menu && ++frames % 30 == 1) {
        RECT r;
        GetClientRect(Hwnd(), &r);
        MapWindowPoints(Hwnd(), nullptr, reinterpret_cast<POINT*>(&r), 2);
        ClipCursor(&r);
    }
#endif
    GameOptions();
    FreeCamMenu();
    LocationFrame();
    ScreensFrame();
    static bool level = false;
    if (InLevel() != level) LOGI("pc: %s", (level = InLevel()) ? "in a level" : "out of the level");
    if (int64_t due = g_display_due; due && Now() >= due) {
        g_display_due = 0;
        app::ApplyDisplay();
    }
}

// The data folder: on Linux (Wine, Proton, later the native build) $XDG_DATA_HOME/were-rabbit-recomp, else
// ~/.local/share/were-rabbit-recomp, so every runner and prefix shares one set of saves; on Windows
// Saved Games\Curse of the Were-Rabbit Recompiled. It holds hdd\ (the console's hard disk: saves, caches) and backups\.
// The first start copies an hdd folder beside the exe there; every start copies the saves (E:) to
// backups\<time>, keeping the last 10.
std::filesystem::path DataDir() {
    namespace fs = std::filesystem;
    // the launcher runs each profile with --data-dir <profile folder> (hdd\ and backups\ inside)
    if (fs::path d = app::ArgPath("--data-dir"); !d.empty()) return d;
#ifndef _WIN32
    if (const char* x = std::getenv("XDG_DATA_HOME"); x && *x) return fs::path(x) / "were-rabbit-recomp";
    if (const char* h = std::getenv("HOME"); h && *h) return fs::path(h) / ".local" / "share" / "were-rabbit-recomp";
    return fs::path();
#else
    using DosName = WCHAR* (*)(const char*);
    auto dos = reinterpret_cast<DosName>(GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "wine_get_dos_file_name"));
    if (dos) {
        // Wine passes XDG_DATA_HOME when set, but not HOME; WINEHOMEDIR is the home folder as \??\Z:\home\<user>
        if (const char* x = std::getenv("XDG_DATA_HOME"); x && *x)
            if (WCHAR* w = dos((std::string(x) + "/were-rabbit-recomp").c_str())) {
                fs::path p = w;
                HeapFree(GetProcessHeap(), 0, w);
                return p;
            }
        wchar_t home[MAX_PATH];
        if (DWORD n = GetEnvironmentVariableW(L"WINEHOMEDIR", home, MAX_PATH); n && n < MAX_PATH) {
            std::wstring h = home;
            if (h.rfind(L"\\??\\", 0) == 0) h = h.substr(4);
            return fs::path(h) / L".local" / L"share" / L"were-rabbit-recomp";
        }
    }
    fs::path base;
    PWSTR p = nullptr;
    if (SUCCEEDED(SHGetKnownFolderPath(FOLDERID_SavedGames, KF_FLAG_CREATE, nullptr, &p))) base = p;
    CoTaskMemFree(p);
    return base.empty() ? fs::path() : base / L"Curse of the Were-Rabbit Recompiled";
#endif
}

bool HasSave() {
    namespace fs = std::filesystem;
    fs::path base = DataDir();
    fs::path dir = (base.empty() ? app::ExeDir() / "hdd" : base / "hdd") / "E" / "UDATA" / "4b4e0034";
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(dir, ec))
        if (e.is_directory(ec) && fs::exists(e.path() / "GAME.SAV", ec)) return true;
    return false;
}

void ResumeKeys() {
    auto now = clock::now();
    g_resume_at[0] = now + std::chrono::milliseconds(1500);  // the Saved Games screen opens, on game 1
    g_resume_at[1] = now + std::chrono::milliseconds(3000);  // its menu opens on Load
    g_resume_n = 2;
    gpu::g_hide = true;
}

std::filesystem::path Hdd() {
    namespace fs = std::filesystem;
    fs::path base = DataDir();
    if (base.empty()) return app::ExeDir() / "hdd";
    fs::path hdd = base / "hdd", old = app::ExeDir() / "hdd";
    std::error_code ec;
    // error codes throughout: a folder that can't be read (permissions, a drive gone) must not end the game here
    if (app::ArgPath("--data-dir").empty() && !fs::exists(hdd, ec) && fs::exists(old / "E", ec)) {
        fs::create_directories(hdd, ec);
        fs::copy(old, hdd, fs::copy_options::recursive, ec);
        LOGR("saves: copied %s to %s%s", old.string().c_str(), hdd.string().c_str(), ec ? " (failed)" : "");
    }
    fs::create_directories(hdd, ec);
    if (fs::exists(hdd / "E" / "UDATA", ec) && !fs::is_empty(hdd / "E" / "UDATA", ec)) {
#ifdef _WIN32
        SYSTEMTIME t;
        GetLocalTime(&t);
        wchar_t name[32];
        swprintf(name, 32, L"%04u-%02u-%02u_%02u-%02u-%02u", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
#else
        std::time_t now = std::time(nullptr);
        std::tm tm{};
        localtime_r(&now, &tm);
        char name[32];
        std::strftime(name, sizeof(name), "%Y-%m-%d_%H-%M-%S", &tm);
#endif
        fs::path dir = base / "backups" / name;
        fs::create_directories(dir, ec);
        fs::copy(hdd / "E", dir / "E", fs::copy_options::recursive, ec);
        std::vector<fs::path> all;
        for (const auto& e : fs::directory_iterator(base / "backups", ec))
            if (e.is_directory(ec)) all.push_back(e.path());
        std::sort(all.begin(), all.end());
        for (size_t i = 0; i + 10 < all.size(); i++) fs::remove_all(all[i], ec);
    }
    LOGR("saves: %s", hdd.string().c_str());
    return hdd;
}

}  // namespace pc
