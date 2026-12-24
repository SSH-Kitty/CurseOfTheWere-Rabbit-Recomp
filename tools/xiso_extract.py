#!/usr/bin/env python3
"""Extract an Xbox disc image (XISO or full Redump dump) to a folder.

Usage: python3 xiso_extract.py game.iso out_dir
       python3 xiso_extract.py --selftest
"""
import struct
import sys
import tempfile
from pathlib import Path

SECTOR = 2048
MAGIC = b"MICROSOFT*XBOX*MEDIA"
# Game partition offsets: plain XISO, then Redump XGD1 / XGD2 / XGD3.
OFFSETS = (0, 0x18300000, 0xFD90000, 0x2080000)


def find_partition(f):
    for off in OFFSETS:
        f.seek(off + 32 * SECTOR)
        if f.read(20) == MAGIC:
            return off
    raise ValueError("no XDVDFS volume found")


def walk(f, part, sector, size, prefix="", seen=None):
    """Yield (path, start_sector, size, is_dir) for one directory tree."""
    if size == 0:
        return
    # a damaged or crafted image can point a folder at itself or an entry back up its own tree
    seen = set() if seen is None else seen
    if sector in seen or prefix.count("/") > 64:
        raise ValueError(f"directory loop in image at {prefix or '/'}")
    seen.add(sector)
    f.seek(part + sector * SECTOR)
    table = f.read(size)
    stack, visited = [0], set()
    while stack:
        entry = stack.pop()
        if entry in visited:
            raise ValueError(f"entry loop in image at {prefix or '/'}")
        visited.add(entry)
        off = entry * 4
        left, right, start, length, attr, nlen = struct.unpack_from("<HHIIBB", table, off)
        name = table[off + 14:off + 14 + nlen].decode("latin-1")
        if name in ("", ".", "..") or "/" in name or "\\" in name:
            raise ValueError(f"unsafe name in image: {name!r}")
        path = prefix + name
        is_dir = bool(attr & 0x10)
        yield path, start, length, is_dir
        if is_dir:
            yield from walk(f, part, start, length, path + "/", seen)
        for child in (left, right):
            if child not in (0, 0xFFFF):
                stack.append(child)


def extract(iso, out):
    out = Path(out)
    with open(iso, "rb") as f:
        part = find_partition(f)
        f.seek(part + 32 * SECTOR + 20)
        root_sector, root_size = struct.unpack("<II", f.read(8))
        for path, start, length, is_dir in walk(f, part, root_sector, root_size):
            dest = out / path
            if is_dir:
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            f.seek(part + start * SECTOR)
            with open(dest, "wb") as o:
                left = length
                while left:
                    chunk = f.read(min(left, 1 << 22))
                    if not chunk:
                        raise ValueError(f"image truncated in {path}")
                    o.write(chunk)
                    left -= len(chunk)
            print(f"{length:>12}  {path}")


def selftest():
    """Image with root {a.txt, sub/{b.bin}} at the XGD1 offset."""
    part = 0x18300000

    def entry(left, right, sector, size, attr, name):
        e = struct.pack("<HHIIBB", left, right, sector, size, attr, len(name)) + name
        return e + b"\xff" * (-len(e) % 4)

    first_len = len(entry(0, 0, 40, 5, 0x20, b"a.txt"))
    root = entry(0xFFFF, first_len // 4, 40, 5, 0x20, b"a.txt")  # right child = "sub"
    root += entry(0xFFFF, 0xFFFF, 34, 2048, 0x10, b"sub")
    sub = entry(0xFFFF, 0xFFFF, 41, 3, 0x20, b"b.bin")
    with tempfile.TemporaryDirectory() as d:
        iso = Path(d, "t.iso")
        with open(iso, "wb") as f:
            f.seek(part + 32 * SECTOR)
            f.write(MAGIC + struct.pack("<II", 33, len(root)))
            f.seek(part + 33 * SECTOR); f.write(root)
            f.seek(part + 34 * SECTOR); f.write(sub)
            f.seek(part + 40 * SECTOR); f.write(b"hello")
            f.seek(part + 41 * SECTOR); f.write(b"xyz")
        extract(iso, Path(d, "out"))
        assert Path(d, "out/a.txt").read_bytes() == b"hello"
        assert Path(d, "out/sub/b.bin").read_bytes() == b"xyz"
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) == 3:
        extract(sys.argv[1], sys.argv[2])
    else:
        sys.exit(__doc__)
