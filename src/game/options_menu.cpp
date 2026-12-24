// A "Graphics" section (internally "Recomp") in the pause menu's Options screen, after Audio, Controls and Game, with the PC settings as
// rows built from the game's own slider and toggle classes, bound to app::Settings.
//
// Game side (default.xbe, found in the disassembly):
// - Options screen (vtable 0x350E50, 0x130 bytes, built by sub_00172C20): section index at +0x114 (0..2), the
//   section label widgets at +0x118/+0x11C/+0x120 (made in a loop from the names at 0x393B64), the open section's
//   tab at +0x110. sub_00174E10 / sub_00174E70 step the section back / forward (wrapping at 3), focus its label and
//   tail-jump to sub_00174D00, which builds the tab for the index (0 Audio sub_00173D30, 1 Controls, 2 Game).
//   sub_00172F80 opens the screen at section 0.
// - Audio tab: sub_00173D30 (thiscall, 1 stack arg). Items live in a vector at tab+4: {data, size, capacity, grow};
//   sub_000E6020 (thiscall on the vector, new capacity) grows it; items free with their virtual slot 0 (1 = delete).
// - sub_001724D0: slider constructor, item of 0x20 bytes (thiscall: label, float* value, min, max, byte 0).
//   Left/right steps 5% of |max - min|; its draw (sub_00172620, virtual, ret 8) prints the label plus " : %1.2f"
//   from the format at 0x350E0C.
// - sub_00172210: toggle constructor, item of 0x14 bytes (thiscall: label, bool* value); draws "label: On/Off".
//   Its draw is sub_001722A0 (virtual, ret 8).
// - Labels are refcounted strings {refs, length, capacity, char* text}, 0x10 bytes, made by sub_0020E7C0
//   (thiscall: const char*). Item constructors take over the caller's reference. Item+4 is the label, item+0xC the
//   value pointer.
// - sub_0020DF80: operator new (cdecl, size).
//
// The fourth section: a [[hook]] at the end of the label loop adds a "Recomp" label widget like the others. The
// screen has no fourth slot (+0x124 is in use), so the Recomp section runs as index 2 with the Game label's slot
// swapped for ours; while it is open the Audio tab is built and its rows replaced with ours.
//
// A choice (display mode, resolution...) is a slider over 0..n-1. Each step moves the value off its index; the draw
// hook moves the index one choice that way, snaps the value back, applies the setting and rewrites the label.
#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <SDL3/SDL.h>
#endif

#include <algorithm>
#include <cmath>
#include <cstring>
#include <string>
#include <unordered_map>
#include <vector>

#include "app/app.h"
#include "audio/audio.h"
#include "core/log.h"
#include "gpu/texturedumper.h"
#include "kernel/memory.h"
#include "xdk/hle.h"

#include "../common/pc.h"

X86_EXTERN_FUNC(__imp__sub_00173D30);
X86_EXTERN_FUNC(__imp__sub_00172620);
X86_EXTERN_FUNC(__imp__sub_001722A0);
X86_EXTERN_FUNC(__imp__sub_00174E10);
X86_EXTERN_FUNC(__imp__sub_00174E70);
X86_EXTERN_FUNC(__imp__sub_00174D00);
X86_EXTERN_FUNC(__imp__sub_00172F80);
X86_EXTERN_FUNC(__imp__sub_001734F0);
X86_EXTERN_FUNC(__imp__sub_00174320);
X86_EXTERN_FUNC(__imp__sub_00174960);
X86_EXTERN_FUNC(__imp__sub_00110950);
X86_EXTERN_FUNC(__imp__sub_00027C10);
X86_EXTERN_FUNC(__imp__sub_00155870);
X86_EXTERN_FUNC(__imp__sub_001B9CB0);

