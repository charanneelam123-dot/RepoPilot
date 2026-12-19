"""Compile archived pandas extensions without executing repository code on the host."""

from pathlib import Path
import subprocess
import tarfile
import shutil
import uuid

BUILD = """set -eu
cp -r /src/. /tmp/project
cd /tmp/project
python setup.py build_ext --inplace -j 2 >&2
find pandas -type f -name '*.so' -print0 | tar -c --null -T -
"""


def compile_extensions(folder):
    bundle = folder.parent / "native.tar"
    name = "build-" + uuid.uuid4().hex
    try:
        with bundle.open("wb") as stream:
            result = subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--name",
                    name,
                    "--network=none",
                    "--read-only",
                    "--cap-drop=ALL",
                    "--security-opt=no-new-privileges",
                    "--pids-limit=128",
                    "--memory=5g",
                    "--cpus=3",
                    "--user=65534:65534",
                    "--tmpfs=/tmp:rw,nosuid,size=2g,mode=1777",
                    "-v",
                    str(folder.resolve()) + ":/src:ro",
                    "-e",
                    "HOME=/tmp",
                    "-e",
                    "CFLAGS=-O0 -g0",
                    "-e",
                    "CXXFLAGS=-O0 -g0",
                    "-e",
                    "SETUPTOOLS_USE_DISTUTILS=stdlib",
                    "history",
                    "sh",
                    "-c",
                    BUILD,
                ],
                stdout=stream,
                stderr=subprocess.PIPE,
                timeout=540,
            )
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        raise RuntimeError("Native build timeout")
    if result.returncode:
        log = result.stderr.decode(errors="replace")
        errors = [line for line in log.splitlines() if "error:" in line.lower()]
        raise RuntimeError(" ".join(errors)[:345] or log[-345:])
    count = 0
    with tarfile.open(bundle) as tar:
        for entry in tar:
            path = Path(entry.name)
            if (
                not entry.isfile()
                or path.suffix != ".so"
                or path.parts[0] != "pandas"
                or ".." in path.parts
            ):
                raise ValueError("Unexpected build artifact")
            dest = folder / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(entry) as inp, dest.open("wb") as out:
                shutil.copyfileobj(inp, out)
            count += 1
    if not count:
        raise RuntimeError("No compiled extensions")
