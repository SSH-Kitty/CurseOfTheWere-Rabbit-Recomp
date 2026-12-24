// Developer tools on the game side (input and state in src/common/pc.cpp).
//
// Free camera: sub_00203650 (thiscall, 1 stack arg: out matrix) builds the view matrix before each 3D pass from the
// camera entity at [0x391A80] (rotation from sub_0007D400, position from sub_0007D430, then inverted in place by
// sub_002189C0). Its callers (sub_00203A20, sub_002042F0, sub_00204680) store it and pass it on as transform 1 (view)
// through the device wrapper's vtable +0xB8, so replacing the result moves the whole view. The game's camera entity
// itself is left alone: culling and sound still follow it.
//
// Hide HUD: sub_000D87C0 (ecx the device wrapper, dl which list; no stack args), called by sub_000C7230 after the
// scene, draws the overlay screens of one list through sub_000D8600, skipping those whose layer (+0xD0) bit is set
// in [0x392614]. dl = 1 is the list drawn last (0x388C5C), which holds the HUD: radar, prompts. Found with
// XBE_DRAW_CALLERS (the radar's draws return through 0xD869B, 0xD8800). It is skipped while no menu is open.
//
// Game Speed: sub_000C98C0 (thiscall, 1 stack arg: float seconds since the last frame) is the game's per-frame update
// (world, objects, camera, UI all take that step). The step is scaled; the frame rate stays. Scaling the CPU clock
// instead (rdtsc) also slowed the game's frame pacing and hung it at Freeze.
#include <atomic>
#include <cstdlib>
#include <cstring>
#include <iterator>
#include <map>
#include <mutex>
#include <string>

#include "core/log.h"
#include "xdk/hle.h"

#include "../common/pc.h"

X86_EXTERN_FUNC(__imp__sub_00203650);
X86_EXTERN_FUNC(__imp__sub_000D87C0);
X86_EXTERN_FUNC(__imp__sub_000C98C0);
X86_EXTERN_FUNC(__imp__sub_000D8600);

X86_FUNC(sub_00203650) {
    uint32_t out = kernel::R32(ctx.esp + 4);
    __imp__sub_00203650(ctx, base);
    if (!out) return;
    float game[16], view[16];
    std::memcpy(game, kernel::HostPtr(out), sizeof(game));
    if (pc::FreeCamView(game, view)) std::memcpy(kernel::HostPtr(out), view, sizeof(view));
}

X86_FUNC(sub_000D87C0) {
    if ((ctx.edx & 0xFF) && pc::HideHud()) return ::kernel::Return(ctx, ctx.eax, 0);
    __imp__sub_000D87C0(ctx, base);
}

X86_FUNC(sub_000C98C0) {
    float speed = pc::GameSpeed();
    if (speed != 1) {
        float step = GF(ctx.esp + 4) * speed;
        std::memcpy(kernel::HostPtr(ctx.esp + 4), &step, 4);
    }
    __imp__sub_000C98C0(ctx, base);
}

// sub_000D8600 (thiscall, ecx the overlay screen, 1 stack arg: the device wrapper) draws one overlay screen; called by
// sub_000D87C0 for each screen of a list. pc::NoteScreen watches which screens draw (dev aid, XBE_LOCATION_LOG).
X86_FUNC(sub_000D8600) {
    pc::NoteScreen(ctx.ecx);
    __imp__sub_000D8600(ctx, base);
}

// XBE_HEAP_CHECK=1 (dev aid): the game's heap checked. Alloc sub_0026C3E0 (thiscall on the heap, args flags, size)
// and free sub_0026C0B0 (thiscall, arg the block; the block's header is 16 bytes before it, low nibble 1 = free,
// and free sets it without looking). Logged: a free of a block already free or never handed out here, and a block
// handed out over one still live: memory given to two owners is what wrote 2D sprite vertices into level meshes.
// Callers: the return address and the one past the arguments, which names the caller of the new/delete wrappers.
X86_EXTERN_FUNC(__imp__sub_0026C3E0);
X86_EXTERN_FUNC(__imp__sub_0026C0B0);
X86_EXTERN_FUNC(__imp__sub_0026C210);
uint32_t GlowSource();  // sdk xdk/d3d8.cpp

// The game's main heap (object at [0x3AAB78]: alloc sub_0026C3E0, free sub_0026C0B0, trim sub_0026C210; every
// new/delete wrapper and XMemAlloc/XMemFree go through these) takes no lock: the console ran one thread at a time.
// Host threads run at once, so its three entry points share one recursive lock (alloc's out-of-memory path calls
// trim, alloc and free again).
std::recursive_mutex& GameHeapLock() {
    static std::recursive_mutex m;
    return m;
}

