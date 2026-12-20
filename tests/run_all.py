#
#  run_all.py
#  Copyright (C) John Fetkovich 2026
#
#  This file is part of Plate Curve Grapher.
#
#  Plate Curve Grapher is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  Plate Curve Grapher is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with Plate Curve Grapher. If not, see <http://www.gnu.org/licenses/>.
#

"""Run every test script in this folder and report. Needs only Python (no PySide6).

    python tests/run_all.py

Each test_*.py is a plain script that asserts and prints "ALL OK" at the end."""
import glob
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
TIMEOUT_S = 60  # RI#41: a script that runs longer is stopped and counted as failed (each takes under a second now)
os.environ["PCG_TERMS_FILE"] = ""  # (a terms file of the user must not change what the tests expect)
failed = []
for path in sorted(glob.glob(os.path.join(here, "test_*.py"))):
    name = os.path.basename(path)
    try:
        result = subprocess.run([sys.executable, path], capture_output=True, text=True, cwd=here, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired as exc:  # RI#41: a script that hangs (waiting for input, a loop) fails
        print(f"FAIL {name} (stopped after {TIMEOUT_S} s)")
        failed.append(name)
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        print(stdout[-2000:])
        continue
    ok = result.returncode == 0 and result.stdout.rstrip().endswith("ALL OK")
    print(f"{'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        failed.append(name)
        print(result.stdout[-2000:] + result.stderr[-3000:])
print("\nAll tests passed." if not failed else f"\nFailed: {', '.join(failed)}")
sys.exit(1 if failed else 0)
