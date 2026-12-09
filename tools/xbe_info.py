#!/usr/bin/env python3
"""Dump the parts of an Xbox XBE that matter for porting.

Usage: python3 xbe_info.py path/to/default.xbe
       python3 xbe_info.py --selftest

Prints the certificate (title, region, version), the XDK libraries the game
was linked against, the section table and every kernel import by name.
"""
import re
import struct
import sys
from pathlib import Path

# XOR keys that obfuscate the entry point and kernel thunk address.
KEYS = {"retail": (0xA8FC57AB, 0x5B6D40B6), "debug": (0x94859D4B, 0xEFB1F152)}
REGIONS = {1: "NA", 2: "JP", 4: "PAL", 0x80000000: "DEBUG"}


def kernel_names():
    names = {}
    for line in (Path(__file__).with_name("xboxkrnl.exe.def")).read_text().splitlines():
        m = re.match(r"\s+@?(\w+)(?:@\d+)?\s+@\s*(\d+)", line)
        if m:
            names[int(m[2])] = m[1]
    return names


def parse(data):
    if data[:4] != b"XBEH":
        raise ValueError("not an XBE (missing XBEH magic)")
    u32 = lambda off: struct.unpack_from("<I", data, off)[0]
    base, hdr_size, img_size = u32(0x104), u32(0x108), u32(0x10C)

    def hdr(va):  # header-area virtual address -> file offset
        off = va - base
        if not 0 <= off < hdr_size:
            raise ValueError(f"address {va:#x} outside XBE headers")
        return off

    def cstr(va):
        off = hdr(va)
        return data[off:data.index(b"\0", off)].decode("latin-1")

    sections = []
    for i in range(u32(0x11C)):
        o = hdr(u32(0x120)) + i * 0x38
        flags, vaddr, vsize, raw, rsize, name_va = struct.unpack_from("<6I", data, o)
        sections.append(dict(name=cstr(name_va), flags=flags, vaddr=vaddr,
                             vsize=vsize, raw=raw, rsize=rsize))

    def file_off(va):
        if base <= va < base + hdr_size:
            return va - base
        for s in sections:
            if s["vaddr"] <= va < s["vaddr"] + s["rsize"]:
                return s["raw"] + va - s["vaddr"]
        raise ValueError(f"address {va:#x} not backed by file data")

    # Pick the key set whose decoded entry point lands inside the image.
    for kind, (ekey, tkey) in KEYS.items():
        entry = u32(0x128) ^ ekey
        if base <= entry < base + img_size:
            break
    else:
        raise ValueError("entry point does not decode with retail or debug key")
    thunk = u32(0x158) ^ tkey

    imports, off = [], file_off(thunk)
    while (v := u32(off)) != 0:
        imports.append(v & 0x7FFFFFFF)
        off += 4

    libs = []
    for i in range(u32(0x160)):
        o = hdr(u32(0x164)) + i * 16
        name, major, minor, build, flags = struct.unpack_from("<8s4H", data, o)
        libs.append((name.rstrip(b"\0").decode(), f"{major}.{minor}.{build}",
                     "debug" if flags & 0x8000 else ""))

    c = hdr(u32(0x118))
    title = data[c + 0x0C:c + 0x5C].decode("utf-16-le").split("\0")[0]
    region = u32(c + 0xA0)
    cert = dict(title=title, title_id=u32(c + 0x08), region=region,
                regions=[n for b, n in REGIONS.items() if region & b],
                disk=u32(c + 0xA8), version=u32(c + 0xAC))

    debug_path = cstr(u32(0x14C)) if u32(0x14C) else ""
    return dict(kind=kind, base=base, entry=entry, thunk=thunk, cert=cert,
                libs=libs, sections=sections, imports=imports, debug_path=debug_path)


def report(x):
    names = kernel_names()
    c = x["cert"]
    tid = c["title_id"]
    print(f"Title      : {c['title']}")
    print(f"Title ID   : {tid:08X} ({chr(tid >> 24)}{chr((tid >> 16) & 0xFF)}-{tid & 0xFFFF:03d})")
    print(f"Region     : {c['region']:#x} {'/'.join(c['regions'])}")
    print(f"Version    : {c['version']:#x}   disk {c['disk']}")
    print(f"Build      : {x['kind']}   base {x['base']:#010x}   entry {x['entry']:#010x}")
    print(f"PDB path   : {x['debug_path'] or '-'}")
    print(f"\nXDK libraries ({len(x['libs'])}):")
    for name, ver, dbg in x["libs"]:
        print(f"  {name:<9}{ver} {dbg}")
    print(f"\nSections ({len(x['sections'])}):")
    for s in x["sections"]:
        print(f"  {s['name']:<10} va {s['vaddr']:#010x} vsize {s['vsize']:#9x} "
              f"raw {s['raw']:#9x} rsize {s['rsize']:#9x} flags {s['flags']:#x}")
    print(f"\nKernel imports ({len(x['imports'])}) thunk @ {x['thunk']:#010x}:")
    for o in sorted(x["imports"]):
        print(f"  {o:3d} {names.get(o, '?')}")


def selftest():
    """Build a tiny fake retail XBE and check it parses back."""
    base, d = 0x10000, bytearray(0x1000)
    d[:4] = b"XBEH"
    p = lambda off, *v: struct.pack_into("<" + "I" * len(v), d, off, *v)
    p(0x104, base, 0x800, 0x2000)
    p(0x118, base + 0x200)                          # certificate
    p(0x11C, 1, base + 0x400)                       # 1 section
    p(0x128, (base + 0x1000) ^ KEYS["retail"][0])   # entry
    p(0x14C, base + 0x500)                          # debug path
    p(0x158, (base + 0x1010) ^ KEYS["retail"][1])   # kernel thunk
    p(0x160, 1, base + 0x600)                       # 1 library
    struct.pack_into("<8s4H", d, 0x600, b"D3D8", 1, 0, 5849, 0)
    p(0x200 + 0x08, 0x4B4E0001)
    d[0x20C:0x20C + 8] = "Test".encode("utf-16-le")
    p(0x200 + 0xA0, 5)
    p(0x400, 0, base + 0x1000, 0x100, 0x800, 0x100, base + 0x480)
    d[0x480:0x486] = b".text\0"
    d[0x500:0x508] = b"x.pdb\0\0\0"
    p(0x800 + 0x10, 0x80000000 | 49, 0x80000000 | 187, 0)
    x = parse(bytes(d))
    assert x["kind"] == "retail" and x["entry"] == base + 0x1000
    assert x["imports"] == [49, 187], x["imports"]
    assert x["libs"] == [("D3D8", "1.0.5849", "")]
    assert x["sections"][0]["name"] == ".text"
    assert x["cert"]["title"] == "Test" and x["cert"]["regions"] == ["NA", "PAL"]
    assert x["debug_path"] == "x.pdb"
    names = kernel_names()
    assert names[49] == "HalReturnToFirmware" and names[187] == "NtClose"
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) == 2:
        report(parse(Path(sys.argv[1]).read_bytes()))
    else:
        sys.exit(__doc__)
