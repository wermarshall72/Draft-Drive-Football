#!/bin/sh
# Starts the game: double-click this in Finder, or run ./play.command
# uv sets up Python and pygame by itself the first time.
cd "$(dirname "$0")" || exit 1
command -v uv >/dev/null || { echo "Install uv first: brew install uv"; exit 1; }
uv sync --quiet --frozen --inexact --no-install-project || exit 1
exec .venv/bin/python -m src.desktop "$@"
