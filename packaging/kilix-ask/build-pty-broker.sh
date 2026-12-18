#!/bin/sh
# kilix-os installs the broker ready-built; this only says where.
[ "${1:-}" = --print-path ] || { echo "the pane broker is installed by kilix-native" >&2; exit 2; }
echo "${KITTY_PTY_BROKER_EXECUTABLE:-/usr/lib/kilix/native/kitty-pty-broker}"
