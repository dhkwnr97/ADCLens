"""Run with the isolated workflow interpreter."""

import json
import subprocess
import sys
from pathlib import Path


def test_local_artifacts(tmp_path):
    command = [sys.executable, str(Path(__file__).with_name("pipeline.py")), str(tmp_path)]
    subprocess.run(command, check=True)
    report = tmp_path / "validated.json"
    metrics = json.loads(report.read_text())
    assert metrics["potency"] == 2 and metrics["dar"] == 0.85
    before = report.stat().st_mtime_ns
    subprocess.run(command, check=True)
    assert report.stat().st_mtime_ns == before
