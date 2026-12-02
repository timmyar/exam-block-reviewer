#!/bin/bash
# Usage: tests/run_test.sh BASE_DIR OUT_DIR [scenario]
# Installs the add-on + test driver into a disposable BASE_DIR and runs Anki headless.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="$1"; OUT="$2"; SCEN="${3:-full}"
PY="${ANKI_PY:-/Applications/Anki.app/Contents/Frameworks/Python.framework/Versions/3.13/bin/python3.13}"
mkdir -p "$BASE/addons21/exam_block_reviewer" "$BASE/addons21/zz_ebr_driver" "$OUT"
rsync -a --delete --exclude __pycache__ --exclude meta.json --exclude user_files "$ROOT/src/exam_block_reviewer/" "$BASE/addons21/exam_block_reviewer/"
rsync -a --delete --exclude __pycache__ "$ROOT/tests/driver_addon/" "$BASE/addons21/zz_ebr_driver/"
export EBR_DRIVER_OUT="$OUT" EBR_DRIVER_SCENARIO="$SCEN"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu --disable-gpu-compositing" ANKI_SOFTWAREOPENGL=1
cd "$ROOT/tests"
"$PY" -I "$ROOT/tests/run_anki.py" "$BASE" Test 2>&1 | grep -vE "GPUInfo|shared_image|skia_output|shared_context_state|Failed to make current|command_buffer" | tail -${TAIL:-80}