namespace {

constexpr uint32_t kNew = 0x20DF80, kString = 0x20E7C0, kSlider = 0x1724D0, kToggle = 0x172210, kGrow = 0xE6020;
constexpr uint32_t kFree = 0x20DFC0;           // operator delete (cdecl)
constexpr uint32_t kLabelWidget = 0x153CE0;   // section label widget constructor, 0x110 bytes
constexpr uint32_t kSliderFormat = 0x350E0C;  // " : %1.2f"
constexpr uint32_t kLabelRoom = 31;           // label text capacity, set by the blank text the label starts from
constexpr uint32_t kSection = 0x114, kSlots = 0x118, kGameSlot = 0x120;

enum Tab { kAudioTab, kControlsTab, kGameTab, kGraphicsTab, kCheatsTab };

struct Choice {
    Tab tab;
    const char* name;
    std::vector<std::string> labels;
    uint32_t index = 0;
    void (*load)(Choice&);   // labels and index from the settings
    void (*apply)(Choice&);  // index to the settings
};

std::vector<std::pair<uint32_t, uint32_t>> g_modes;  // resolutions, index 0 the desktop (0x0)

void LoadDisplay(Choice& c) {
    c.labels = {"Fullscreen", "Borderless", "Windowed"};
    c.index = uint32_t(app::Get().display_mode);
}
void ApplyDisplay(Choice& c) {
    app::Get().display_mode = app::DisplayMode(c.index);
    pc::RequestDisplayApply();
}

void LoadResolution(Choice& c) {
    g_modes = {{0, 0}};
#ifdef _WIN32
    HMONITOR mon = MonitorFromWindow(static_cast<HWND>(app::Window()), MONITOR_DEFAULTTOPRIMARY);
    MONITORINFOEXW mi{};
    mi.cbSize = sizeof(mi);
    GetMonitorInfoW(mon, &mi);
    DEVMODEW dm{};
    dm.dmSize = sizeof(dm);
    for (DWORD i = 0; EnumDisplaySettingsW(mi.szDevice, i, &dm); i++) {
        if (dm.dmPelsWidth < 640 || dm.dmPelsHeight < 480) continue;
        std::pair<uint32_t, uint32_t> m{dm.dmPelsWidth, dm.dmPelsHeight};
        if (std::find(g_modes.begin(), g_modes.end(), m) == g_modes.end()) g_modes.push_back(m);
    }
#else
    // display modes belong to the main thread (they change there when a monitor comes or goes)
    SDL_RunOnMainThread(
        [](void*) {
            int count = 0;
            SDL_DisplayID d = SDL_GetDisplayForWindow(static_cast<SDL_Window*>(app::Window()));
            if (SDL_DisplayMode** modes = SDL_GetFullscreenDisplayModes(d ? d : SDL_GetPrimaryDisplay(), &count)) {
                for (int i = 0; i < count; i++) {
                    std::pair<uint32_t, uint32_t> m{uint32_t(std::lround(modes[i]->w * modes[i]->pixel_density)),
                                                    uint32_t(std::lround(modes[i]->h * modes[i]->pixel_density))};
                    if (m.first < 640 || m.second < 480) continue;
                    if (std::find(g_modes.begin(), g_modes.end(), m) == g_modes.end()) g_modes.push_back(m);
                }
                SDL_free(modes);
            }
        },
        nullptr, true);
#endif
    std::sort(g_modes.begin() + 1, g_modes.end());
    const app::Settings& s = app::Get();
    std::pair<uint32_t, uint32_t> now{s.width, s.height};
    if (std::find(g_modes.begin(), g_modes.end(), now) == g_modes.end()) g_modes.push_back(now);  // custom size kept
    c.labels.clear();
    for (auto [w, h] : g_modes) c.labels.push_back(w ? std::to_string(w) + "x" + std::to_string(h) : "Desktop");
    c.index = uint32_t(std::find(g_modes.begin(), g_modes.end(), now) - g_modes.begin());
}
void ApplyResolution(Choice& c) {
    app::Get().width = g_modes[c.index].first;
    app::Get().height = g_modes[c.index].second;
    pc::RequestDisplayApply();
}

using Values = std::vector<std::pair<uint32_t, const char*>>;

// a uint32 setting picked from fixed values
template <uint32_t app::Settings::*field>
void LoadValues(Choice& c, const Values& values) {
    uint32_t now = app::Get().*field;
    c.labels.clear();
    c.index = 0;
    for (size_t i = 0; i < values.size(); i++) {
        c.labels.push_back(values[i].second);
        if (values[i].first == now) c.index = uint32_t(i);
    }
}
template <uint32_t pc::Settings::*field>
void LoadPc(Choice& c, const Values& values) {
    uint32_t now = pc::Get().*field;
    c.labels.clear();
    c.index = 0;
    for (size_t i = 0; i < values.size(); i++) {
        c.labels.push_back(values[i].second);
        if (values[i].first == now) c.index = uint32_t(i);
    }
}

const Values kScales = {{50, "50%"}, {75, "75%"}, {100, "100%"}, {125, "125%"}, {150, "150%"}, {200, "200%"}};
const Values kFps = {{30, "30"}, {60, "60"}, {app::kFpsCapRefresh, "Refresh"}, {0, "Unlimited"}};
const Values kAniso = {{0, "Game"}, {2, "2x"}, {4, "4x"}, {8, "8x"}, {16, "16x"}};
const Values kAudio = {{audio::kOutputAuto, "Auto"}, {audio::kOutputStereo, "Stereo"},
                       {audio::kOutputSurround, "Surround"}, {audio::kOutputMono, "Mono"}};
const Values kVolume = {{0, "0%"},  {10, "10%"}, {20, "20%"}, {30, "30%"}, {40, "40%"}, {50, "50%"},
                        {60, "60%"}, {70, "70%"}, {80, "80%"}, {90, "90%"}, {100, "100%"}};
const Values kMouse = {{1, "1"},   {2, "2"},   {3, "3"},   {4, "4"},   {5, "5"},   {6, "6"},   {7, "7"},
                       {8, "8"},   {9, "9"},   {10, "10"}, {12, "12"}, {14, "14"}, {17, "17"}, {20, "20"}};
const Values kCamSpeed = {{50, "50%"}, {75, "75%"}, {100, "100%"}, {125, "125%"}, {150, "150%"}, {200, "200%"}};
const Values kDeadzone = {{0, "Game"}, {5, "5%"}, {10, "10%"}, {15, "15%"}, {20, "20%"}, {25, "25%"}, {30, "30%"}};
const Values kBright = {{70, "70%"}, {80, "80%"}, {90, "90%"}, {100, "100%"}, {110, "110%"}, {120, "120%"},
                        {135, "135%"}, {150, "150%"}};
const Values kSharpen = {{0, "Off"}, {20, "20%"}, {40, "40%"}, {60, "60%"}, {80, "80%"}, {100, "100%"}};
const Values kFov = {{90, "90%"}, {100, "Game"}, {110, "110%"}, {120, "120%"}, {130, "130%"}, {140, "140%"}};
const Values kLod = {{0, "Game"}, {1, "High"}, {2, "Higher"}, {3, "Max"}};
const Values kRumble = {{0, "Off"}, {25, "25%"}, {50, "50%"}, {75, "75%"}, {100, "100%"}};
// no freeze: the screen fade after a menu closes runs on the same step and would never end
const Values kSpeed = {{10, "10%"}, {25, "25%"}, {50, "50%"}, {75, "75%"},
                       {100, "100%"}, {150, "150%"}, {200, "200%"}, {300, "300%"}};

#define PC_CHOICE(tab, name, field, values)                                    \
    {tab, name, {}, 0, [](Choice& c) { LoadPc<&pc::Settings::field>(c, values); }, \
     [](Choice& c) { pc::Get().field = values[c.index].first; }}

// short names: the panel is about 16 characters wide and wraps longer labels. Each tab's choices come before its
// toggles, in this order.
Choice g_choices[] = {
    {kGraphicsTab, "Mode", {}, 0, LoadDisplay, ApplyDisplay},
    {kGraphicsTab, "Res", {}, 0, LoadResolution, ApplyResolution},
    {kGraphicsTab, "Screen", {}, 0,
     [](Choice& c) {
         c.labels.clear();
         for (uint32_t i = 1; i <= pc::MonitorCount(); i++) c.labels.push_back(std::to_string(i));
         c.index = std::min<uint32_t>(pc::Get().monitor, uint32_t(c.labels.size() - 1));
     },
     [](Choice& c) {
         pc::Get().monitor = c.index;
         pc::MoveToMonitor(c.index);
     }},
    {kGraphicsTab, "Scale", {}, 0, [](Choice& c) { LoadValues<&app::Settings::render_percent>(c, kScales); },
     [](Choice& c) { app::Get().render_percent = kScales[c.index].first; }},
    {kGraphicsTab, "FPS", {}, 0, [](Choice& c) { LoadValues<&app::Settings::fps_cap>(c, kFps); },
     [](Choice& c) { app::Get().fps_cap = kFps[c.index].first; }},
    {kGraphicsTab, "Filter", {}, 0, [](Choice& c) { LoadValues<&app::Settings::aniso>(c, kAniso); },
     [](Choice& c) { app::Get().aniso = kAniso[c.index].first; }},
    {kGraphicsTab, "API", {}, 0,
     [](Choice& c) {
         c.labels = {"D3D11", "D3D12", "Vulkan"};
         c.index = uint32_t(app::Get().renderer);
     },
     [](Choice& c) { app::Get().renderer = app::Renderer(c.index); }},
    {kGraphicsTab, "Bright", {}, 0, [](Choice& c) { LoadValues<&app::Settings::brightness>(c, kBright); },
     [](Choice& c) { app::Get().brightness = kBright[c.index].first; }},
    {kGraphicsTab, "Sharpen", {}, 0, [](Choice& c) { LoadValues<&app::Settings::sharpen>(c, kSharpen); },
     [](Choice& c) { app::Get().sharpen = kSharpen[c.index].first; }},
    PC_CHOICE(kGraphicsTab, "FOV", fov, kFov),
    PC_CHOICE(kGraphicsTab, "Detail", lod, kLod),
    // Off, or a folder of textures\packs\ (listed again each time the tab opens, so a pack copied in shows up)
    {kGraphicsTab, "Textures", {}, 0,
     [](Choice& c) {
         c.labels = {"Off"};
         for (const std::string& p : gpu::texturedumper::Packs()) c.labels.push_back(p);
         const app::Settings& s = app::Get();
         auto it = std::find(c.labels.begin() + 1, c.labels.end(), s.texture_pack);
         c.index = s.custom_textures && it != c.labels.end() ? uint32_t(it - c.labels.begin()) : 0;
     },
     [](Choice& c) {
         app::Get().custom_textures = c.index != 0;
         if (c.index) gpu::texturedumper::SetPack(c.labels[c.index]);
     }},
    {kAudioTab, "Output", {}, 0, [](Choice& c) { LoadValues<&app::Settings::audio_output>(c, kAudio); },
     [](Choice& c) {
         app::Get().audio_output = kAudio[c.index].first;
         audio::SetOutputMode(app::Get().audio_output);
     }},
    PC_CHOICE(kAudioTab, "Volume", volume, kVolume),
    PC_CHOICE(kControlsTab, "Mouse Sens", mouse_sens, kMouse),
    PC_CHOICE(kControlsTab, "Cam Speed", cam_speed, kCamSpeed),
    PC_CHOICE(kControlsTab, "Deadzone", deadzone, kDeadzone),
    PC_CHOICE(kControlsTab, "Rumble", rumble, kRumble),
    PC_CHOICE(kCheatsTab, "Speed", game_speed, kSpeed),
};
constexpr uint32_t kChoices = uint32_t(std::size(g_choices));

struct Toggle {
    Tab tab;
    const char* name;
    bool* (*target)();
};
Toggle g_toggles[] = {
    {kGraphicsTab, "VSync", [] { return &app::Get().vsync; }},
    {kGraphicsTab, "FXAA", [] { return &app::Get().fxaa; }},
    {kGraphicsTab, "Ultrawide", [] { return &app::Get().ultrawide; }},
    {kGraphicsTab, "DOF", [] { return &pc::Get().dof; }},
    {kGraphicsTab, "Glow", [] { return &pc::Get().glow; }},
    {kGraphicsTab, "Heat Haze", [] { return &pc::Get().heat_haze; }},
    {kGraphicsTab, "Particles", [] { return &pc::Get().particles; }},
    {kGraphicsTab, "Shadows", [] { return &pc::Get().shadows; }},
    {kGraphicsTab, "Show FPS", [] { return &pc::Get().show_fps; }},
    {kGraphicsTab, "BG Pause", [] { return &pc::Get().bg_pause; }},
    {kAudioTab, "BG Mute", [] { return &pc::Get().bg_mute; }},
    {kControlsTab, "Keyboard", [] { return &pc::Get().keyboard; }},
    {kControlsTab, "Mouse Look", [] { return &pc::Get().mouse_look; }},
    {kControlsTab, "Mouse Inv X", [] { return &pc::Get().mouse_invert_x; }},
    {kControlsTab, "Wheel Inv", [] { return &pc::Get().wheel_invert; }},
    {kGameTab, "Skip Intro", [] { return &pc::Get().skip_intro; }},
    {kGameTab, "Discord", [] { return &pc::Get().discord; }},
    {kGameTab, "Hints", [] { return &pc::Get().hints; }},
    {kGameTab, "Hide HUD (F6)", [] { return &pc::Get().hide_hud; }},
    {kCheatsTab, "Free Cam (F5/Back)", [] { return &pc::Get().free_cam; }},
};
constexpr uint32_t kToggles = uint32_t(std::size(g_toggles));
constexpr uint32_t kVisibleRows = 6;  // rows the panel holds; longer lists scroll (sub_001734F0 hook)

// guest block: a float per choice, a bool per toggle, the blank text labels start from, the section names
uint32_t g_block = 0;
constexpr uint32_t kToggleOffset = 0x80, kBlankOffset = 0xC0, kNameOffset = 0xE0, kCheatsNameOffset = 0xF0,
                   kBlockSize = 0x100;
static_assert(kChoices * 4 <= kToggleOffset && kToggleOffset + kToggles < kBlankOffset);  // + a zero byte

// Our sections after Game: 1 Graphics (internally "Recomp"), 2 Cheats. Their label widgets, the screen they belong
// to and the Game label they stand in for in the third slot.
constexpr int kExtras = 3;
uint32_t g_screen = 0, g_game = 0, g_extra[kExtras] = {};
const Tab kExtraTab[kExtras] = {kGameTab, kGraphicsTab, kCheatsTab};
int g_building = 0;  // the Audio tab being built is this extra section's tab (0 none)

uint32_t ThisCall(X86Context& ctx, uint32_t fn, uint32_t self, std::initializer_list<uint32_t> args) {
    uint32_t ecx = ctx.ecx;
    ctx.ecx = self;
    uint32_t r = kernel::CallGuest(ctx, fn, args);
    ctx.ecx = ecx;
    return r;
}

uint32_t Bits(float f) {
    uint32_t u;
    std::memcpy(&u, &f, 4);
    return u;
}
void SetFloat(uint32_t va, float f) { kernel::W32(va, Bits(f)); }

bool EnsureBlock(X86Context& ctx) {
    if (g_block) return true;
    // kept for the whole run, so not from the game's heap: the game reuses its front-end memory for the level, and
    // the sliders and toggles then wrote over level data (stretched awnings, eye lines, broken shadows)
    g_block = mem::AllocSystem(kBlockSize);
    if (!g_block) return false;
    std::memset(kernel::HostPtr(g_block), 0, kBlockSize);
    std::memset(kernel::HostPtr(g_block + kBlankOffset), ' ', kLabelRoom);
    std::memcpy(kernel::HostPtr(g_block + kNameOffset), "GRAPHICS", 9);
    std::memcpy(kernel::HostPtr(g_block + kCheatsNameOffset), "CHEATS", 7);
    return true;
}

void SetLabel(uint32_t item, const std::string& text) {
    uint32_t label = kernel::R32(item + 4);
    if (!label) return;
    uint32_t len = std::min<uint32_t>(uint32_t(text.size()), kLabelRoom);
    char* p = static_cast<char*>(kernel::HostPtr(kernel::R32(label + 0xC)));
    std::memcpy(p, text.data(), len);
    p[len] = 0;
    kernel::W32(label + 4, len);
}

uint32_t NewString(X86Context& ctx, uint32_t text) {
    uint32_t s = kernel::CallGuest(ctx, kNew, {0x10});
    return s ? ThisCall(ctx, kString, s, {text}) : 0;
}

// a new item at the vector's end, as the tab's own constructor adds them
void Append(X86Context& ctx, uint32_t vec, uint32_t item) {
    uint32_t size = kernel::R32(vec + 4), want = size + 1;
    if (want > kernel::R32(vec + 8)) {
        uint32_t grow = kernel::R32(vec + 0xC);
        ThisCall(ctx, kGrow, vec, {(grow ? grow : want) + want});
    }
    kernel::W32(vec + 4, want);
    kernel::W32(kernel::R32(vec) + 4 * size, item);
}

// the choice an item's value points at, -1 for the game's own items
int ChoiceOf(uint32_t item) {
    if (!g_block) return -1;
    uint32_t v = kernel::R32(item + 0xC);
    if (v < g_block || v >= g_block + 4 * kChoices || (v - g_block) % 4) return -1;
    return int((v - g_block) / 4);
}

// choice i as a slider row at the vector's end
void AddChoice(X86Context& ctx, uint32_t vec, uint32_t i) {
    Choice& c = g_choices[i];
    c.load(c);
    if (c.labels.size() < 2) return;
    SetFloat(g_block + 4 * i, float(c.index));
    uint32_t item = kernel::CallGuest(ctx, kNew, {0x20});
    uint32_t label = NewString(ctx, g_block + kBlankOffset);
    if (!item || !label) return;
    ThisCall(ctx, kSlider, item, {label, g_block + 4 * i, 0, Bits(float(c.labels.size() - 1)), 0});
    SetLabel(item, std::string(c.name) + ": " + c.labels[c.index]);
    Append(ctx, vec, item);
}

// toggle i as a row at the vector's end
void AddToggle(X86Context& ctx, uint32_t vec, uint32_t i) {
    uint32_t va = g_block + kToggleOffset + i;
    *static_cast<uint8_t*>(kernel::HostPtr(va)) = *g_toggles[i].target();
    uint32_t item = kernel::CallGuest(ctx, kNew, {0x14});
    uint32_t label = NewString(ctx, g_block + kBlankOffset);
    if (!item || !label) return;
    ThisCall(ctx, kToggle, item, {label, va});
    SetLabel(item, g_toggles[i].name);
    Append(ctx, vec, item);
}

void AddTabRows(X86Context& ctx, uint32_t vec, Tab tab) {
    for (uint32_t i = 0; i < kChoices; i++)
        if (g_choices[i].tab == tab) AddChoice(ctx, vec, i);
    for (uint32_t i = 0; i < kToggles; i++)
        if (g_toggles[i].tab == tab) AddToggle(ctx, vec, i);
}

// a game tab: our rows for it, before its last row when that is a button (Reset to Default)
void AddGameTabRows(X86Context& ctx, uint32_t tab, Tab which) {
    constexpr uint32_t kButtonVtable = 0x350E18;
    uint32_t vec = tab + 4, before = kernel::R32(vec + 4);
    uint32_t last = before ? kernel::R32(kernel::R32(vec) + 4 * (before - 1)) : 0;
    AddTabRows(ctx, vec, which);
    uint32_t after = kernel::R32(vec + 4), data = kernel::R32(vec);
    if (last && kernel::R32(last) == kButtonVtable && after > before) {
        for (uint32_t i = before - 1; i + 1 < after; i++) kernel::W32(data + 4 * i, kernel::R32(data + 4 * (i + 1)));
        kernel::W32(data + 4 * (after - 1), last);
    }
}

// the Audio tab's rows replaced with ours
void FillExtraTab(X86Context& ctx, uint32_t tab, Tab which) {
    uint32_t vec = tab + 4, data = kernel::R32(vec), size = kernel::R32(vec + 4);
    for (uint32_t i = 0; i < size; i++) {
        uint32_t item = kernel::R32(data + 4 * i);
        if (item) ThisCall(ctx, kernel::R32(kernel::R32(item)), item, {1});
    }
    kernel::W32(vec + 4, 0);
    AddTabRows(ctx, vec, which);
}

bool HasExtras(uint32_t screen) { return screen == g_screen && g_extra[1] && g_extra[2]; }
// the extra section the third slot shows, 0 when it shows Game
int Extra(uint32_t screen) {
    if (!HasExtras(screen)) return 0;
    uint32_t slot = kernel::R32(screen + kGameSlot);
    for (int k = 1; k < kExtras; k++)
        if (slot == g_extra[k]) return k;
    return 0;
}
void ShowExtra(uint32_t screen, int k) {
    if (HasExtras(screen)) kernel::W32(screen + kGameSlot, k ? g_extra[k] : g_game);
}

}  // namespace

