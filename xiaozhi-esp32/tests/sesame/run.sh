#!/usr/bin/env bash
# Build and run the sesame-voice host unit tests (run inside WSL/Linux).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
BOARD_DIR=../../main/boards/sesame-voice
g++ -std=c++17 -Wall -Werror -I"$BOARD_DIR" test_sesame_protocol.cc "$BOARD_DIR/sesame_protocol.cc" -o /tmp/tsp
/tmp/tsp
