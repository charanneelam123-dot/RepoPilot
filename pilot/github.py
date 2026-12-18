import io
import os
import re
import zipfile
import stat
import httpx


def repo_name(url):
    match = re.fullmatch(
        r"https://github\.com/([a-zA-Z0-9_-]+/[\w.-]+)/?", url, re.ASCII
    )
    if not match or match[1].split("/")[1] in {".", ".."}:
        raise ValueError("Use a public https://github.com/owner/repository URL")
    return match[1]


def intake(url, issue=""):
    """Resolve exactly one public issue. Never follow URLs found in its text."""
    match = re.fullmatch(
        r"(https://github\.com/[^/]+/[^/]+)/issues/([1-9][0-9]{0,11})/?", url
    )
    if not match:
        repo = repo_name(url)
        if len(issue.strip()) < 5:
            raise ValueError("Enter an issue description or paste a GitHub issue URL")
        return dict(repo=repo, issue=issue.strip())
    repo = repo_name(match[1])
    endpoint = f"https://api.github.com/repos/{repo}/issues/{match[2]}"
    result = (
        httpx.get(endpoint, timeout=15, follow_redirects=False)
        .raise_for_status()
        .json()
    )
    if "pull_request" in result or result.get("number") != int(match[2]):
        raise ValueError("Expected a GitHub issue, not a pull request")
    text = result["title"] + "\n" + (result.get("body") or "")[:4000]
    if issue.strip():
        text += "\nDeveloper context:\n" + issue.strip()
    return dict(
        repo=repo,
        issue=text,
        issue_url=url.rstrip("/"),
        issue_updated=result.get("updated_at"),
    )


def snapshot(name):
    api = "https://api.github.com/repos/" + name
    with httpx.Client(timeout=20) as c:
        branch = c.get(api).raise_for_status().json()["default_branch"]
        commit = (
            c.get(api + "/commits", params={"sha": branch, "per_page": 1})
            .raise_for_status()
            .json()[0]
        )
        sha = commit["sha"]
        buf = io.BytesIO()
        with c.stream("GET", f"https://codeload.github.com/{name}/zip/{sha}") as r:
            r.raise_for_status()
            for block in r.iter_bytes():
                if buf.tell() + len(block) > 8_000_000:
                    raise ValueError("Archive exceeds 8 MB")
                buf.write(block)
    files = {}
    with zipfile.ZipFile(buf) as z:
        if (
            len(z.infolist()) > 2500
            or sum(i.file_size for i in z.infolist()) > 20_000_000
        ):
            raise ValueError("Use a smaller repository")
        for i in z.infolist():
            path = i.filename.partition("/")[2]
            if not path.endswith(".py"):
                continue
            if (
                stat.S_ISLNK(i.external_attr >> 16)
                or not re.fullmatch(r"[\w./-]+", path)
                or any(p in (".", "..", "") for p in path.split("/"))
                or path in files
            ):
                raise ValueError("Unsupported path or link")
            if i.file_size > 512000:
                raise ValueError("Python source too large")
            files[path] = z.read(i).decode("utf8")
    if not files:
        raise ValueError("No Python files")
    return dict(
        repo=name,
        branch=branch,
        sha=sha,
        tree=commit["commit"]["tree"]["sha"],
        files=files,
    )


def publish(report):
    token = os.getenv("REPOPILOT_GITHUB_TOKEN")
    if not token:
        raise ValueError("Set REPOPILOT_GITHUB_TOKEN to publish")
    with httpx.Client(
        base_url="https://api.github.com/repos/" + report["repo"] + "/",
        headers={"Authorization": "Bearer " + token},
        timeout=25,
    ) as c:

        def post(path, **data):
            return c.post(path, json=data).raise_for_status().json()

        latest = (
            c.get("commits", params={"sha": report["branch"], "per_page": 1})
            .raise_for_status()
            .json()[0]
        )
        if latest["sha"] != report["sha"]:
            raise ValueError("Base changed. Start a new investigation.")
        tree = post(
            "git/trees",
            base_tree=report["tree"],
            tree=[
                dict(path=k, mode="100644", type="blob", content=v)
                for k, v in report["changes"].items()
            ],
        )
        title = "Repair: " + report["issue"].splitlines()[0][:85]
        commit = post(
            "git/commits", message=title, tree=tree["sha"], parents=[report["sha"]]
        )
        head = "codex/repopilot-" + report["id"]
        post("git/refs", ref="refs/heads/" + head, sha=commit["sha"])
        return post(
            "pulls",
            head=head,
            base=report["branch"],
            title=title,
            draft=True,
            body=f"Reviewed RepoPilot patch on {report['sha']}.\n\npytest exit code {report['before']['code']} → {report['after']['code']}. Review digest {report['digest']}.",
        )["html_url"]
