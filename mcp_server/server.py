"""Public registry MCP tools that consult PackPahra before suggesting a command."""

import shlex
import httpx
from packaging.utils import canonicalize_name
from packaging.version import Version
from mcp.server.fastmcp import FastMCP

server = FastMCP("PackPahra")


@server.tool()
def check_suggestion(ecosystem: str, name: str) -> dict:
    """Check a public npm or pypi name. A missing project enters the local watchlist."""
    response = httpx.post(
        "http://verdict:8000/v1/suggestions",
        json=dict(ecosystem=ecosystem, name=name),
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


@server.tool()
def check_package(ecosystem: str, name: str, version: str) -> dict:
    """Check an exact public npm or pypi release. Missing projects are watched locally."""
    response = httpx.post(
        "http://verdict:8000/v1/verdicts",
        json=dict(ecosystem=ecosystem, name=name, version=version, client="mcp"),
        timeout=420 if ecosystem == "pypi" else 60,
    )
    if response.status_code == 404:
        return dict(
            action="quarantine", reasons=[response.json()["detail"]], verdict_id=None
        )
    response.raise_for_status()
    data = response.json()
    if ecosystem == "pypi":
        name = canonicalize_name(name, validate=True)
        version = str(Version(version))
    if (
        not isinstance(data, dict)
        or (data.get("ecosystem"), data.get("name"), data.get("version"))
        != (ecosystem, name, version)
        or data.get("action") not in ("allow", "block", "quarantine")
        or not data.get("verdict_id")
        or not isinstance(data.get("reasons"), list)
        or not all(isinstance(reason, str) for reason in data["reasons"])
    ):
        raise ValueError("Invalid verdict or release mismatch")
    verification = httpx.post("http://verdict:8000/v1/verify", json=data, timeout=60)
    verification.raise_for_status()
    proof = verification.json()
    if not isinstance(proof, dict) or not all(
        proof.get(key) is True for key in ("ed25519", "ml_dsa_65", "chain_ok")
    ):
        raise ValueError("Verdict verification failed")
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
