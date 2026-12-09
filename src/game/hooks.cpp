// Hooks for default.xbe. A strong definition replaces the recompiled function at that address.
#include "xdk/hle.h"

// D3D, not matched by the 5849 signatures: how far the GPU trails a fence (odd argument) or the push buffer, as
// (target - *GpuTime) / 2 with GpuTime the pointer at CDevice+0x30. The HLE device never sets that pointer, and the
// host renders synchronously (FencePending is always false), so the GPU never trails: 0. stdcall, 1 argument.
X86_FUNC(sub_002DB9E0) {
    (void)base;
    ::kernel::Return(ctx, 0, 1);
}

