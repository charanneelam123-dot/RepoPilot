"""Verify selected paths without consulting the oracle for patch generation."""

import json
from pathlib import Path
import re
from .file_model import apply, digest, MODEL
from .repo_model import is_code


def verify(folder, proposals, execute, result, collection=False):
    for p in proposals:
        path = p["path"]
        attempt = dict(
            path=path,
            model=p["model"],
            field="repository",
            prediction=json.dumps(p["edits"]),
        )
        if p["model"] != MODEL:
            raise ValueError("Unexpected model")
        if p.get("additional"):
            parts = [dict(p, additional=[])] + [
                dict(q, model=MODEL, additional=[]) for q in p["additional"]
            ]
            paths = [q["path"] for q in parts]
            if len(set(paths)) != len(paths) or len(paths) > 5:
                raise ValueError("Invalid multi-file patch")

            def stage(i):
                if i == len(parts):
                    return execute()
                temp = dict(base=result["base"], attempts=[])
                verify(folder, [parts[i]], lambda: stage(i + 1), temp)
                a = temp["attempts"][0]
                return {k: a[k] for k in ("status", "ids", "tail") if k in a}

            outcome = stage(0)
            result["attempts"].append(
                dict(attempt, paths=paths, additional=p["additional"], **outcome)
            )
            if (
                outcome["status"] == "pass"
                and outcome["ids"] == result["control" if collection else "base"]["ids"]
            ):
                return result | dict(
                    status="collection_repaired" if collection else "verified"
                )
            continue
        if not p["edits"]:
            result["attempts"].append(
                dict(attempt, status="empty", ids=[], tail="No valid edit")
            )
            continue
        if (
            not re.fullmatch(r"[\w./-]+\.py", path)
            or ".." in path
            or not is_code(path)
            or Path(path).is_absolute()
        ):
            raise ValueError("Invalid edit path")
        file = (folder / path).resolve()
        if not file.is_relative_to(folder.resolve()):
            raise ValueError("Outside checkout")
        if (
            not file.is_file()
            or digest(file.read_text(encoding="utf8")) != p["source_hash"]
        ):
            result["attempts"].append(
                dict(
                    attempt,
                    status="unavailable",
                    ids=[],
                    tail="Module differs in reconstructed environment",
                )
            )
            continue
        saved = file.read_bytes()
        try:
            updated = apply(file.read_text(encoding="utf8"), p["edits"])
            file.write_text(updated, encoding="utf8")
            outcome = execute()
        finally:
            file.write_bytes(saved)
        result["attempts"].append(dict(attempt, **outcome))
        if (
            outcome["status"] == "pass"
            and outcome["ids"] == result["control" if collection else "base"]["ids"]
        ):
            return result | dict(
                status="collection_repaired" if collection else "verified"
            )
    return result | dict(status="collection_unresolved" if collection else "unresolved")
