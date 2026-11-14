#!/usr/bin/env bash
# host/ps5/nup_romfs.c built for the PC (with AddressSanitizer): paths with repeated slashes find the same files as the
# paths without them (the game's dubbed lines are asked for as Voice/Resource//Stream/...). Needs the PC's libzstd.
#   ps5/tests/nup_romfs_slashes_check.sh <your game.nup>
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
nup=$1
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
clang -O1 -g -fsanitize=address,undefined -I "$root/host/ps5" "$root/host/ps5/nup_romfs.c" \
    "$root/ps5/tests/nup_romfs_slashes_check.c" -lzstd -lpthread -o "$out/check"
"$out/check" "$nup"
