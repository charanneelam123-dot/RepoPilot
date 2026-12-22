"""Exercise the actual container entry point using a temporary synthetic suite."""
import subprocess
import sys

import pytest

from bench.history import BOOT


@pytest.mark.parametrize("helper,expected", [("return 1", 0), ("raise ValueError()", 4)])
def test_explicit_helper_is_required_but_not_scored(tmp_path, helper, expected):
    source = tmp_path / "src"
    source.mkdir()
    (source / "test_sample.py").write_text(
        "import unittest\nclass TestSample(unittest.TestCase):\n"
        f"    def _helper(self): {helper}\n"
        "    def test_normal(self): pass\n"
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
    assert ("test_normal PASSED" in proc.stdout) == (expected == 0)
    assert "_helper PASSED" not in proc.stdout
