#!/usr/bin/env bash
# Build one xiaozhi board variant inside WSL/Linux.
# Usage: bash scripts/sesame/build.sh <board-dir> [variant-name]
#   bash scripts/sesame/build.sh sesame-voice
#   bash scripts/sesame/build.sh bread-compact-wifi
#
# sesame-voice is built with plain idf.py: scripts/build.py always injects its own
# WakeNet wake-word options, which would replace the MultiNet custom wake word
# this board needs. Its options live in main/boards/sesame-voice/sdkconfig.defaults.
#
# The S2 address comes from SESAME_HOST (default sesame-robot.local), because the
# sdkconfig is regenerated on every sesame-voice build; menuconfig edits do not last:
#   SESAME_HOST=192.168.1.50 bash scripts/sesame/build.sh sesame-voice
#
# ESP-IDF cannot build from a path containing spaces (this project lives under
# "F:\sesame robot"), so the sources are mirrored to $SESAME_BUILD_DIR
# (default ~/sesame-xiaozhi-build) and built there. Output: $SESAME_BUILD_DIR/build/.
set -euo pipefail

BOARD="${1:?board directory name required}"
VARIANT="${2:-$BOARD}"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BUILD_DIR="${SESAME_BUILD_DIR:-$HOME/sesame-xiaozhi-build}"
IDF_PATH="${IDF_PATH:-$HOME/esp/esp-idf}"

case "$BUILD_DIR" in
    *" "*) echo "SESAME_BUILD_DIR must not contain spaces: $BUILD_DIR" >&2; exit 1 ;;
esac

mkdir -p "$BUILD_DIR"
# Keep build/, managed_components/ and sdkconfig in the mirror for incremental builds.
rsync -a --delete \
    --exclude '/build/' --exclude '/managed_components/' \
    --exclude '/sdkconfig' --exclude '/sdkconfig.old' --exclude '/dependencies.lock' \
    "$SRC_DIR/" "$BUILD_DIR/"
echo "Building in $BUILD_DIR"

# shellcheck disable=SC1091
. "$IDF_PATH/export.sh" >/dev/null
cd "$BUILD_DIR"

if [ "$BOARD" = "sesame-voice" ]; then
    SESAME_HOST="${SESAME_HOST:-sesame-robot.local}"
    # Outside build/: "idf.py set-target" wipes the build directory.
    HOST_DEFAULTS="$(mktemp --suffix=.defaults "${TMPDIR:-/tmp}/sesame-host.XXXXXX")"
    trap 'rm -f "$HOST_DEFAULTS"' EXIT
    printf 'CONFIG_SESAME_HOST="%s"\n' "$SESAME_HOST" > "$HOST_DEFAULTS"
    echo "Sesame S2 host: $SESAME_HOST"
    rm -f sdkconfig
    idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.esp32s3;main/boards/sesame-voice/sdkconfig.defaults;$HOST_DEFAULTS" \
        set-target esp32s3 build
else
    python scripts/build.py "$BOARD" --name "$VARIANT"
fi
echo "Firmware: $BUILD_DIR/build/xiaozhi.bin"
