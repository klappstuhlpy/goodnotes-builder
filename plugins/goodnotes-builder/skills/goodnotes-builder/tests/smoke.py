#!/usr/bin/env python3
"""Smoke test: builds every example spec and checks the structural self-test passes.
Does NOT test the GoodNotes import - that has to be done in the app."""
import glob, os, subprocess, sys, tempfile

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
with tempfile.TemporaryDirectory() as tmp:
    for spec in sorted(glob.glob(os.path.join(root, "examples", "*.json"))):
        out = os.path.join(tmp, os.path.basename(spec).replace(".json", ".goodnotes"))
        r = subprocess.run([sys.executable, os.path.join(root, "scripts", "gn_spec.py"), spec, out],
                           capture_output=True, text=True)
        good = r.returncode == 0 and "Selbsttest: OK" in r.stdout and os.path.getsize(out) > 0
        print(("OK   " if good else "FAIL ") + os.path.basename(spec))
        if not good: print(r.stdout, r.stderr); ok = False
sys.exit(0 if ok else 1)
