#!/usr/bin/env bash
#
# Build the ESP32-C3 example firmware with ESP-IDF.
#
# The IDF path defaults to <repo>/idf (the symlink used in this checkout), but
# can be overridden:
#
#   IDF_PATH=/opt/esp-idf ./build.sh
#
set -euo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$here/../.." && pwd)"

if [[ -z "${IDF_PATH:-}" ]]; then
    IDF_PATH="$repo_root/idf"
fi

if [[ ! -f "$IDF_PATH/export.sh" ]]; then
    cat >&2 <<EOF
error: ESP-IDF not found at '$IDF_PATH'

Set IDF_PATH to your ESP-IDF checkout and retry, for example:

    IDF_PATH=/opt/esp-idf ./build.sh
EOF
    exit 1
fi

# shellcheck disable=SC1091
. "$IDF_PATH/export.sh"

cd "$here"
idf.py set-target esp32c3
idf.py build

cat <<EOF

Built: $here/build/esp32c3_symex.elf
Run:   python solution.py
EOF
