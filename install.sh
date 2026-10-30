#!/bin/sh
# Link help-next into ~/.local/bin (must be on PATH).
set -eu
here=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$HOME/.local/bin"
ln -sfn "$here/help-next" "$HOME/.local/bin/help-next"
echo "linked ~/.local/bin/help-next -> $here/help-next"
