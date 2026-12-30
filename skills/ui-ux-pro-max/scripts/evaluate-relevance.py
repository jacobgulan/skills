#!/usr/bin/env python3
"""Run the unmodified upstream evaluator against a temporary upstream-layout copy of this skill."""

import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_TMP = tempfile.TemporaryDirectory()  # kept alive for the life of the process
atexit.register(_TMP.cleanup)
_ROOT = Path(_TMP.name).resolve()
_PRISTINE = _ROOT / "scripts/evaluate-relevance.py"


def _skip(directory, names):
    return [name for name in names
            if name == "__pycache__" or os.path.islink(os.path.join(directory, name))]


for _name in ("data", "scripts"):
    shutil.copytree(_HERE.parent / _name, _ROOT / "src/ui-ux-pro-max" / _name, ignore=_skip)
_PRISTINE.parent.mkdir()
shutil.copyfile(_HERE / "upstream/evaluate-relevance.py", _PRISTINE)
shutil.copyfile(_HERE / "relevance_metrics.py", _ROOT / "scripts/relevance_metrics.py")

if __name__ == "__main__":
    sys.exit(subprocess.run([sys.executable, str(_PRISTINE), *sys.argv[1:]]).returncode)

# Imported: run the pristine source in this module's globals so callers can
# read and override ROOT, RUNTIME_DIR, DATA_DIR, ... exactly as upstream.
_sys_path = sys.path[:]
__file__ = str(_PRISTINE)
try:
    exec(compile(_PRISTINE.read_bytes(), __file__, "exec"), globals())
finally:
    sys.path[:] = _sys_path
# If core was already imported from the installed skill, its DATA_DIR is not under ROOT.
DATA_DIR = RUNTIME_DIR.parent / "data"  # noqa: F821
