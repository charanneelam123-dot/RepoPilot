"""Recreate the public tables and Docker probes from the saved predictions."""

import subprocess
import sys
from pathlib import Path
from .run import REV


def main():
    root = Path("reports/data")
    if not root.exists():
        subprocess.run(
            [
                "git",
                "clone",
                "--no-checkout",
                "https://github.com/soarsmu/BugsInPy.git",
                str(root),
            ],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(root), "checkout", "--detach", REV], check=True
        )
    expected = Path("bench/manifest.json").read_text()
    for stage in (
        "archive",
        "context",
        "score",
        "behavior",
        "comparison",
        "scale",
        "interactive",
        "strong",
        "controls",
        "spotcheck",
    ):
        subprocess.run([sys.executable, "-m", "bench." + stage, str(root)], check=True)
        if stage == "archive" and Path("bench/manifest.json").read_text() != expected:
            Path("bench/manifest.json").write_text(expected)
            raise ValueError("Archive hashes differ from the recorded study")


if __name__ == "__main__":
    main()
