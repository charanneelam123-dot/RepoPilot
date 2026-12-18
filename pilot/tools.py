"""Read-only GitHub tools for MCP clients. No publishing capability."""

from mcp.server.fastmcp import FastMCP
from . import agent, github

server = FastMCP("RepoPilot")


@server.tool()
def map_issue(url: str, issue: str = "") -> dict:
    """Find likely Python files and imports on a public GitHub commit."""
    task = github.intake(url, issue)
    repo = github.snapshot(task["repo"])
    paths, deps = agent.rank(repo["files"], task["issue"])
    return dict(sha=repo["sha"], paths=paths, dependencies=deps)


@server.tool()
def investigate(url: str, issue: str = "") -> dict:
    """Generate a repair report using local Docker and Ollama. Cannot publish."""
    return agent.investigate(url, issue)


if __name__ == "__main__":
    server.run(transport="stdio")
