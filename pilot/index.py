"""Repository navigation. No repository module is imported."""

import ast
import math
import os
import re
from pathlib import PurePosixPath
import httpx


def tokens(text):
    return set(
        re.findall(r"[a-z0-9]{3,}", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower())
    )


def symbols(files):
    modules = {p[:-3].replace("/", "."): p for p in files}
    edges, definitions = {}, {}
    for k, text in files.items():
        callers = set()
        defs = []
        try:
            root = ast.parse(text)
        except (RecursionError, ValueError, SyntaxError):
            continue
        for node in ast.walk(root):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs.append([node.name, node.lineno, node.end_lineno])
            if isinstance(node, ast.Import):
                callers.update(x.name for x in node.names)
            if isinstance(node, ast.ImportFrom):
                parts = k[:-3].split("/")[: -node.level] if node.level else []
                module = ".".join(parts + ([node.module] if node.module else []))
                if module:
                    callers.add(module)
                callers.update(
                    ".".join(filter(None, [module, x.name])) for x in node.names
                )
        definitions[k] = defs
        edges[k] = sorted(
            {
                modules[key]
                for dep in callers
                for key in (dep, "src." + dep, dep + ".__init__")
                if key in modules and modules[key] != k
            }
        )
    return definitions, edges


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True)) / max(
        1e-12, math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    )


def semantic(texts):
    with httpx.Client(
        base_url="http://127.0.0.1:11434", trust_env=False, timeout=90
    ) as client:
        return (
            client.post(
                "/api/embed", json={"model": "nomic-embed-text", "input": texts}
            )
            .raise_for_status()
            .json()["embeddings"]
        )


def search(files, query, prior=(), embed=None):
    definitions, edges = symbols(files)
    terms = tokens(query)
    scores = {}
    excerpts = {}
    for path, defs in definitions.items():
        lines = files[path].splitlines()
        focus = max(
            defs,
            key=lambda d: len(tokens(d[0]) & terms) * 6
            + len(tokens("\n".join(lines[d[1] - 1 : min(d[2], d[1] + 35)])) & terms),
            default=["", 1, len(lines)],
        )
        excerpt = "\n".join(lines[max(0, focus[1] - 4) : focus[2] + 2])[:2500]
        excerpts[path] = excerpt
        scores[path] = (
            10 * (path in query)
            + 4 * len(tokens(PurePosixPath(path).stem) & terms)
            + 2 * len(tokens(excerpt) & terms)
            + len(tokens(files[path]) & terms)
            + 2 * (path in prior)
        )
    mode = "lexical + imports"
    shortlist = sorted(scores, key=scores.get, reverse=True)[:24]
    if shortlist and (embed or os.getenv("REPOPILOT_EMBED") == "1"):
        try:
            vecs = (embed or semantic)(
                ["search_query: " + query[:1600]]
                + [
                    "search_document: " + k + "\n" + excerpts[k][:900]
                    for k in shortlist
                ]
            )
            for k, v in zip(shortlist, vecs[1:], strict=True):
                scores[k] += 15 * cosine(vecs[0], v)
            mode = "semantic + lexical + imports"
        except (httpx.HTTPError, ValueError, KeyError, IndexError):
            mode += " (embedding unavailable)"
    for k in sorted(scores, key=scores.get, reverse=True)[:4]:
        for target in edges[k]:
            if target in scores:
                scores[target] += 7
    paths = sorted(scores, key=scores.get, reverse=True)[:8]
    return dict(
        context=paths,
        dependencies={p: edges[p] for p in paths},
        snippets={p: excerpts[p] for p in paths},
        retrieval=mode,
        symbol_count=sum(map(len, definitions.values())),
    )


def rank(files, query):
    result = search(files, query)
    return result["context"], result["dependencies"]
