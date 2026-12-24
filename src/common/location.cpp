// Where the player is, for the Discord status: the game loads each district, arena and area as an OVL file out of
// resource\ovldata.zap, so the reads of that archive say which one is loading. The kernel tells us of every read
// (kernel::SetReadObserver); the archive's own directory maps an offset to the OVL's name.
//
// ZAP: "ZAP\0", u32 0x200, u32 entry count, u32 ?, then entries "\r\n" u32 size u16 name length, name with its NUL;
// a name ending in / opens a folder, ".." closes one. File data starts after the directory rounded up to 0x200, each
// file 0x200 aligned, in directory order.
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

#include "core/log.h"
#include "kernel/kernel.h"
#include "pc.h"

namespace pc {

namespace {

struct Ovl {
    uint64_t start, end;
    std::string name;  // "WallabyGardens/WG_Park.ovl"
};

std::mutex g_lock;
std::vector<Ovl> g_ovls;  // by start
bool g_listed = false;

bool IsArchive(const std::string& path) {
    if (path.size() < 11) return false;
    std::string tail = path.substr(path.size() - 11);
    std::transform(tail.begin(), tail.end(), tail.begin(), [](unsigned char c) { return char(std::tolower(c)); });
    return tail == "ovldata.zap";
}

void List(const std::string& path) {
    g_listed = true;
    std::vector<uint8_t> d;
    if (!kernel::ReadGameFile(path, 0, 4u << 20, d) || d.size() < 16 || std::memcmp(d.data(), "ZAP", 4) != 0) {
        LOGW("location: %s has no ZAP directory", path.c_str());
        return;
    }
    uint32_t count;
    std::memcpy(&count, &d[8], 4);
    size_t p = 16;
    std::vector<std::string> dirs;
    std::vector<std::pair<std::string, uint32_t>> files;
    uint32_t i = 0;
    for (; i < count; i++) {
        if (p + 8 > d.size() || d[p] != '\r' || d[p + 1] != '\n') break;
        uint32_t size;
        uint16_t len;
        std::memcpy(&size, &d[p + 2], 4);
        std::memcpy(&len, &d[p + 6], 2);
        p += 8;
        if (!len || p + len > d.size()) break;
        std::string name(reinterpret_cast<const char*>(&d[p]), len - 1);
        p += len;
        if (name == "..") {
            if (!dirs.empty()) dirs.pop_back();
        } else if (!name.empty() && name.back() == '/') {
            dirs.push_back(name);
        } else {
            std::string full;
            for (const std::string& dir : dirs) full += dir;
            files.emplace_back(full + name, size);
        }
    }
    if (i < count || files.empty()) {  // the data offsets follow from the whole directory
        LOGW("location: the ZAP directory of %s did not read", path.c_str());
        return;
    }
    uint64_t at = (p + 0x1FF) & ~uint64_t(0x1FF);
    for (auto& [name, size] : files) {
        g_ovls.push_back({at, at + size, name});
        at = (at + size + 0x1FF) & ~uint64_t(0x1FF);
    }
    LOGI("location: %zu OVLs in %s", g_ovls.size(), path.c_str());
}

// the OVLs that are a place of their own, with the name the game's map gives it (Text_US: "- Town Center - Park -")
struct Place {
    const char* ovl;
    const char* name;
};
const Place kPlaces[] = {
    {"WallabyGardens/WallabyGardens.ovl", "Town Center"},
    {"WallabyGardens/Arena2backgardens.ovl", "The Back Gardens"},
    {"WallabyGardens/Arena3ChurchYard.ovl", "The Churchyard"},
    {"Bogsea/Bogsea.ovl", "Wallersey"},
    {"Bogsea/Arena2allotments.ovl", "The Allotments"},
    {"Skagbridge/Skagbridge.ovl", "Grimsley"},
    {"Skagbridge/Arena1Farm.ovl", "The Town Farm"},
    {"Skagbridge/Arena2Factory.ovl", "Grimsley Factory"},
    {"TottingtonChase/TottingtonChase.ovl", "Tottington Hall"},
    {"TottingtonChase/TottingtonFete.ovl", "Tottington Hall"},
    {"TottingtonChase/TottingtonFinale.ovl", "Tottington Hall"},
};
// a load reads most of the place's OVL; the 32 KB blocks the game reads spill a little into the neighbours
constexpr uint64_t kPlaceBytes = 256 << 10, kTimeBytes = 64 << 10;

std::vector<uint64_t> g_bytes;  // per OVL, read since the reads last paused
int64_t g_last_read = 0;
std::string g_place, g_time;  // "Town Center", "Day" / "Night"; empty until a level loaded
std::string g_place_dir;      // the place's folder in the archive ("WallabyGardens/")
std::string g_interior;       // "The Greenhouse" / "The Shop" while inside one, else empty

// interiors: entering one makes the game look for its camera script (z:\greenhousecam.scr, a debug override that is
// never there); leaving reloads an area of the district, read from the district's folder. Names from Text_US.
struct Interior {
    const char* script;
    const char* name;
};
const Interior kInteriors[] = {{"greenhousecam.scr", "The Greenhouse"}, {"shopcam.scr", "The Shop"}};
bool g_in_level = false;

int64_t NowMs() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

void OnRead(const std::string& path, uint64_t offset, uint32_t bytes) {
    if (!IsArchive(path)) return;
    std::lock_guard lock(g_lock);
    if (!g_listed) List(path);
    if (g_ovls.empty()) return;
    g_bytes.resize(g_ovls.size());
    uint64_t end = offset + bytes;
    auto it = std::upper_bound(g_ovls.begin(), g_ovls.end(), offset, [](uint64_t o, const Ovl& v) { return o < v.start; });
    if (it != g_ovls.begin()) --it;
    for (; it != g_ovls.end() && it->start < end; ++it)
        if (it->end > offset) g_bytes[size_t(it - g_ovls.begin())] += std::min(end, it->end) - std::max(offset, it->start);
    g_last_read = NowMs();
}

void OnOpen(const std::string& path) {
    for (const Interior& in : kInteriors) {
        size_t n = std::strlen(in.script);
        if (path.size() < n) continue;
        std::string tail = path.substr(path.size() - n);
        std::transform(tail.begin(), tail.end(), tail.begin(), [](unsigned char c) { return char(std::tolower(c)); });
        if (tail != in.script) continue;
        std::lock_guard lock(g_lock);
        if (g_interior != in.name) LOGR("location: %s", in.name);
        g_interior = in.name;
    }
}

}  // namespace

void StartLocation() {
    kernel::SetReadObserver(OnRead);
    kernel::SetOpenObserver(OnOpen);
}

// dev aid (XBE_LOCATION_LOG): the overlay screens drawn each frame, logged as they come and go, with their vtable,
// layer (+0xD0) and the words at +0x90.. (position and size, as far as known)
namespace {
std::vector<uint32_t> g_screens_now, g_screens_last;
const bool kScreenLog = std::getenv("XBE_LOCATION_LOG") != nullptr;
uint32_t Guest32(uint32_t a) { return *static_cast<uint32_t*>(kernel::HostPtr(a)); }
}  // namespace

void NoteScreen(uint32_t screen) {
    if (kScreenLog && screen && std::find(g_screens_now.begin(), g_screens_now.end(), screen) == g_screens_now.end())
        g_screens_now.push_back(screen);
}

void ScreensFrame() {
    if (!kScreenLog) return;
    for (uint32_t s : g_screens_now)
        if (std::find(g_screens_last.begin(), g_screens_last.end(), s) == g_screens_last.end()) {
            float f[6];
            for (int i = 0; i < 6; i++) {
                uint32_t v = Guest32(s + 0x90 + i * 4);
                std::memcpy(&f[i], &v, 4);
            }
            LOGR("screens: + %08X vtable %08X layer %u  +90: %g %g %g %g %g %g", s, Guest32(s), Guest32(s + 0xD0), f[0], f[1],
                 f[2], f[3], f[4], f[5]);
        }
    for (uint32_t s : g_screens_last)
        if (std::find(g_screens_now.begin(), g_screens_now.end(), s) == g_screens_now.end())
            LOGR("screens: - %08X", s);
    g_screens_last.swap(g_screens_now);
    g_screens_now.clear();
}

// game thread, each frame: once the reads pause for a moment, what they loaded says where the player is
void LocationFrame() {
    bool in_level = InLevel();  // guest memory: read here, on the game thread, never by the Discord thread
    std::lock_guard lock(g_lock);
    g_in_level = in_level;
    if (!g_last_read || NowMs() - g_last_read < 1500) return;
    g_last_read = 0;
    const Place* place = nullptr;
    uint64_t most = kPlaceBytes - 1, day = 0, night = 0;
    for (size_t i = 0; i < g_bytes.size(); i++) {
        if (!g_bytes[i]) continue;
        for (const Place& p : kPlaces)
            if (g_bytes[i] > most && g_ovls[i].name == p.ovl) {
                most = g_bytes[i];
                place = &p;
            }
        // DayTime.ovl, WG_NightTime.ovl, Arena2FactoryNight.ovl, Arena3ChurchYard_DAY.ovl, ...
        std::string file = g_ovls[i].name.substr(g_ovls[i].name.rfind('/') + 1);
        std::transform(file.begin(), file.end(), file.begin(), [](unsigned char c) { return char(std::tolower(c)); });
        if (g_bytes[i] >= kTimeBytes && file.find("night") != std::string::npos) night += g_bytes[i];
        else if (g_bytes[i] >= kTimeBytes && file.find("day") != std::string::npos) day += g_bytes[i];
    }
    // dev aid: XBE_LOCATION_LOG=1 logs what each burst of reads loaded, biggest first
    static const bool dump = std::getenv("XBE_LOCATION_LOG");
    if (dump) {
        std::vector<size_t> order;
        for (size_t i = 0; i < g_bytes.size(); i++)
            if (g_bytes[i] >= kTimeBytes) order.push_back(i);
        std::sort(order.begin(), order.end(), [](size_t a, size_t b) { return g_bytes[a] > g_bytes[b]; });
        LOGR("location: reads paused, %zu OVLs over 64 KB", order.size());
        for (size_t k = 0; k < order.size() && k < 15; k++)
            LOGR("location:   %8llu KB %s", (unsigned long long)(g_bytes[order[k]] >> 10), g_ovls[order[k]].name.c_str());
    }
    // back out of an interior: an area of the district loaded again
    bool district_area = false;
    for (size_t i = 0; i < g_bytes.size() && !g_interior.empty() && !g_place_dir.empty(); i++)
        if (g_bytes[i] >= kPlaceBytes && g_ovls[i].name.compare(0, g_place_dir.size(), g_place_dir) == 0)
            district_area = true;
    std::fill(g_bytes.begin(), g_bytes.end(), 0);
    if (district_area && !place) {
        LOGR("location: left %s, back in %s", g_interior.c_str(), g_place.c_str());
        g_interior.clear();
    }
    if (!place) return;
    g_interior.clear();
    std::string time = night > day ? "Night" : day ? "Day" : "";
    if (place->name == g_place && time == g_time) return;  // (an interior left by a reload was cleared above)
    g_place = place->name;
    g_place_dir = std::string(place->ovl).substr(0, std::string(place->ovl).find('/') + 1);
    g_time = time;
    LOGR("location: %s%s%s", g_place.c_str(), g_time.empty() ? "" : ", ", g_time.c_str());
}

bool Location(std::string& place, std::string& time) {
    std::lock_guard lock(g_lock);
    place = !g_in_level ? "" : !g_interior.empty() ? g_interior : g_place;
    time = g_in_level ? g_time : "";
    return g_in_level;
}

}  // namespace pc