// [[hook]] at 0x00172EA5 in sub_00172C20, after the section label loop: edi the screen, [ebp+8] the list widget the
// labels go into, [ebp-0x1C] the font. Our labels (Graphics, Cheats), made as the loop makes them.
void AddRecompSection(X86Context& ctx, uint8_t*) {
    uint32_t screen = ctx.edi, list = kernel::R32(ctx.ebp + 8), font = kernel::R32(ctx.ebp - 0x1C);
    g_screen = screen;
    g_extra[1] = g_extra[2] = 0;
    g_game = kernel::R32(screen + kGameSlot);
    if (!list || !EnsureBlock(ctx)) return;
    const uint32_t names[kExtras] = {0, kNameOffset, kCheatsNameOffset};
    for (int k = 1; k < kExtras; k++) {
        uint32_t widget = kernel::CallGuest(ctx, kNew, {0x110});
        uint32_t name = NewString(ctx, g_block + names[k]);
        if (!widget || !name) return;
        float x = GF(screen + 0xD0) * GF(0x338424);
        ThisCall(ctx, kLabelWidget, widget,
                 {name, Bits(x), 0x3D75C28F, 0x20000, 0x3D6147AE, font, 0x3ECCCCCD, 1});
        ThisCall(ctx, kernel::R32(kernel::R32(list) + 0xBC), list, {widget});
        g_extra[k] = widget;
    }
    LOGI("options: Graphics and Cheats section labels %08X %08X on screen %08X", g_extra[1], g_extra[2], screen);
}

