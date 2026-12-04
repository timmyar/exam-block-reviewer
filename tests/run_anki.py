"""Launch Anki against an isolated base folder, alongside any running Anki.

    python -I run_anki.py BASE_DIR [PROFILE]

Anki's single-instance key is overridden so this copy never talks to (or raises)
the user's running Anki, and it only ever touches BASE_DIR.
"""

import os
import sys

if sys.executable.startswith("/Applications/Anki.app/"):  # the app's bundled Python; CI/venvs use their own aqt
    sys.path.insert(0, "/Applications/Anki.app/Contents/Resources/app_packages")
base = sys.argv[1]
profile = sys.argv[2] if len(sys.argv) > 2 else "Test"

import aqt  # noqa: E402

aqt.AnkiApp.KEY = os.environ.get("EBR_INSTANCE_KEY") or "anki-ebr-isolated-test"  # separate keys let test runs coexist
sys.argv = ["anki", "-b", base, "-p", profile]
aqt.run()
