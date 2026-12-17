#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export DEVKITPRO="${DEVKITPRO:-$PWD/.toolchain/opt/devkitpro}"
if [[ ! -f "$DEVKITPRO/libnx/lib/libnx.a" ]]; then python3 scripts/bootstrap-toolchain.py; fi
python3 scripts/bootstrap-deps.py
JOBS="${JOBS:-$(nproc)}"
mkdir -p build
make -j"${JOBS}" all 2>&1 | tee build/cross-build.log
make host-test 2>&1 | tee build/host-tests.log
python3 scripts/package.py
