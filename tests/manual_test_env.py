"""Open an isolated Anki (synthetic cards only) with the built package installed, for manual testing.

    python tests/manual_test_env.py [--no-launch]

* Uses a fresh folder under your temp directory. It never touches your normal Anki profile or add-ons.
* Runs alongside a normal Anki (separate single-instance key).
* Run with an Python that has `aqt[qt]==26.9.5` installed (pip), or Anki's bundled Python on macOS:
  /Applications/Anki.app/Contents/Frameworks/Python.framework/Versions/3.13/bin/python3.13
"""
import glob, os, subprocess, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pkgs = sorted(glob.glob(os.path.join(ROOT, "dist", "exam_block_reviewer-*.ankiaddon")))
if not pkgs:
    sys.exit("Build first: python3 tools/build.py --verify")
base = os.path.join(tempfile.mkdtemp(prefix="ebr_manual_"), "base")
subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tests", "build_synthetic_env.py"), base], check=True)
target = os.path.join(base, "addons21", "exam_block_reviewer")
with zipfile.ZipFile(pkgs[-1]) as z:
    z.extractall(target)            # same files Anki's installer would place
print(f"Isolated test profile: {base}\nPackage: {os.path.basename(pkgs[-1])}")
print("In the window: Study 'Synthetic Demo', toggle Tools > Exam Block mode, then review as usual (see docs/USER_GUIDE.md).")
if "--no-launch" not in sys.argv:
    subprocess.Popen([sys.executable, "-I", os.path.join(ROOT, "tests", "run_anki.py"), base, "Test"], cwd=os.path.join(ROOT, "tests"))
