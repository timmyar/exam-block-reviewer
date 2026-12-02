#!/bin/bash
# On-screen (real window, GPU, Retina) run in a disposable BASE_DIR.
# Usage: tests/run_onscreen.sh BASE_DIR OUT_DIR SCENARIO [--with-addon]
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="$1"; OUT="$2"; SCEN="$3"
PY="${ANKI_PY:-/Applications/Anki.app/Contents/Frameworks/Python.framework/Versions/3.13/bin/python3.13}"
mkdir -p "$BASE/addons21/zz_ebr_driver" "$OUT"
rsync -a --delete --exclude __pycache__ "$ROOT/tests/driver_addon/" "$BASE/addons21/zz_ebr_driver/"
if [ "$4" = "--with-addon" ]; then mkdir -p "$BASE/addons21/exam_block_reviewer"; rsync -a --exclude __pycache__ --exclude meta.json --exclude user_files "$ROOT/src/exam_block_reviewer/" "$BASE/addons21/exam_block_reviewer/"; fi
export EBR_DRIVER_OUT="$OUT" EBR_DRIVER_SCENARIO="$SCEN" EBR_PACKAGE="${EBR_PACKAGE:-}"
unset QT_QPA_PLATFORM QTWEBENGINE_CHROMIUM_FLAGS ANKI_SOFTWAREOPENGL
cd "$ROOT/tests"
"$PY" -I -u "$ROOT/tests/run_anki.py" "$BASE" Test > "$OUT/anki.log" 2>&1 || true
grep -E "^PASS|^FAIL|done:|Traceback|install result|deck keys" "$OUT/anki.log"