// opening the screen starts at Audio: the Game label back in its slot
X86_FUNC(sub_00172F80) {
    ShowExtra(ctx.ecx, 0);
    __imp__sub_00172F80(ctx, base);
}

// Sections run Audio, Controls, Game, Graphics, Cheats: the game's own index stays 0..2 and the third slot shows
// Game, Graphics or Cheats. Back: Audio wraps to Cheats, Cheats goes to Graphics, Graphics to Game.
X86_FUNC(sub_00174E10) {
    uint32_t screen = ctx.ecx;
    if (HasExtras(screen)) {
        int k = Extra(screen);
        if (k) {
            ShowExtra(screen, k - 1);
            kernel::W32(screen + kSection, 0);  // the step wraps it to 2, which now shows the one before
        } else if (kernel::R32(screen + kSection) == 0) {
            ShowExtra(screen, kExtras - 1);  // wraps to 2, which now shows Cheats
        }
    }
    __imp__sub_00174E10(ctx, base);
}

// forward: Game goes to Graphics, Graphics to Cheats, Cheats wraps to Audio
X86_FUNC(sub_00174E70) {
    uint32_t screen = ctx.ecx;
    if (HasExtras(screen)) {
        int k = Extra(screen);
        if (k == kExtras - 1) {
            ShowExtra(screen, 0);  // 2 steps on and wraps to 0
        } else if (kernel::R32(screen + kSection) == 2) {
            ShowExtra(screen, k + 1);
            kernel::W32(screen + kSection, 1);  // steps to 2, which now shows the next one
        }
    }
    __imp__sub_00174E70(ctx, base);
}

