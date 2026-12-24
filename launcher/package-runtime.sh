#!/bin/sh
# Assembles the game runtime the launcher ships: src-tauri/runtime.zip (Linux) and src-tauri/runtime-win.zip (Windows,
# also what Proton runs). Our own code and the compiler only, never game files.
# They are zips because the AppImage builder rewrites every Linux binary and library it finds; stored, because the
# AppImage and the installer compress them better.
#   LINUX_BUILD, WIN_BUILD  the CMake build folders (default ../out/build/linux and ../out/build/win)
#   VCRUNTIME               folder with msvcp140.dll and vcruntime140*.dll (Windows releases; Proton has its own)
#   LLVM_CACHE              where the compiler downloads are kept
# usage: package-runtime.sh [linux] [windows]   (default both)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$here/..
LINUX_BUILD=${LINUX_BUILD:-$root/out/build/linux}
WIN_BUILD=${WIN_BUILD:-$root/out/build/win}
LLVM_CACHE=${LLVM_CACHE:-$root/out/llvm-cache}

# clang and lld, pinned; built on Ubuntu 22.04, so they run on any recent distribution
LLVM=llvm-mingw-20261202-ucrt
LLVM_URL=https://github.com/mstorsjo/llvm-mingw/releases/download/20261202
LLVM_LINUX=$LLVM-ubuntu-22.04-x86_64.tar.xz
LLVM_LINUX_SHA=a6e2251b0e80035795726afe6b8f5be7c095826ff28434188ce18c4b82f0802b
LLVM_WIN=$LLVM-x86_64.zip
LLVM_WIN_SHA=89853ceeae5863c9e69b13576d0da910b586aff5b250a3a4c2951cd71b497158

fetch() { # file sha256
    mkdir -p "$LLVM_CACHE"
    [ -f "$LLVM_CACHE/$1" ] || { curl -sSLf -o "$LLVM_CACHE/$1.part" "$LLVM_URL/$1"; mv "$LLVM_CACHE/$1.part" "$LLVM_CACHE/$1"; }
    # a bad download is removed, so the next run fetches it again instead of failing on it forever
    echo "$2  $LLVM_CACHE/$1" | sha256sum -c --quiet || { rm -f "$LLVM_CACHE/$1"; exit 1; }
}

common() { # build dir, target dir
    mkdir -p "$2/compiler"
    cp -rL "$1/compiler/config" "$1/compiler/include" "$1/compiler/xdk" "$2/compiler/"
    cp "$root/LICENSE" "$root/sdk/THIRD_PARTY.txt" "$2/"
    cp -r "$root/resources/ui" "$2/ui"  # the build window's fonts and pictures
}

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

linux() {
    out=$here/src-tauri/runtime
    rm -rf "$out"
    common "$LINUX_BUILD" "$out"
    cp "$LINUX_BUILD/WereRabbit" "$LINUX_BUILD/libdxcompiler.so" "$out/"
    strip "$out/WereRabbit"
    cp "$LINUX_BUILD/compiler/xbe_recomp" "$out/compiler/"
    fetch $LLVM_LINUX $LLVM_LINUX_SHA
    tar xf "$LLVM_CACHE/$LLVM_LINUX" -C "$tmp" --strip-components=1 --no-same-owner --wildcards \
        '*/bin/clang-23' '*/bin/lld' "$LLVM-ubuntu-22.04-x86_64/lib/libLLVM.so.23.1" \
        "$LLVM-ubuntu-22.04-x86_64/lib/libclang-cpp.so.23.1" '*/LICENSE.TXT'
    mkdir -p "$out/compiler/llvm/bin" "$out/compiler/llvm/lib"
    cp "$tmp/bin/clang-23" "$out/compiler/llvm/bin/clang"
    cp "$tmp/bin/lld" "$out/compiler/llvm/bin/ld.lld"
    cp "$tmp"/lib/*.so.23.1 "$out/compiler/llvm/lib/"
    cp "$tmp/LICENSE.TXT" "$out/compiler/LLVM-LICENSE.txt"
    cat > "$out/compiler/clang++" <<'SH'
#!/bin/sh
exec "$(dirname "$0")/llvm/bin/clang" --driver-mode=g++ --target=x86_64-linux-gnu -fuse-ld=lld "$@"
SH
    chmod 755 "$out/WereRabbit" "$out/compiler/clang++" "$out/compiler/xbe_recomp" "$out"/compiler/llvm/bin/*
}

windows() {
    out=$here/src-tauri/runtime-win
    rm -rf "$out"
    common "$WIN_BUILD" "$out"
    cp "$WIN_BUILD/WereRabbit.exe" "$WIN_BUILD/dxcompiler.dll" "$WIN_BUILD/dxil.dll" "$out/"
    cp "$WIN_BUILD/compiler/xbe_recomp.exe" "$WIN_BUILD/compiler/WereRabbit.lib" "$out/compiler/"
    fetch $LLVM_WIN $LLVM_WIN_SHA
    unzip -q -j "$LLVM_CACHE/$LLVM_WIN" "$LLVM-x86_64/bin/clang-23.exe" "$LLVM-x86_64/bin/ld.lld.exe" \
        "$LLVM-x86_64/bin/libLLVM-23.dll" "$LLVM-x86_64/bin/libclang-cpp.dll" "$LLVM-x86_64/bin/libc++.dll" "$LLVM-x86_64/bin/libunwind.dll" \
        "$LLVM-x86_64/LICENSE.TXT" -d "$tmp/win"
    cp "$tmp"/win/*.dll "$out/compiler/"
    cp "$tmp/win/clang-23.exe" "$out/compiler/clang.exe"
    cp "$tmp/win/ld.lld.exe" "$out/compiler/lld-link.exe"
    cp "$tmp/win/LICENSE.TXT" "$out/compiler/LLVM-LICENSE.txt"
    if [ -n "${VCRUNTIME:-}" ]; then
        cp "$VCRUNTIME/msvcp140.dll" "$VCRUNTIME/vcruntime140.dll" "$VCRUNTIME/vcruntime140_1.dll" "$out/"
        cp "$VCRUNTIME/msvcp140.dll" "$VCRUNTIME/vcruntime140.dll" "$out/compiler/"
    fi
}

none() { fetch $LLVM_LINUX $LLVM_LINUX_SHA; }
[ $# -gt 0 ] || set -- linux windows
for t in "$@"; do
    case $t in linux|windows|none) "$t" ;; *) echo "usage: package-runtime.sh [linux] [windows]" >&2; exit 2 ;; esac
done
# a last look: nothing from the game may ever be in there
if find "$here"/src-tauri/runtime* -iregex '.*\.\(iso\|xbe\|xbx\|fmv\|zap\|ovl\|xwb\)' -o -path '*/compiler/work*' | grep .; then
    echo "game files in the runtime package" >&2; exit 1
fi
for d in runtime runtime-win; do
    [ -d "$here/src-tauri/$d" ] || continue
    python3 - "$here/src-tauri/$d" <<'PY'
import pathlib, sys, zipfile
d = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(f"{d}.zip", "w", zipfile.ZIP_STORED) as z:
    for f in sorted(p for p in d.rglob("*") if p.is_file()):
        z.write(f, f.relative_to(d))
assert zipfile.ZipFile(f"{d}.zip").testzip() is None
PY
    rm -rf "$here/src-tauri/$d"
done
ls -l "$here"/src-tauri/runtime*.zip
