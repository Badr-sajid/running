"""Every tool answers --help: a malformed help string only fails when it runs
(tools/run_cap.py once refused a lone « % » on the VPS)."""

import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = sorted(
    p
    for p in (Path(__file__).parents[2] / "tools").glob("*.py")
    if "argparse" in p.read_text(encoding="utf-8")
)


@pytest.mark.parametrize("tool", TOOLS, ids=lambda p: p.name)
def test_the_tool_answers_help(tool: Path) -> None:
    done = subprocess.run(
        [sys.executable, str(tool), "--help"], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    assert "usage" in done.stdout