// the tab for the open section: on ours, an Audio tab that FillExtraTab empties and fills
X86_FUNC(sub_00174D00) {
    uint32_t screen = ctx.ecx;
    int k = Extra(screen);
    if (!k) return __imp__sub_00174D00(ctx, base);
    kernel::W32(screen + kSection, 0);
    g_building = k;
    __imp__sub_00174D00(ctx, base);
    g_building = 0;
    kernel::W32(screen + kSection, 2);
}

X86_FUNC(sub_00173D30) {
    uint32_t tab = ctx.ecx;
    __imp__sub_00173D30(ctx, base);
    if (!EnsureBlock(ctx)) return;
    uint32_t eax = ctx.eax;
    if (g_building) FillExtraTab(ctx, tab, kExtraTab[g_building]);
    else AddGameTabRows(ctx, tab, kAudioTab);
    ctx.eax = eax;
}

// Controls tab constructor (thiscall, 1 stack arg): our control rows after the game's
X86_FUNC(sub_00174320) {
    uint32_t tab = ctx.ecx;
    __imp__sub_00174320(ctx, base);
    if (!EnsureBlock(ctx)) return;
    uint32_t eax = ctx.eax;
    AddGameTabRows(ctx, tab, kControlsTab);
    ctx.eax = eax;
}

