# Wallace & Gromit: The Curse of the Were-Rabbit (original Xbox), statically recompiled

cmake_minimum_required(VERSION 3.25)
project(game VERSION 1.2.0 LANGUAGES C CXX)
add_compile_definitions(GAME_VERSION="${PROJECT_VERSION}")

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# the SDK: sdk/ here, two folders up inside the SDK's templates, a checkout beside this repository, else downloaded
if(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/sdk/cmake/XbeRecomp.cmake)
    set(SDK ${CMAKE_CURRENT_SOURCE_DIR}/sdk)
elseif(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/../../cmake/XbeRecomp.cmake)
    set(SDK ${CMAKE_CURRENT_SOURCE_DIR}/../..)
elseif(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/../XboxXBE-Recomp/cmake/XbeRecomp.cmake)
    set(SDK ${CMAKE_CURRENT_SOURCE_DIR}/../XboxXBE-Recomp)
else()
    include(FetchContent)
    # pinned to the commit sdk/ is at; our runtime changes are in patches/ and apply to exactly this one
    FetchContent_Declare(xbe_sdk GIT_REPOSITORY https://github.com/TGP482/XboxXBERecomp.git GIT_TAG 4a07436b53b8b7ce2a9b06b0f06f6f14fdf48294
        PATCH_COMMAND git apply ${CMAKE_CURRENT_SOURCE_DIR}/patches/sdk-0001-push-buffer-arrays.patch)
    FetchContent_MakeAvailable(xbe_sdk)
    set(SDK ${xbe_sdk_SOURCE_DIR})
endif()
include(${SDK}/cmake/XbeRecomp.cmake)

file(GLOB XBE_HOST_SOURCES CONFIGURE_DEPENDS src/*/*.cpp)
list(FILTER XBE_HOST_SOURCES EXCLUDE REGEX "/src/game/")

# partitions as xbe_symbols wrote them into config/game.toml
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS config/game.toml)
if(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/config/game.toml)
    file(STRINGS config/game.toml GAME_PARTITIONS REGEX "^partitions *=")
    string(REGEX MATCH "[0-9]+" GAME_PARTITIONS "${GAME_PARTITIONS}")
endif()
# no config yet: build.bat writes it with xbe_symbols, the change reconfigures
if(NOT GAME_PARTITIONS)
    set(GAME_PARTITIONS 8)
endif()

# target name = GAME_EXE in build.bat, xbe = GAME_XBE
add_xbe_image(WereRabbit default.xbe game.toml ${GAME_PARTITIONS} game)

# the build window's look (fonts, garden pictures, logos; made by tools/ui_assets.py) goes beside the executable
add_custom_command(TARGET WereRabbit POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_directory ${CMAKE_CURRENT_SOURCE_DIR}/resources/ui $<TARGET_FILE_DIR:WereRabbit>/ui
    VERBATIM)

# Linux host code gets the usual hardening; the game code library is freestanding and left as it is
if(NOT WIN32)
    target_compile_options(WereRabbit PRIVATE -fstack-protector-strong -fstack-clash-protection -fcf-protection
        -U_FORTIFY_SOURCE $<$<NOT:$<CONFIG:Debug>>:-D_FORTIFY_SOURCE=2>)
    target_link_options(WereRabbit PRIVATE -Wl,-z,relro,-z,now)
endif()

# The runtime treats WereRabbit.dll as stale (and rebuilds it on start) when it is older than the exe, so relink it
# whenever the exe changes.
set_property(TARGET WereRabbit_code APPEND PROPERTY LINK_DEPENDS $<TARGET_FILE:WereRabbit>)

# Release runtimes log Error and Report lines only; WR_VERBOSE_LOG keeps NDEBUG off for the runtime so Info and Warn
# lines (d3d notes, XBE_PERF) reach the log. Dev builds only: it also enables asserts.
option(WR_VERBOSE_LOG "runtime logs Info and Warn lines" OFF)
if(WR_VERBOSE_LOG)
    target_compile_options(WereRabbit PRIVATE -UNDEBUG)
endif()
