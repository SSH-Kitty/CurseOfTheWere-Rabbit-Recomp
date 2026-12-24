<div align="center">

# Curse of the Were-Rabbit Recompiled

**An unofficial native PC port of the original Xbox game, made by static recompilation**

[![Latest release](https://img.shields.io/github/v/release/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp?label=release)](https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/releases/latest)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20Linux%20(Proton)-blue)
![Renderers](https://img.shields.io/badge/renderers-Vulkan%20%7C%20D3D12%20%7C%20D3D11-orange)

</div>

*Wallace & Gromit: The Curse of the Were-Rabbit* (Frontier Developments, 2005) is brought to the PC by translating the Xbox game's x86 code to C++ ahead of time and building it into a 64-bit Windows executable. The Xbox kernel, Direct3D 8 and DirectSound are reimplemented on the PC, and everything is drawn with Vulkan, Direct3D 12 or Direct3D 11. No emulator is involved. It runs on Windows, and on Linux through Proton or Wine.

Built with [Xbox XBE Recomp](https://github.com/TGP482/XboxXBERecomp) by TGP482.

> [!IMPORTANT]
> **This repository and its releases contain no game assets and no game code.** You need your own legally acquired copy of the original Xbox game to play or build this project. The game's code is compiled on your own PC from your own copy on first start.

> [!NOTE]
> This is a fan project. It is not affiliated with, endorsed by or sponsored by Aardman Animations, DreamWorks Animation, Frontier Developments or Konami. *Wallace & Gromit* and *The Curse of the Were-Rabbit* are trademarks of their respective owners. See [Legal](#legal).

## Table of Contents
- [Supported Version](#supported-version)
- [Installation](#installation)
- [Features](#features)
- [Controls](#controls)
- [HD Textures and Menu Video](#hd-textures-and-menu-video)
- [System Requirements](#system-requirements)
- [FAQ](#faq)
- [Known Issues](#known-issues)
- [Building](#building)
- [Credits](#credits)
- [Legal](#legal)

## Supported Version

| Platform | Region | Title ID | Version | `default.xbe` SHA-256 |
|---|---|---|---|---|
| Original Xbox | NTSC-U / PAL | KN-052 (`4B4E0034`) | 2 | `0d301e48eaf590c9917b99bde38a049df4270ca074e5e7fe3f66f872be641ea6` |

Check your copy with `sha256sum assets/default.xbe` on Linux, or `certutil -hashfile assets\default.xbe SHA256` on Windows. Other versions are not supported.

## Installation

### Windows

1. Download the latest release from the [Releases](https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/releases) page and unzip it.
2. Put your game's files in the `assets` folder beside `WereRabbit.exe`: all the files from the disc, with `default.xbe` and the `resource` and `movies` folders directly inside `assets`. `tools/xiso_extract.py` in this repository extracts them from a disc image.
3. Run `WereRabbit.exe`. The first start compiles the game's code for your PC, which takes a few minutes and only happens once.
4. Settings are in the game's own pause menu under **Options**, and are saved to `settings.toml` beside the exe.

### Linux

1. Download the `.AppImage` from the [Releases](https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/releases) page.
2. Double-click it. If nothing happens, open its Properties and allow it to run as a program first (or run `chmod +x` on it).
3. Follow the setup: it asks for your disc image (`.iso`), checks it and builds the game's code.

> [!TIP]
> **Windows version through Proton:** add `WereRabbit.exe` to Steam as a non-Steam game and force a Proton version in its compatibility settings (GE-Proton recommended), or run it with Wine.

## Features

### Graphics
- **Graphics section in Options** - A new section in the pause menu's Options screen, built from the game's own menu widgets so it looks like it belongs there. Changes apply while the game runs.
- **Display Mode and Resolution** - Fullscreen, borderless or windowed, at any resolution your monitor reports, replacing the Xbox's 640x480. <kbd>Alt</kbd>+<kbd>Enter</kbd> switches between windowed and fullscreen.
- **Render Scale** - Renders the game above or below the output resolution, for supersampling or extra speed.
- **Frame Rate Cap and V-Sync** - Caps the frame rate or removes the cap.
- **Renderer** - Choose between Vulkan, Direct3D 12 and Direct3D 11.
- **Field of View** - Widens or narrows the gameplay camera.
- **Detail Distance** - Keeps the detailed models further from the camera.
- **Texture Filtering** - Anisotropic filtering on all textures.
- **FXAA, Sharpening and Brightness** - Smooths jagged edges, sharpens the image and adjusts brightness (Vulkan renderer).
- **Effects** - Depth of field, glow, heat haze, particles and shadows can each be turned on or off.
- **Shader Cache** - Compiled shaders are saved to the `shadercache` folder beside the exe, so each one is compiled only once instead of on every start.
- **Ultrawide** *(experimental)* - Fills screens wider than 16:9. It has not been tested on an ultrawide monitor yet.
- **FPS Counter** - Shows the frame rate on screen.
- **HD Texture Packs** - Loads replacement texture packs, picked from the **Textures** row. See [HD Textures and Menu Video](#hd-textures-and-menu-video).

### Audio
- **Audio Output** - 5.1 surround, stereo or mono.
- **Master Volume** and **Mute in Background**.

### Input
- **Keyboard and Mouse** - Full keyboard and mouse play with raw mouse input and adjustable sensitivity. Every key can be rebound in the `[keys]` section of `settings.toml`. In menus the mouse clicks and scrolls.
- **Controller** - Xbox, PlayStation and Switch controllers through SDL3, with hot plugging, rumble, adjustable camera speed and stick deadzone.

### Game
- **Skip Intro** - Skips the start-up logos.
- **Pause in Background** - Pauses the game while its window is in the background.
- **Hide HUD** - Hides the HUD, also with <kbd>F6</kbd>.
- **Menu Hints** - Turns the help bar at the bottom of the menus on or off.
- **Quit Game** - A Quit Game option on the main menu.
- **Save Backups** - Saves live in their own folder, and every start keeps a backup of the last 10 sessions.
- **Discord Status** - Shows the game and your play time in Discord.

### Cheats
- **Game Speed** - Runs the game from 10% to 300% speed.
- **Free Camera** - Detaches the camera to fly around the world, with <kbd>F5</kbd> or the Back button. Handy for screenshots and videos.

## Controls

The keyboard and mouse act as controller 1.

| Action | Keyboard and Mouse | Controller |
|---|---|---|
| Move | <kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd> | Left stick |
| Camera | Mouse, or <kbd>I</kbd> <kbd>J</kbd> <kbd>K</kbd> <kbd>L</kbd> | Right stick |
| Zoom | Mouse wheel | Right stick up / down |
| A | <kbd>Space</kbd> / <kbd>Enter</kbd> / left click in menus | A |
| B | <kbd>Q</kbd> / <kbd>Backspace</kbd> / right click in menus | B |
| X | <kbd>E</kbd> | X |
| Y | <kbd>R</kbd> | Y |
| White / Black | <kbd>Z</kbd> / <kbd>C</kbd> | LB / RB |
| Left / right trigger | Right / left mouse button | LT / RT |
| Start | <kbd>Esc</kbd> | Start |
| Back | <kbd>Tab</kbd> | Back |
| D-pad | Arrow keys | D-pad |
| Switch Pesto-Pal tabs | <kbd>Q</kbd> / <kbd>E</kbd> in menus | LT / RT |
| Free camera / Hide HUD | <kbd>F5</kbd> / <kbd>F6</kbd> | |
| Windowed / fullscreen | <kbd>Alt</kbd>+<kbd>Enter</kbd> | |

## HD Textures and Menu Video

Texture packs are folders in `textures/packs/` beside the exe. Each one shows up in **Options > Graphics > Textures**, and a pack copied in while the game runs appears the next time the section opens.

No texture pack is included: upscaled textures are still the game's artwork. `tools/wrhd` holds the scripts to make your own pack from your own copy of the game (Python 3 with Pillow and NumPy, plus [Real-ESRGAN ncnn Vulkan](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan)):

```sh
python3 tools/wrhd/textures/extract.py assets/resource/ovldata.zap src   # every texture as PNG
python3 tools/wrhd/textures/prep.py                                       # wrap padding so tiling textures stay seamless
realesrgan-ncnn-vulkan -i pad -o up -n realesrgan-x4plus                  # 4x upscale
python3 tools/wrhd/textures/finish.py textures/packs/HD                   # crop, cap size, restore hard alpha edges
```

The main menu's background video can also be replaced: `tools/wrhd/build_movie.py` builds an upscaled version of the original, and `tools/wrhd/custom_menu.py clip.mp4` puts your own footage there (`--restore` undoes it).

## System Requirements

- **OS:** Windows 10 or 11, 64-bit. Linux through Proton (GE-Proton recommended) or Wine.
- **CPU:** x86-64 with SSE4.2 and POPCNT (Intel Core 1st generation, AMD FX or newer).
- **GPU:** Vulkan, Direct3D 12 or Direct3D 11 support.
- **Storage:** about 3 GB for the game files, the compiled game code, saves and shader cache, plus the size of any texture pack.

## FAQ

#### What is static recompilation?
The game's original x86 machine code is translated into C++ once, ahead of time, and compiled into a native program, instead of being interpreted while you play. There is no emulator: the Xbox's system libraries are reimplemented on the PC. The game's own code runs as it did on the Xbox, which keeps its behaviour intact while allowing higher resolutions, new options and new controls.

#### Is this a decompilation?
No. A decompilation rewrites a game's code as readable source by hand. This project translates the compiled code automatically and adds fixes and features through hooks.

#### Why does the first start take a while?
The release contains no game code. On first start the bundled compiler builds the game's code from your own `default.xbe`. This only happens once, and again if the exe is updated.

#### Where are my saves?
- **Windows:** `Saved Games\Curse of the Were-Rabbit Recompiled`
- **Linux (Proton or Wine):** `~/.local/share/were-rabbit-recomp`

Each folder holds `hdd` (the Xbox hard disk with your saves) and `backups` (the last 10 starts).

#### Does it work on Steam Deck?
It should run through Proton as on any Linux PC, but it has not been tested on a Steam Deck yet.

## Known Issues
- A flat, untextured shape can flash through the scene for a single frame in some places.
- Development and testing so far have been on Linux through Proton and Wine. Native Windows has not been tested yet.
- Not yet tested in game: how depth of field, glow, heat haze, detail distance, brightness, sharpening and FXAA look, <kbd>Alt</kbd>+<kbd>Enter</kbd>, choosing a second monitor, and game speed above 60 FPS.
- Ultrawide has not been tested on an ultrawide monitor, and the HUD stretches to the screen's width.
- FXAA and brightness work on the Vulkan renderer only.
- In menus, the mouse clicks and scrolls but does not select items by hovering over them.

Please report problems on the [Issues](https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/issues) page, with the log from the `logs` folder beside the exe.

## Building

### 1. Clone the repository
```sh
git clone --recursive https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp.git
cd CurseOfTheWere-Rabbit-Recomp
```

### 2. Apply the SDK patch
The `sdk` submodule is Xbox XBE Recomp at a fixed commit. This project's changes to it (raw push-buffer drawing, texture packs, the menu video and more) are kept as one patch:
```sh
git -C sdk apply ../patches/sdk-0001-push-buffer-arrays.patch
```

### 3. Add the game files
Put your extracted game files in the `assets` folder: `default.xbe` with the `resource` and `movies` folders beside it. Never commit them: the `.gitignore` keeps game files, generated code and build output out of the repository.

### 4a. Build on Linux (cross-compile)
The Windows executable is cross-compiled with Clang and LLD against the Windows SDK, which [xwin](https://github.com/Jake-Shadle/xwin) downloads (you accept Microsoft's license when you run it). You need `clang`, `lld`, `llvm` (for `llvm-rc`), `cmake` 3.25 or newer, `ninja`, `wine` and `python3`.
```sh
xwin --accept-license splat --output ~/xwin
cmake -S . -B out/build/win -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_TOOLCHAIN_FILE=cmake/linux-to-windows.cmake -DXWIN_DIR=$HOME/xwin
cmake --build out/build/win
./run.sh                 # GE-Proton through umu-run; RUNNER=wine ./run.sh for plain Wine
```
The first build recompiles the whole game, which takes a while. `run.sh` keeps its Wine and Proton prefixes in `$XBOX_TOOLKITS` (default `~/xbox-toolkits`). The project folder's path must not contain spaces or colons.

### 4b. Build on Windows
Install [Visual Studio 2022](https://visualstudio.microsoft.com/downloads/) with **Desktop development with C++**, **C++ Clang tools for Windows** and **C++ CMake tools for Windows**, then run `build.bat`. The game is written to `out\build\release\WereRabbit.exe`, and `release.bat` packs a release zip without any game code. The Windows scripts come from the SDK's game template, and development so far has used the Linux build.

## Credits

### Built with
- [Xbox XBE Recomp](https://github.com/TGP482/XboxXBERecomp) by TGP482 (MIT): the static recompiler and the Xbox runtime this port is built on.
- [XenonRecomp](https://github.com/hedge-dev/XenonRecomp) by hedge-dev (MIT): the design for overridable functions and instruction hooks that Xbox XBE Recomp follows.
- [Zydis](https://github.com/zyantific/zydis) (MIT) for decoding x86 instructions.
- [SDL](https://github.com/libsdl-org/SDL) (zlib) for the window, input and controllers.
- [Dear ImGui](https://github.com/ocornut/imgui) (MIT) for the settings overlay.
- [toml++](https://github.com/marzer/tomlplusplus) (MIT) for the configs and settings.
- [DirectX Shader Compiler](https://github.com/microsoft/DirectXShaderCompiler) (University of Illinois/NCSA) for compiling shaders for the Vulkan renderer.
- [Vulkan-Headers](https://github.com/KhronosGroup/Vulkan-Headers) (Apache-2.0 / MIT).
- [nxdk](https://github.com/XboxDev/nxdk) for `tools/xboxkrnl.exe.def`, the Xbox kernel export names (CC0-1.0).

### References
- [xemu](https://github.com/xemu-project/xemu) (GPL-2.0) and [Cxbx-Reloaded](https://github.com/Cxbx-Reloaded/Cxbx-Reloaded) (GPL-2.0) as references for how the Xbox hardware and system libraries behave. No emulator code is used.
- [xboxrecomp](https://github.com/sp00nznet/xboxrecomp) by sp00nznet (MIT), whose disassembler was used to study the game's code.
- [Zelda 64: Recompiled](https://github.com/Zelda64Recomp/Zelda64Recomp) and [Unleashed Recompiled](https://github.com/hedge-dev/UnleashedRecomp), which showed what a recompiled port can be.

### HD texture and video tools
- [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) (BSD-3-Clause) and [Real-ESRGAN ncnn Vulkan](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan) (MIT) for upscaling textures and the menu video.
- [RIFE ncnn Vulkan](https://github.com/nihui/rife-ncnn-vulkan) (MIT) for the in-between frames of the menu video.
- [FFmpeg](https://ffmpeg.org/), [Pillow](https://python-pillow.org/) and [NumPy](https://numpy.org/).
- Redrawn signs use Alfa Slab One, Bowlby One, Oswald, Rye and UnifrakturMaguntia (SIL Open Font License) and Ultra (Apache-2.0) from [Google Fonts](https://fonts.google.com/). The fonts are not included in this repository.

### The original game
*Wallace & Gromit: The Curse of the Were-Rabbit* was developed by Frontier Developments and published by Konami in 2005, based on the film by Aardman Animations and DreamWorks Animation.

## Legal

This project is an unofficial, non-commercial fan project. It is not affiliated with, endorsed by or sponsored by Aardman Animations, DreamWorks Animation, Frontier Developments or Konami. *Wallace & Gromit*, *The Curse of the Were-Rabbit* and all related names, characters and artwork are trademarks and copyrights of their respective owners and are used here only to identify the game this project works with.

This repository contains only original source code and tools. It does not contain, and will never distribute, the game's code, assets, textures, audio, video or any file derived from them. You must own the original Xbox game and provide its files yourself. Do not ask for game files, and do not share them, generated code or texture packs made from the game in this project's issues or discussions.

The source code in this repository is released under the [GNU General Public License v3.0](LICENSE). Copyright (C) 2026 SSH-Kitty. The license covers this project's own code only and grants no rights to the game. Third-party components keep their own licenses, listed above and in `sdk/THIRD_PARTY.txt`.