// tab draw (thiscall, the panel rect): rows go down the panel by their list index, so a list longer than the panel
// draws as a window of kVisibleRows rows that follows the selection (tab+0x14)
X86_FUNC(sub_001734F0) {
    static std::unordered_map<uint32_t, uint32_t> first_row;  // by tab
    uint32_t tab = ctx.ecx, vec = tab + 4, data = kernel::R32(vec), size = kernel::R32(vec + 4);
    if (size <= kVisibleRows) return __imp__sub_001734F0(ctx, base);
    uint32_t sel = std::min(kernel::R32(tab + 0x14), size - 1);
    uint32_t& first = first_row[tab];
    if (sel < first) first = sel;
    if (sel >= first + kVisibleRows) first = sel - kVisibleRows + 1;
    first = std::min(first, size - kVisibleRows);
    kernel::W32(vec, data + 4 * first);
    kernel::W32(vec + 4, kVisibleRows);
    __imp__sub_001734F0(ctx, base);
    kernel::W32(vec, data);
    kernel::W32(vec + 4, size);
}

// slider draw: our choices follow their value, and draw without the " : 0.00" value text
X86_FUNC(sub_00172620) {
    uint32_t item = ctx.ecx;
    int i = ChoiceOf(item);
    if (i < 0) return __imp__sub_00172620(ctx, base);
    Choice& c = g_choices[i];
    uint32_t va = g_block + 4 * uint32_t(i);
    float v = GF(va);
    if (v != float(c.index)) {
        uint32_t last = uint32_t(c.labels.size() - 1);
        uint32_t next = v > float(c.index) ? std::min(c.index + 1, last) : (c.index ? c.index - 1 : 0);
        SetFloat(va, float(next));
        if (next != c.index) {
            c.index = next;
            c.apply(c);
            app::Save();
            LOGI("options: %s = %s", c.name, c.labels[c.index].c_str());
        }
        SetLabel(item, std::string(c.name) + ": " + c.labels[c.index]);
    }
    char saved[9];
    char* format = static_cast<char*>(kernel::HostPtr(kSliderFormat));
    std::memcpy(saved, format, sizeof(saved));
    format[0] = 0;
    __imp__sub_00172620(ctx, base);
    std::memcpy(format, saved, sizeof(saved));
}

