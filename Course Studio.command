#!/bin/sh
# Start Studio from a trusted source checkout on macOS.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH:/Library/TeX/texbin"
if ! command -v uv >/dev/null 2>&1; then
    echo "Install uv from https://docs.astral.sh/uv/ and reopen EduStudio."
    read -r answer
    exit 1
fi
echo "Preparing EduStudio. The first launch downloads Python dependencies."
uv run --locked --no-dev --extra factory --extra classroom edustudio studio --edit || {
    echo "EduStudio could not start. Check the message above. Press Return to close."
    read -r answer
    exit 1
}
