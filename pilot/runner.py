import io
import subprocess
import tarfile
import uuid
import time
import threading
import shutil


def run(files):
    if not shutil.which("docker"):
        raise RuntimeError("Docker unavailable. No tests executed.")
    for path in files:
        if (
            not path.endswith(".py")
            or "\\" in path
            or ":" in path
            or any(n in ("", ".", "..") for n in path.split("/"))
        ):
            raise ValueError("Unsafe archive member")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for path, src in files.items():
            data = src.encode()
            info = tarfile.TarInfo(path)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    name = "pilot-" + uuid.uuid4().hex
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "-i",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--memory=512m",
        "--cpus=1",
        "--pids-limit=64",
        "--user=65534:65534",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=64m,mode=1777",
        "repopilot-tests:1",
    ]
    start = time.monotonic()
    proc = subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )

    def feed():
        try:
            with proc.stdin:
                proc.stdin.write(buf.getvalue())
        except BrokenPipeError:
            pass

    output = bytearray()

    truncated = False

    def read():
        nonlocal truncated
        while data := proc.stdout.read(4096):
            output.extend(data)
            if len(output) > 24000:
                truncated = True
            del output[:-24000]

    threading.Thread(target=feed, daemon=True).start()
    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        code = proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
        raise RuntimeError("Container timed out")
    reader.join(3)
    return dict(
        code=code,
        truncated=truncated,
        log=output.decode(errors="replace"),
        seconds=round(time.monotonic() - start, 2),
        image="repopilot-tests:1",
    )
