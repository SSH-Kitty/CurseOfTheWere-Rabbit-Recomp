#!/usr/bin/env python3
"""Runs a captured vertex program offline (draw_NNNN.bin from a debug capture, see backend_common.cpp
CaptureProgramDraw) and lists the vertices that land far from the rest, with the a0 values and constants they read.

    vsrun.py captures/<time>/draw_0198.bin [...]
"""
import math
import struct
import sys

FORMATS = {2: ("<4f", 16), 6: ("<3f", 12), 16: ("<2f", 8), 41: ("<f", 4)}  # DXGI float formats
UNORM8 = {28: (0, 1, 2, 3), 87: (2, 1, 0, 3)}  # R8G8B8A8, B8G8R8A8: byte per x y z w


def f(word, bit, n):
    return (word >> bit) & ((1 << n) - 1)


def load(path):
    b = open(path, "rb").read()
    index16, count, base, regs, words, first, nverts = struct.unpack_from("<7I", b, 0)
    base = struct.unpack("<i", struct.pack("<I", base))[0]
    o = 28
    c = [list(struct.unpack_from("<4f", b, o + r * 16)) for r in range(192)]
    o += 192 * 16
    prog = list(struct.unpack_from(f"<{words}I", b, o))
    o += words * 4
    size = 2 if index16 else 4
    idx = list(struct.unpack_from(f"<{count}{'H' if index16 else 'I'}", b, o))
    o += count * size
    inputs = {}
    for r in range(16):
        if not regs >> r & 1:
            continue
        fmt, stride, off, n, va = struct.unpack_from("<5I", b, o)
        o += 20
        inputs[r] = (fmt, stride, off, b[o:o + n], va)
        o += n
    return dict(base=base, first=first, regs=regs, c=c, prog=prog, idx=idx, inputs=inputs)


def fetch(d, r, v):
    if r not in d["inputs"]:
        return [1.0] * 4 if r == 3 else [0.0, 0.0, 0.0, 1.0]
    fmt, stride, off, buf, _ = d["inputs"][r]
    at = (v - d["first"]) * stride + off
    out = [0.0, 0.0, 0.0, 1.0]
    if fmt in FORMATS:
        pat, n = FORMATS[fmt]
        if at + n > len(buf):
            return None
        vals = struct.unpack_from(pat, buf, at)
        out[:len(vals)] = vals
    elif fmt in UNORM8:
        if at + 4 > len(buf):
            return None
        out = [buf[at + i] / 255.0 for i in UNORM8[fmt]]
    else:
        raise SystemExit(f"v{r}: DXGI format {fmt} not handled")
    return out