// toggle draw: our toggles write their value to the settings
X86_FUNC(sub_001722A0) {
    uint32_t item = ctx.ecx, v = kernel::R32(item + 0xC);
    if (g_block && v >= g_block + kToggleOffset && v < g_block + kToggleOffset + kToggles) {
        const Toggle& t = g_toggles[v - g_block - kToggleOffset];
        bool on = *static_cast<uint8_t*>(kernel::HostPtr(v)) != 0;
        if (on != *t.target()) {
            *t.target() = on;
            app::Save();
            LOGI("options: %s = %d", t.name, on);
        }
    }
    __imp__sub_001722A0(ctx, base);
}

// Game tab constructor (thiscall, 1 stack arg): our rows after the game's
X86_FUNC(sub_00174960) {
    uint32_t tab = ctx.ecx;
    __imp__sub_00174960(ctx, base);
    if (!EnsureBlock(ctx)) return;
    uint32_t eax = ctx.eax;
    AddGameTabRows(ctx, tab, kGameTab);
    ctx.eax = eax;
}

// movie screen update (thiscall, 1 stack arg). Movie 201 is the start-up logos and legal screen; with Skip Intro it
// stops at once, the way the game's own skip does it (sub_0010EF00 allows that only after a few seconds): the
// player's stop (virtual +8) and the player pointer (+0x14C) cleared. +0x118 movie number, +0x104 start delay.
X86_FUNC(sub_00110950) {
    uint32_t screen = ctx.ecx, player = kernel::R32(screen + 0x14C);
    if (pc::Get().skip_intro && player && kernel::R32(screen + 0x118) == 201 && !kernel::R32(screen + 0x104)) {
        ThisCall(ctx, kernel::R32(kernel::R32(player) + 8), player, {});
        kernel::W32(screen + 0x14C, 0);
        LOGI("options: intro movie skipped");
    }
    __imp__sub_00110950(ctx, base);
}

// camera projection (thiscall: camera, out matrix; sub_00027C10): field of view and ultrawide on the result.
// m[0] and m[5] are the x and y scales; a wider field shrinks both, ultrawide shrinks x so the picture shown at the
// output's aspect (app::WideAspect) keeps its proportions.
X86_FUNC(sub_00027C10) {
    uint32_t out = kernel::R32(ctx.esp + 4);
    __imp__sub_00027C10(ctx, base);
    float fov = std::clamp(pc::Get().fov, 50u, 200u) / 100.0f;
    float sx = 1 / fov, sy = 1 / fov;
    if (app::Widescreen()) sx *= (16.0f / 9.0f) / app::WideAspect();
    if (sx != 1 || sy != 1) {
        SetFloat(out, GF(out) * sx);
        SetFloat(out + 0x14, GF(out + 0x14) * sy);
    }
}


// Main menu (the title screen's list, built by sub_001555A0 from the labels New Game, Saved Games, Options): shown as
// Load Game, New Game, Options, Quit Game. The list widget (sub_001B9CB0, thiscall, 1 stack arg: a NULL ended array of
// label strings) is a plain object: +0 item count, +4 the selected item. sub_00151E70 starts the chosen item from the
// selected index copied to screen+0x16C: 0 New Game, 1 Saved Games, 2 Options, anything else nothing. The hook in
// config/game.toml at 0x151F1E, after that copy, turns the shown index into the game's own, and 3 is Quit.
namespace {
constexpr uint32_t kMenuListCaller = 0x1556C2;  // where sub_001555A0 returns from making its list
constexpr uint32_t kQuit = 3, kResume = 4;
// shown item -> the game's own item; with a saved game Resume is first
constexpr uint32_t kMapNoSave[4] = {1, 0, 2, kQuit}, kMapSave[5] = {kResume, 1, 0, 2, kQuit};
bool g_has_save = false;
uint32_t MenuItems() { return g_has_save ? 5 : 4; }
uint32_t MenuMap(uint32_t shown) { return g_has_save ? kMapSave[shown] : kMapNoSave[shown]; }
uint32_t g_menu_block = 0;                                   // the label array and the texts we add
uint32_t g_main_list = 0;                                    // the main menu's list widget
// the list's text starts at x = 0.4 of the picture; the block, left aligned, is moved right to sit under the logo
constexpr float kMenuShiftX = 0.0129f;
}  // namespace

