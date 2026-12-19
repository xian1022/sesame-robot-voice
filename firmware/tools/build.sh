#!/usr/bin/env bash
# Compile the Sesame firmware for the Lolin S2 Mini with arduino-cli (run inside WSL/Linux).
# Arduino requires the sketch folder to share the .ino's name, so the sketch is copied
# into a correctly named temp folder first.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FW_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
SKETCH_NAME="sesame-firmware-main"
BUILD_ROOT="${SESAME_BUILD_ROOT:-/tmp/sesame-build}"
SKETCH_DIR="$BUILD_ROOT/$SKETCH_NAME"
ARDUINO_CLI="${ARDUINO_CLI:-$(command -v arduino-cli || echo "$HOME/.local/bin/arduino-cli")}"
FQBN="${FQBN:-esp32:esp32:lolin_s2_mini}"

rm -rf "$SKETCH_DIR"
mkdir -p "$SKETCH_DIR"
cp "$FW_DIR"/*.ino "$FW_DIR"/*.h "$SKETCH_DIR"/

"$ARDUINO_CLI" compile --fqbn "$FQBN" --warnings default "$SKETCH_DIR"
