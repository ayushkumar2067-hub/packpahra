"""Read-only MCP tools that consult PackPahra before suggesting a command."""

import shlex
import httpx
from mcp.server.fastmcp import FastMCP

server = FastMCP("PackPahra")


@server.tool()
def check_package(ecosystem: str, name: str, version: str) -> dict:
    """Return the policy decision for an exact package version."""
    response = httpx.post(
        "http://verdict:8000/v1/verdicts",
        json=dict(ecosystem=ecosystem, name=name, version=version, client="mcp"),
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    return {k: data[k] for k in ("action", "reasons", "verdict_id")}


@server.tool()
def safe_install_command(name: str, version: str) -> str:
    """Suggest a shell command only for an allowed version. Never execute it."""
    decision = check_package("npm", name, version)
    if decision["action"] != "allow":
        return decision["action"] + ": " + "; ".join(decision["reasons"])
    return shlex.join(
        [
            "npm",
            "install",
            name + "@" + version,
            "--registry",
            "http://localhost:8081",
            "--ignore-scripts",
        ]
    )


if __name__ == "__main__":
    server.run()
