"""Run gold example regression (pytest wrapper)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    print("Circuit Reasoning Engine - eval harness")
    print("Running: pytest tests/test_integration_examples.py -q")
    return subprocess.call(
        [sys.executable, "-m", "pytest", str(root / "tests" / "test_integration_examples.py"), "-q"],
        cwd=str(root),
    )


if __name__ == "__main__":
    raise SystemExit(main())
