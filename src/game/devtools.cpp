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
#include <cstring>

#include "xdk/hle.h"

#include "../common/pc.h"

X86_EXTERN_FUNC(__imp__sub_00203650);
X86_EXTERN_FUNC(__imp__sub_000D87C0);
X86_EXTERN_FUNC(__imp__sub_000C98C0);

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
