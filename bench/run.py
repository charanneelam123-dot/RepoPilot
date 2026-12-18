"""Evaluate localized repair on one contiguous BugsInPy hunk per case."""

import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path
import httpx

REV = "11c5f1eea954a42132cfd06bf257766a7963e0fd"
MODELS = ("qwen2.5-coder:3b", "llama3.2")


def cases(root):
    if (
        subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
        != REV
    ):
        raise ValueError("Unexpected BugsInPy revision")
    for p in sorted(
        root.glob("projects/*/bugs/*/bug_patch.txt"),
        key=lambda p: hashlib.sha256(p.relative_to(root).as_posix().encode()).digest(),
    ):
        lines = p.read_text(encoding="utf8", errors="replace").splitlines()
        if sum(x.startswith("@@ ") for x in lines) != 1:
            continue
        h = next(i for i, x in enumerate(lines) if x.startswith("@@ "))
        fname = next((x[6:] for x in lines[:h] if x.startswith("--- a/")), "")
        if not fname.endswith(".py"):
            continue
        rows = lines[h + 1 :]
        indices = [i for i, row in enumerate(rows) if row.startswith(("+", "-"))]
        if not indices or indices != list(range(min(indices), max(indices) + 1)):
            continue
        old = "\n".join(row[1:] for row in rows if row.startswith("-"))
        new = "\n".join(row[1:] for row in rows if row.startswith("+"))
        if not old.strip() or not new.strip() or old == new:
            continue
        pre = "\n".join(row[1:] for row in rows[: min(indices)] if row.startswith(" "))
        post = "\n".join(
            row[1:] for row in rows[max(indices) + 1 :] if row.startswith(" ")
        )
        meta = (p.parent / "bug.info").read_text()
        project = p.parents[2]
        url = (project / "project.info").read_text().split('"')[1].removesuffix(".git")

        def get(k):
            return re.search(k + r'\s*=\s*"([^"]+)"', meta)[1]

        blob = next(
            row.split()[1].split("..")[0] for row in lines if row.startswith("index ")
        )
        line = int(re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", lines[h])[1]) + min(indices)
        yield dict(
            blob=blob,
            line=line,
            case=project.name + "/" + p.parent.name,
            file=fname,
            old=old,
            new=new,
            pre=pre,
            post=post,
            repo=url,
            base=get("buggy_commit_id"),
            fix=get("fixed_commit_id"),
            test=get("test_file"),
        )


def predict(client, m, item):
    prompt = (
        "Fix a Python bug. Replace just the lines between <bug> tags. Return only JSON with a string field replacement containing the corrected Python lines. No explanations, tags or surrounding lines. Keep indentation.\n"
        + item["file"]
        + "\n"
        + item["pre"]
        + "\n<bug>\n"
        + item["old"]
        + "\n</bug>\n"
        + item["post"]
    )
    start = time.perf_counter()
    obj = (
        client.post(
            "/api/generate",
            json=dict(
                model=m,
                stream=False,
                prompt=prompt,
                format={
                    "type": "object",
                    "properties": {"replacement": {"type": "string"}},
                    "required": ["replacement"],
                },
                options=dict(num_ctx=2048, num_predict=96, temperature=0, seed=42),
            ),
        )
        .raise_for_status()
        .json()
    )
    try:
        pred = json.loads(obj["response"])["replacement"]
    except (ValueError, KeyError):
        pred = ""
    return dict(
        model=m,
        prediction=pred,
        seconds=round(time.perf_counter() - start, 3),
        input_tokens=obj.get("prompt_eval_count"),
        output_tokens=obj.get("eval_count"),
        reason=obj.get("done_reason"),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--out", type=Path, default=Path("bench/results.jsonl"))
    args = ap.parse_args()
    items = list(cases(args.root))[:105]
    print("cases", len(items), flush=True)
    assert len(items) == 105
    done = (
        {
            (r["case"], r["model"])
            for r in map(json.loads, args.out.read_text(encoding="utf8").splitlines())
        }
        if args.out.exists()
        else set()
    )
    with httpx.Client(
        base_url="http://127.0.0.1:11434", trust_env=False, timeout=200
    ) as client:
        tags = {
            t["name"].removesuffix(":latest"): t["digest"]
            for t in client.get("/api/tags").raise_for_status().json()["models"]
        }
        for m in MODELS:
            for i, item in enumerate(items):
                if (item["case"], m) in done:
                    continue
                pred = predict(client, m, item)
                row = dict(
                    case=item["case"],
                    model_digest=tags[m],
                    **pred,
                    exact=pred["prediction"].strip() == item["new"].strip(),
                    source=item["repo"] + "/commit/" + item["fix"],
                )
                with args.out.open("a", encoding="utf8") as out:
                    print(json.dumps(row), file=out)
                if i % 10 == 0:
                    print(m, i, row["seconds"], flush=True)


if __name__ == "__main__":
    main()
