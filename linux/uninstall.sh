#!/bin/sh
set -eu

HOME_DIR=${HOME:?HOME must be set}
rm -rf "$HOME_DIR/.local/lib/muse-launcher"
rm -f "$HOME_DIR/.local/share/applications/muse-launcher-linux.desktop"
printf 'Removed the Linux launcher application. Account metadata and Chromium profiles were kept in ~/.local/share/muse-launcher.\n'
