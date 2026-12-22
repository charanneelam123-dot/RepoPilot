"""Exercise the actual container entry point using a temporary synthetic suite."""
import subprocess
import sys

import pytest

from bench.history import BOOT


@pytest.mark.parametrize(
    "helper,body,expected",
    [
        ("return 1", "pass", 0),
        ("raise ValueError()", "pass", 4),
        ("raise ValueError()", "assert False", 1),
    ],
)
def test_explicit_helper_is_required_but_not_scored(tmp_path, helper, body, expected):
    source = tmp_path / "src"
    source.mkdir()
    (source / "test_sample.py").write_text(
        "import unittest\nclass TestSample(unittest.TestCase):\n"
        f"    def _helper(self): {helper}\n"
        f"    def test_normal(self): {body}\n"
    )
    script = BOOT.replace("'/src'", repr(str(source))).replace(
        "'/tmp/work'", repr(str(tmp_path / "work"))
    )
    prefix = "test_sample.py::TestSample::"
    proc = subprocess.run(
        [sys.executable, "-c", script, prefix + "_helper", prefix + "test_normal"],
        capture_output=True, text=True,
    )
    assert proc.returncode == expected, proc.stderr + proc.stdout
    state = "FAILED" if expected == 1 else "PASSED"
    assert f"test_normal {state}" in proc.stdout
    assert "_helper PASSED" not in proc.stdout