X86_FUNC(sub_001B9CB0) {
    uint32_t list = ctx.ecx, array = kernel::R32(ctx.esp + 4);
    bool main_menu = kernel::R32(ctx.esp) == kMenuListCaller;
    if (main_menu) {
        if (!g_menu_block) {
            g_menu_block = kernel::CallGuest(ctx, kNew, {0x80});
            if (g_menu_block) {
                std::memset(kernel::HostPtr(g_menu_block), 0, 0x80);
                std::memcpy(kernel::HostPtr(g_menu_block + 0x30), "Load Game", 10);
                std::memcpy(kernel::HostPtr(g_menu_block + 0x40), "Quit Game", 10);
                std::memcpy(kernel::HostPtr(g_menu_block + 0x50), "Resume", 7);
            }
        }
        if (g_menu_block) {
            // the game's New Game and Options labels stay (translated); Saved Games is shown as Load Game
            g_has_save = pc::HasSave();
            uint32_t n = 0;
            if (g_has_save) kernel::W32(g_menu_block + 4 * n++ + 0x60, g_menu_block + 0x50);
            kernel::W32(g_menu_block + 4 * n++ + 0x60, g_menu_block + 0x30);
            kernel::W32(g_menu_block + 4 * n++ + 0x60, kernel::R32(array));
            kernel::W32(g_menu_block + 4 * n++ + 0x60, kernel::R32(array + 8));
            kernel::W32(g_menu_block + 4 * n++ + 0x60, g_menu_block + 0x40);
            kernel::W32(g_menu_block + 4 * n + 0x60, 0);
            kernel::W32(ctx.esp + 4, g_menu_block + 0x60);
        } else {
            main_menu = false;
        }
    }
    __imp__sub_001B9CB0(ctx, base);
    if (main_menu) {
        kernel::W32(list + 4, g_has_save ? 0 : 1);  // Resume, else New Game
        g_main_list = list;
    }
}

// [[hook]] at 0x001B9F02 in the list draw (sub_001B9DA0), before it passes the position of an item's text ([ebp-0x14]
// x, [ebp-0x10] y; edi the list): the main menu's list moves right
void MainMenuTextX(X86Context& ctx, uint8_t*) {
    if (ctx.edi != g_main_list || !g_main_list) return;
    SetFloat(ctx.ebp - 0x14, GF(ctx.ebp - 0x14) + kMenuShiftX);
}

// [[hook]] at 0x00151F1E in sub_00151E70, esi the screen
void MainMenuSelect(X86Context& ctx, uint8_t*) {
    uint32_t screen = ctx.esi, list = kernel::R32(screen + 0x12C);
    if (!list || kernel::R32(list) != MenuItems()) return;
    uint32_t shown = kernel::R32(list + 4);
    if (shown >= MenuItems()) return;
    uint32_t item = MenuMap(shown);
    if (item == kResume) {
        LOGI("main menu: Resume");
        item = 1;  // the Saved Games screen, then A, A
        pc::ResumeKeys();
    }
    kernel::W32(screen + 0x16C, item);
    if (item == kQuit) {
        LOGI("main menu: Quit Game");
#ifdef _WIN32
        PostMessageW(static_cast<HWND>(app::Window()), WM_CLOSE, 0, 0);
#else
        SDL_Event quit{};
        quit.type = SDL_EVENT_QUIT;
        SDL_PushEvent(&quit);
#endif
    }
}

// [[hook]] at 0x00155424 in sub_001551D0, esi the text looked up for PressStartButton ("Please press START to begin"):
// a keyboard player has no START, Space is A
void TitlePrompt(X86Context& ctx, uint8_t*) {
    static uint32_t text = 0;
    if (!text) {
        const char msg[] = "Press Space to begin";
        text = kernel::CallGuest(ctx, kNew, {sizeof msg});
        if (text) std::memcpy(kernel::HostPtr(text), msg, sizeof msg);
    }
    if (text) ctx.esi = text;
}

// Pesto-Pal help bar text (thiscall on the menu root at [0x3939A4], 1 stack arg: a refcounted string taken over):
// with Hints off an empty string goes in its place, and the caller's reference is let go as the callee would
X86_FUNC(sub_00155870) {
    uint32_t arg = kernel::R32(ctx.esp + 4);
    if (!pc::Get().hints && arg && kernel::R32(arg + 4) && EnsureBlock(ctx)) {
        if (uint32_t empty = NewString(ctx, g_block + kToggleOffset + kToggles)) {  // a zero byte in the block
            kernel::W32(ctx.esp + 4, empty);
            uint32_t refs = kernel::R32(arg) - 1;
            kernel::W32(arg, refs);
            if (!refs) {
                kernel::CallGuest(ctx, kFree, {kernel::R32(arg + 0xC)});
                kernel::CallGuest(ctx, kFree, {arg});
            }
        }
    }
    __imp__sub_00155870(ctx, base);
}