def run(d, v):
    """returns oPos, the a0 values set and the constant registers read through a0"""
    R = [[0.0] * 4 for _ in range(13)]  # R12 is oPos
    vin = [fetch(d, r, v) for r in range(16)]
    if vin[0] is None:
        return None
    a0, a0s, reads = 0, [], []
    c = d["c"]

    def src(word, which):
        if which == 0:
            neg, sw = f(word[1], 8, 1), [f(word[1], 6, 2), f(word[1], 4, 2), f(word[1], 2, 2), f(word[1], 0, 2)]
            reg, mux = f(word[2], 28, 4), f(word[2], 26, 2)
        elif which == 1:
            neg, sw = f(word[2], 25, 1), [f(word[2], 23, 2), f(word[2], 21, 2), f(word[2], 19, 2), f(word[2], 17, 2)]
            reg, mux = f(word[2], 13, 4), f(word[2], 11, 2)
        else:
            neg, sw = f(word[2], 10, 1), [f(word[2], 8, 2), f(word[2], 6, 2), f(word[2], 4, 2), f(word[2], 2, 2)]
            reg, mux = f(word[2], 0, 2) << 2 | f(word[3], 30, 2), f(word[3], 28, 2)
            if 2 <= f(word[1], 25, 3) <= 6:
                sw = [sw[0]] * 4
        if mux == 1:
            base = R[reg]
        elif mux == 2:
            base = vin[f(word[1], 9, 4)]
        else:
            cr = f(word[1], 13, 8)
            if f(word[3], 1, 1):
                i = min(max(a0 + cr, 0), 191)
                reads.append(i)
                base = c[i]
            else:
                base = c[cr]
        x = [base[s] for s in sw]
        return [-t for t in x] if neg else x

    def mul(a, b):
        return [0.0 if (p == 0 or q == 0) else p * q for p, q in zip(a, b)]

    for n in range(0, len(d["prog"]) - 3, 4):
        w = d["prog"][n:n + 4]
        mac, ilu = f(w[1], 21, 4), f(w[1], 25, 3)
        if mac or ilu:
            a, b, cc = src(w, 0), src(w, 1), src(w, 2)
            mr = ir = None
            if mac:
                mr = {1: lambda: a, 2: lambda: mul(a, b), 3: lambda: [p + q for p, q in zip(a, cc)],
                      4: lambda: [p + q for p, q in zip(mul(a, b), cc)],
                      5: lambda: [sum(p * q for p, q in zip(a[:3], b[:3]))] * 4,
                      6: lambda: [sum(p * q for p, q in zip(a[:3] + [1.0], b))] * 4,
                      7: lambda: [sum(p * q for p, q in zip(a, b))] * 4,
                      8: lambda: [1.0, a[1] * b[1], a[2], b[3]],
                      9: lambda: [min(p, q) for p, q in zip(a, b)], 10: lambda: [max(p, q) for p, q in zip(a, b)],
                      11: lambda: [float(p < q) for p, q in zip(a, b)], 12: lambda: [float(p >= q) for p, q in zip(a, b)],
                      13: lambda: a}[mac]()
            if ilu:
                x = cc[0]
                inv = (1.0 / x) if x else math.inf
                lg = math.log2(abs(x)) if x and math.isfinite(x) else -math.inf
                ir = {1: lambda: cc, 2: lambda: [inv] * 4, 3: lambda: [inv] * 4,
                      4: lambda: [1 / math.sqrt(abs(x)) if x else math.inf] * 4,
                      5: lambda: [2.0 ** min(math.floor(x), 1000), x - math.floor(x), 2.0 ** min(x, 1000), 1.0],
                      6: lambda: [math.floor(lg) if math.isfinite(lg) else lg, 1.0, lg, 1.0],
                      7: lambda: cc}[ilu]()
            r, omask = f(w[3], 20, 4), f(w[3], 12, 4)
            if mac == 13:
                a0 = math.floor(mr[0] + 1e-3)
                a0s.append(a0)
            elif mac:
                m = 0 if (ilu and r == 1) else f(w[3], 24, 4)
                if m and r <= 12:
                    for i in range(4):
                        if m >> (3 - i) & 1:
                            R[r][i] = mr[i]
            if ilu:
                m, rr = f(w[3], 16, 4), (1 if mac else r)
                if m and rr <= 12:
                    for i in range(4):
                        if m >> (3 - i) & 1:
                            R[rr][i] = ir[i]
            use_ilu = f(w[3], 2, 1) == 1
            if omask and f(w[3], 11, 1) and (f(w[3], 3, 8) & 0xF) == 0 and ((use_ilu and ilu) or (not use_ilu and mac and mac != 13)):
                srcv = ir if use_ilu else mr
                for i in range(4):
                    if omask >> (3 - i) & 1:
                        R[12][i] = srcv[i]
        if f(w[3], 0, 1):
            break
    return R[12], a0s, reads


def main():
    for path in sys.argv[1:]:
        d = load(path)
        verts = sorted({i + d["base"] for i in d["idx"]})
        res = {}
        for v in verts:
            r = run(d, v)
            if r:
                res[v] = r
        xs = sorted(p[0] for p, _, _ in res.values())
        ys = sorted(p[1] for p, _, _ in res.values())
        mx, my = xs[len(xs) // 2], ys[len(ys) // 2]
        spread = max(xs[len(xs) * 9 // 10] - xs[len(xs) // 10], ys[len(ys) * 9 // 10] - ys[len(ys) // 10], 1.0)
        a0_all = sorted({a for _, a0s, _ in res.values() for a in a0s})
        reads_all = sorted({i for _, _, rd in res.values() for i in rd})
        va = d["inputs"][0][4] if 0 in d["inputs"] else 0
        print(f"{path}: v0 at {va:08X}, {len(res)} vertices, centre {mx:.1f},{my:.1f} spread {spread:.1f}, a0 {a0_all[:3]}..{a0_all[-3:]}"
              f" constants read {reads_all[0] if reads_all else '-'}..{reads_all[-1] if reads_all else '-'}")
        for v, (p, a0s, rd) in res.items():
            if abs(p[0] - mx) > 4 * spread or abs(p[1] - my) > 4 * spread or not all(map(math.isfinite, p)):
                print(f"  vertex {v}: oPos {p[0]:.1f} {p[1]:.1f} {p[2]:.4g} w {p[3]:.4g}  a0 {a0s}  reads {sorted(set(rd))}"
                      f"  v2 {fetch(d, 2, v)} v3 {fetch(d, 3, v)}")


if __name__ == "__main__":
    main()
