"""Run every test script in this folder and report. Needs only Python (no PySide6).

    python tests/run_all.py

Each test_*.py is a plain script that asserts and prints "ALL OK" at the end."""
import glob
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
os.environ["PCG_TERMS_FILE"] = ""  # (a terms file of the user must not change what the tests expect)
failed = []
for path in sorted(glob.glob(os.path.join(here, "test_*.py"))):
    name = os.path.basename(path)
    result = subprocess.run([sys.executable, path], capture_output=True, text=True, cwd=here)
    ok = result.returncode == 0 and result.stdout.rstrip().endswith("ALL OK")
    print(f"{'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        failed.append(name)
        print(result.stdout[-2000:] + result.stderr[-3000:])
print("\nAll tests passed." if not failed else f"\nFailed: {', '.join(failed)}")
sys.exit(1 if failed else 0)
