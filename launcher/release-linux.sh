#!/bin/sh
# Builds the Linux release (runtime + AppImage) inside Ubuntu 22.04, so it runs on any distribution with glibc 2.35
# or newer. Rootless: an Ubuntu base image entered with bubblewrap, kept in out/u2204 (about 3 GB once set up).
# Needs bwrap and curl on the host, the game's default.xbe in assets/ (the build recompiles it; nothing from it is
# shipped) and `npm ci` done in launcher/ui.
#   release-linux.sh            set up if needed, then build everything
#   release-linux.sh shell      a shell inside, for poking around
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/.." && pwd)
env_dir=$repo/out/u2204
root=$env_dir/root
BASE=ubuntu-base-22.04.5-base-amd64.tar.gz
BASE_SHA=242cd8898b33ea806ef5f13b1076ed7c76f9f989d18384452f7166692438ff1a
NODE=node-v22.12.0-linux-x64
NODE_SHA=22982235e1b71fa8850f82edd09cdae7e3f32df1764a9ec298c72d25ef2c164f
RUSTUP=1.29.3
RUSTUP_SHA=b1c8cb14e30889e7e2999e6b69e62d9e9b9ffc0f4df8180564d306d9680e6c55
RUST=1.98.1

inside() {
    bwrap --unshare-user --uid 0 --gid 0 --bind "$root" / --proc /proc --dev /dev --tmpfs /tmp \
        --ro-bind /etc/resolv.conf /etc/resolv.conf --bind "$repo" /src --chdir /src \
        --setenv HOME /root --setenv PATH /root/.cargo/bin:/opt/node/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
        --setenv DEBIAN_FRONTEND noninteractive --setenv APPIMAGE_EXTRACT_AND_RUN 1 "$@"
}

setup() {
    [ -f "$env_dir/ready" ] && return
    mkdir -p "$root"
    if [ ! -f "$root/etc/os-release" ]; then
        curl -sSLf -o "$env_dir/$BASE" "https://cdimage.ubuntu.com/ubuntu-base/releases/22.04/release/$BASE"
        echo "$BASE_SHA  $env_dir/$BASE" | sha256sum -c --quiet
        tar xzf "$env_dir/$BASE" -C "$root" --exclude='dev/*'
    fi
    curl -sSLf -o "$env_dir/$NODE.tar.xz" "https://nodejs.org/dist/v22.12.0/$NODE.tar.xz"
    echo "$NODE_SHA  $env_dir/$NODE.tar.xz" | sha256sum -c --quiet
    rm -rf "$root/opt/node" && mkdir -p "$root/opt/node" && tar xJf "$env_dir/$NODE.tar.xz" -C "$root/opt/node" --strip-components=1
    # rustup's installer pinned and checked, like the rest, rather than a script piped into sh
    curl -sSLf -o "$root/tmp-rustup-init" "https://static.rust-lang.org/rustup/archive/$RUSTUP/x86_64-unknown-linux-gnu/rustup-init"
    echo "$RUSTUP_SHA  $root/tmp-rustup-init" | sha256sum -c --quiet
    chmod +x "$root/tmp-rustup-init"
    # apt drops to its own user for downloads, which a user namespace with one uid doesn't have
    echo 'APT::Sandbox::User "root";' > "$root/etc/apt/apt.conf.d/99sandbox"
    # nor can it give files to other users, which dpkg-statoverride insists on (only for setuid helpers we don't use)
    [ -L "$root/usr/bin/dpkg-statoverride" ] || inside sh -c 'dpkg-divert --local --rename --add /usr/bin/dpkg-statoverride && ln -s /bin/true /usr/bin/dpkg-statoverride'
    inside sh -c 'dpkg --configure -a; apt-get update -q && apt-get install -f -yq && apt-get install -yq --no-install-recommends \
        build-essential g++-12 git curl ca-certificates file xz-utils zstd unzip python3 python3-pip pkg-config \
        ninja-build libwebkit2gtk-4.1-dev librsvg2-dev libssl-dev \
        libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxi-dev libxss-dev libxfixes-dev libxtst-dev \
        libwayland-dev libxkbcommon-dev wayland-protocols libdecor-0-dev libegl-dev libgl-dev libdrm-dev libgbm-dev \
        libpulse-dev libasound2-dev libpipewire-0.3-dev libudev-dev libdbus-1-dev libibus-1.0-dev && \
        pip3 install -q "cmake>=3.28,<4" && \
        /tmp-rustup-init -y -q --profile minimal --default-toolchain '"$RUST"' && rm /tmp-rustup-init'
    touch "$env_dir/ready"
}

build() {
    # the compiler players get is the pinned llvm-mingw clang (built on Ubuntu 22.04); the same one builds the runtime
    LLVM=llvm-mingw-20261202-ucrt-ubuntu-22.04-x86_64
    [ -f "$repo/out/llvm-cache/$LLVM.tar.xz" ] || "$here/package-runtime.sh" none
    [ -d "$repo/out/llvm-cache/$LLVM" ] || tar xf "$repo/out/llvm-cache/$LLVM.tar.xz" -C "$repo/out/llvm-cache"
    inside sh -ec "
        cc=/src/out/llvm-cache/$LLVM/bin
        cmake -S . -B out/build/linux-release -G Ninja -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_C_COMPILER=\$cc/clang -DCMAKE_CXX_COMPILER=\$cc/clang++ \
            -DCMAKE_C_FLAGS='--target=x86_64-linux-gnu -march=x86-64-v2' \
            -DCMAKE_CXX_FLAGS='--target=x86_64-linux-gnu -march=x86-64-v2 -stdlib=libstdc++' \
            -DCMAKE_EXE_LINKER_FLAGS='-fuse-ld=lld -rtlib=libgcc -unwindlib=libgcc' \
            -DCMAKE_SHARED_LINKER_FLAGS='-fuse-ld=lld -rtlib=libgcc -unwindlib=libgcc' -DWR_VERBOSE_LOG=OFF
        cmake --build out/build/linux-release --target WereRabbit
        LINUX_BUILD=/src/out/build/linux-release launcher/package-runtime.sh linux
        cd launcher
        CARGO_TARGET_DIR=/src/launcher/src-tauri/target-u2204 NO_STRIP=1 ./ui/node_modules/.bin/tauri build \
            --bundles appimage --config src-tauri/bundle.linux.json
    "
    ls -l "$here"/src-tauri/target-u2204/release/bundle/appimage/*.AppImage
}

setup
case "${1:-build}" in
shell) inside bash ;;
build) build ;;
esac