X86_FUNC(sub_0026C210) {
    std::lock_guard<std::recursive_mutex> heap_lock(GameHeapLock());
    __imp__sub_0026C210(ctx, base);
}
namespace {
bool HeapCheck() {
    static const bool on = std::getenv("XBE_HEAP_CHECK") != nullptr;
    return on;
}
struct Block {
    uint32_t end, caller, outer;
};
std::map<uint32_t, Block> g_live;  // ponytail: one lock and map for every heap, fine for a dev aid
std::mutex g_heap_lock;

// the heap has no lock of its own (the console ran one thread at a time): a second thread inside it at once is logged
std::atomic<uint32_t> g_heap_inside{0};  // guest thread (ethread) inside alloc or free, 0 none
uint32_t ThreadTag() {
    static std::atomic<uint32_t> next{1};
    thread_local uint32_t tag = next++;
    return tag;
}
struct HeapEntry {
    uint32_t me = ThreadTag(), was = 0;
    explicit HeapEntry(uint32_t caller) {
        uint32_t none = 0;
        if (!g_heap_inside.compare_exchange_strong(none, me) && none != me)
            LOGE("heap: thread %u entered the game heap (from %08X) while thread %u is inside it", me, caller, none);
        was = none;
    }
    ~HeapEntry() {
        uint32_t mine = me;
        if (!was) g_heap_inside.compare_exchange_strong(mine, 0);
    }
};

// return addresses on the guest stack (code range of this title), as XBE_DRAW_CALLERS finds them
std::string GuestStack(uint32_t esp) {
    std::string out;
    int found = 0;
    for (uint32_t sp = esp; sp < esp + 0x800 && found < 16; sp += 4) {
        uint32_t r = kernel::R32(sp);
        if (r < 0x11005 || r >= 0x2DAB48) continue;
        char b[12];
        std::snprintf(b, sizeof(b), " %X", r);
        out += b;
        found++;
    }
    return out;
}

// a block about to be freed, or just handed out, that holds the glow triangle's vertices (d3d8.cpp GlowSource)
void CheckGlow(const char* what, uint32_t p, uint32_t end, uint32_t esp) {
    uint32_t glow = GlowSource();
    if (glow && glow >= p && glow < end)
        LOGE("heap: %s %08X..%08X holds the glow triangle at %08X; stack%s", what, p, end, glow, GuestStack(esp).c_str());
}
}  // namespace

X86_FUNC(sub_0026C3E0) {
    std::lock_guard<std::recursive_mutex> heap_lock(GameHeapLock());
    if (!HeapCheck()) return __imp__sub_0026C3E0(ctx, base);
    LOG_FIRST(1, "heap: check on, first block asked for from %08X", kernel::R32(ctx.esp));
    uint32_t heap = ctx.ecx, size = kernel::R32(ctx.esp + 8);
    uint32_t caller = kernel::R32(ctx.esp), outer = kernel::R32(ctx.esp + 12);
    {
        HeapEntry inside(outer);
        __imp__sub_0026C3E0(ctx, base);
    }
    uint32_t p = ctx.eax;
    if (!p) return;
    std::lock_guard<std::mutex> lock(g_heap_lock);
    auto next = g_live.upper_bound(p);
    if (next != g_live.end() && next->first < p + size)
        LOGE("heap: %08X+%X (heap %08X, from %08X/%08X) overlaps live %08X..%08X (from %08X/%08X)", p, size, heap,
             caller, outer, next->first, next->second.end, next->second.caller, next->second.outer);
    if (next != g_live.begin()) {
        auto prev = std::prev(next);
        if (prev->second.end > p)
            LOGE("heap: %08X+%X (heap %08X, from %08X/%08X) overlaps live %08X..%08X (from %08X/%08X)", p, size, heap,
                 caller, outer, prev->first, prev->second.end, prev->second.caller, prev->second.outer);
    }
    g_live[p] = {p + size, caller, outer};
    CheckGlow("block handed out", p, p + size, ctx.esp);
}

X86_FUNC(sub_0026C0B0) {
    std::lock_guard<std::recursive_mutex> heap_lock(GameHeapLock());
    uint32_t p = kernel::R32(ctx.esp + 4);
    if (HeapCheck() && p) {
        uint32_t caller = kernel::R32(ctx.esp), outer = kernel::R32(ctx.esp + 8);
        uint32_t flags = kernel::R32(p - 0x10) & 0xF;
        std::lock_guard<std::mutex> lock(g_heap_lock);
        auto it = g_live.find(p);
        if (flags == 1) {
            LOGE("heap: double free of %08X (heap %08X) from %08X/%08X; handed out from %08X/%08X", p, ctx.ecx, caller,
                 outer, it != g_live.end() ? it->second.caller : 0, it != g_live.end() ? it->second.outer : 0);
        } else if (it == g_live.end()) {
            LOG_FIRST(32, "heap: free of %08X (heap %08X) not handed out by sub_0026C3E0, from %08X/%08X", p, ctx.ecx,
                      caller, outer);
        }
        if (it != g_live.end()) {
            CheckGlow("block freed", p, it->second.end, ctx.esp);
            g_live.erase(it);
        }
    }
    if (!HeapCheck()) return __imp__sub_0026C0B0(ctx, base);
    HeapEntry inside(kernel::R32(ctx.esp + 8));
    __imp__sub_0026C0B0(ctx, base);
}
