#!/bin/sh
# Dev run of the Windows build. RUNNER=proton (default) uses GE-Proton through umu-run, RUNNER=wine plain Wine.
# Each runner has its own prefix with crash dialogs off. Each run's output is kept in out/runs/<time>.log
cd "$(dirname "$0")/out/build/win" || exit 1
[ -e assets ] || ln -s ../../../assets assets
mkdir -p ../../runs
log="../../runs/$(date +%Y%m%d-%H%M%S).log"
TOOLS="${XBOX_TOOLKITS:-$HOME/xbox-toolkits}"  # holds wineprefix/ and protonprefix/
export XBE_CAPTURE_DIR="${XBE_CAPTURE_DIR:-captures}"  # F3 saves the next frame there
# the exit code goes into the log: through tee, the shell only sees tee's
run() { "$@" 2>&1; echo "exit code $?"; }
case "${RUNNER:-proton}" in
wine)
    export WINEPREFIX="${WINEPREFIX:-$TOOLS/wineprefix}" WINEDEBUG="${WINEDEBUG:--all}"
    run wine WereRabbit.exe "$@" | tee "$log" ;;
proton)
    export WINEPREFIX="${WINEPREFIX:-$TOOLS/protonprefix}" GAMEID=umu-0 \
        PROTONPATH="${PROTONPATH:-$HOME/.steam/steam/compatibilitytools.d/GE-Proton11-17-x86_64}"
    run umu-run WereRabbit.exe "$@" | tee "$log" ;;
*) echo "RUNNER must be proton or wine" >&2; exit 1 ;;
esac
