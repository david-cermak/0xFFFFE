#!/usr/bin/env bash
#
# Build the host x86_64 example.
#
# -O0 keeps the symbolic loops easy to read.  -no-pie gives the binary stable
# addresses and makes the symbol-based addresses in solution.py simple.
#
set -euo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cc="${CC:-cc}"
out="$here/build/loop_parser"

mkdir -p "$here/build"

"$cc" \
    -std=c11 \
    -O0 \
    -g \
    -Wall \
    -Wextra \
    -fno-inline \
    -fno-stack-protector \
    -fno-builtin \
    -fno-pie \
    -no-pie \
    "$here/main.c" \
    "$here/crash.c" \
    -o "$out"

cat <<EOF

Built: $out
Run:   python3 solution.py
EOF
