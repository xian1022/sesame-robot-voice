#!/usr/bin/env bash
# Build and run the host-side unit tests (run inside WSL/Linux).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
g++ -std=c++17 -Wall -Werror -I.. test_voice_control.cpp -o /tmp/test_vc
/tmp/test_vc
