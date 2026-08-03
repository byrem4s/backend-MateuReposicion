"""Ejecuta la suite completa del backend."""

import subprocess
import sys


result = subprocess.run(
    [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "tests",
    ]
)

raise SystemExit(result.returncode)
