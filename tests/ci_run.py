"""Cross-platform headless test runner (Linux / Windows / macOS CI).

    python tests/ci_run.py full overlay_proof

Builds a synthetic-only profile, installs the add-on + test driver, runs real Anki headless
(Qt offscreen) once per scenario, prints every check and exits non-zero on any failure.
"""
from __future__ import annotations

import json, os, shutil, subprocess, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
except Exception:
    pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
scenarios = sys.argv[1:] or ["full"]
work = tempfile.mkdtemp(prefix="ebr_ci_")
pristine = os.path.join(work, "pristine")
env = dict(os.environ, QT_QPA_PLATFORM="offscreen", ANKI_SOFTWAREOPENGL="1", QTWEBENGINE_DISABLE_SANDBOX="1",
           QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu --disable-gpu-compositing --no-sandbox")
subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tests", "build_synthetic_env.py"), pristine], check=True, env=env)
ignore = shutil.ignore_patterns("__pycache__", "meta.json", "user_files")
failed = 0
for sc in scenarios:
    base, out = os.path.join(work, f"base_{sc}"), os.path.join(work, f"out_{sc}")
    shutil.copytree(pristine, base)
    shutil.copytree(os.path.join(ROOT, "src", "exam_block_reviewer"), os.path.join(base, "addons21", "exam_block_reviewer"), ignore=ignore)
    shutil.copytree(os.path.join(ROOT, "tests", "driver_addon"), os.path.join(base, "addons21", "zz_ebr_driver"), ignore=ignore)
    os.makedirs(out)
    e = dict(env, EBR_DRIVER_OUT=out, EBR_DRIVER_SCENARIO=sc)
    try:
        p = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tests", "run_anki.py"), base, "Test"], env=e,
                           cwd=os.path.join(ROOT, "tests"), timeout=1800, capture_output=True, text=True, errors="replace")
        log = p.stdout + p.stderr
    except subprocess.TimeoutExpired as ex:
        log = f"TIMEOUT {ex}"
    res_path = os.path.join(out, "results.json")
    if not os.path.exists(res_path):
        print(f"== {sc}: NO RESULTS\n" + log[-4000:])
        failed += 1
        continue
    res = json.load(open(res_path, encoding="utf-8"))
    bad = [c for c in res["checks"] if not c["ok"]]
    sk = [c for c in res["checks"] if c.get("skipped")]
    print(f"== {sc}: {len(res['checks']) - len(bad) - len(sk)}/{len(res['checks']) - len(sk)} passed, {len(sk)} skipped, {len(res.get('errors', []))} errors")
    for c in res["checks"]:
        tag = "SKIP " if c.get("skipped") else ("PASS " if c["ok"] else "FAIL ")
        print(tag + c["name"] + (f" — {c['detail'][:160]}" if not c["ok"] or c.get("skipped") else ""))
    for err in res.get("errors", []):
        print("ERROR", err[-1500:])
    shutil.copy(res_path, os.path.join(os.environ.get("EBR_CI_ARTIFACTS", work), f"results_{sc}.json"))
    failed += bool(bad or res.get("errors"))
sys.exit(1 if failed else 0)
