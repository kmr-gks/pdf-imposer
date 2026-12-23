#!/usr/bin/env bash
set -euo pipefail

# setup-python provides the python.org universal2 build on macOS.
lipo -verify_arch x86_64 arm64 "$(python -c 'import os, sys; print(os.path.realpath(sys.executable))')"
venv="$RUNNER_TEMP/python-universal"
python -m venv "$venv"
python="$venv/bin/python"
"$python" -m pip install delocate==0.13.0

wheels="$RUNNER_TEMP/mupdf-wheels"
mupdf=$(awk '/^pymupdf==/ {print; exit}' packaging/requirements.txt)
for platform in macosx_10_15_x86_64 macosx_11_0_arm64; do
  "$python" -m pip download --only-binary=:all: --no-deps --platform "$platform" \
    --dest "$wheels" "$mupdf"
done
"$venv/bin/delocate-merge" "$wheels/"*x86_64.whl "$wheels/"*arm64.whl -w "$wheels/universal"
"$python" -m pip install "$wheels/universal/"*universal2.whl
echo "$venv/bin" >> "$GITHUB_PATH"
