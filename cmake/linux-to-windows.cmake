# Cross-compile the Windows build on Linux with clang + lld and the Windows SDK/CRT from xwin.
#   cmake -S . -B out/build/win -G Ninja -DCMAKE_BUILD_TYPE=Release \
#         -DCMAKE_TOOLCHAIN_FILE=cmake/linux-to-windows.cmake -DXWIN_DIR=/path/to/xwin
# Build-time tools (xbe_recomp) are Windows exes too and run through Wine.
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR AMD64)

if(NOT XWIN_DIR)
    set(XWIN_DIR $ENV{XWIN_DIR})
endif()
if(NOT EXISTS "${XWIN_DIR}/crt/include")
    message(FATAL_ERROR "Set XWIN_DIR to the folder 'xwin splat --output' wrote")
endif()
set(XWIN_DIR "${XWIN_DIR}" CACHE PATH "xwin splat output")
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES XWIN_DIR)
# xwin ships only the release CRT (msvcrt, not msvcrtd): no Debug builds
set(CMAKE_TRY_COMPILE_CONFIGURATION Release)

# The SDK copies ${dir of CMAKE_CXX_COMPILER}/clang.exe and lld-link.exe, so point the compiler at a folder that has
# those names as links to the host LLVM.
set(_shim ${CMAKE_CURRENT_LIST_DIR}/../out/llvm-shim)
file(MAKE_DIRECTORY ${_shim})
foreach(pair "clang;clang" "clang++;clang++" "clang.exe;clang" "lld-link;lld-link" "lld-link.exe;lld-link")
    list(GET pair 0 name)
    list(GET pair 1 tool)
    find_program(_real_${tool} ${tool} REQUIRED)
    if(NOT EXISTS ${_shim}/${name})
        file(CREATE_LINK ${_real_${tool}} ${_shim}/${name} SYMBOLIC)
    endif()
endforeach()

set(CMAKE_C_COMPILER ${_shim}/clang)
set(CMAKE_CXX_COMPILER ${_shim}/clang++)
set(CMAKE_C_COMPILER_TARGET x86_64-pc-windows-msvc)
set(CMAKE_CXX_COMPILER_TARGET x86_64-pc-windows-msvc)
find_program(CMAKE_RC_COMPILER llvm-rc REQUIRED)
find_program(CMAKE_AR llvm-ar REQUIRED)  # GNU-style clang driver: CMake calls ar qc
find_program(CMAKE_MT llvm-mt REQUIRED)
set(CMAKE_LINKER_TYPE LLD)

# -idirafter: clang's own intrinsic headers must win over MSVC's
set(_inc "-idirafter ${XWIN_DIR}/crt/include -idirafter ${XWIN_DIR}/sdk/include/ucrt -idirafter ${XWIN_DIR}/sdk/include/um -idirafter ${XWIN_DIR}/sdk/include/shared -idirafter ${XWIN_DIR}/sdk/include/winrt")
set(CMAKE_C_FLAGS_INIT "-march=x86-64-v2 ${_inc}")
set(CMAKE_CXX_FLAGS_INIT "-march=x86-64-v2 ${_inc}")
set(_lib "-fuse-ld=lld -L${XWIN_DIR}/crt/lib/x86_64 -L${XWIN_DIR}/sdk/lib/um/x86_64 -L${XWIN_DIR}/sdk/lib/ucrt/x86_64")
set(CMAKE_EXE_LINKER_FLAGS_INIT "${_lib}")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "${_lib}")
set(CMAKE_MODULE_LINKER_FLAGS_INIT "${_lib}")

find_program(_wine wine REQUIRED)
set(CMAKE_CROSSCOMPILING_EMULATOR ${_wine})

set(CMAKE_FIND_ROOT_PATH ${XWIN_DIR})
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
