"""Check npm releases and verify signed audit entries."""

import os, typer, httpx

app = typer.Typer()


def post(path, body):
    try:
        r = httpx.post(
            os.getenv("PACKPAHRA_API", "http://127.0.0.1:8000") + "/v1/" + path,
            json=body,
            timeout=420
            if path == "verdicts" and body.get("ecosystem") == "pypi"
            else 60,
        )
    except httpx.HTTPError:
        typer.echo("Cannot reach the PackPahra API. Check docker compose ps.", err=True)
        raise typer.Exit(1)
    if not r.is_success:
        typer.echo(
            f"PackPahra request failed (HTTP {r.status_code}). Check the name, exact version and service availability.",
            err=True,
        )
        raise typer.Exit(1)
    try:
        data = r.json()
        if isinstance(data, dict):
            return data
    except ValueError:
        pass
    typer.echo("Invalid response from PackPahra.", err=True)
    raise typer.Exit(1)


def verified(proof):
    return all(proof.get(k) is True for k in ("ed25519", "ml_dsa_65", "chain_ok"))


@app.command()
def suggest(ecosystem: str, name: str):
    """Check a public agent suggestion. Confirmed missing names enter the watchlist."""
    row = post("suggestions", dict(ecosystem=ecosystem, name=name))
    if ecosystem == "pypi":
        from packaging.utils import canonicalize_name

        name = canonicalize_name(name)
    if (row.get("ecosystem"), row.get("name")) != (ecosystem, name) or row.get(
        "status"
    ) not in ("present", "missing", "appeared", "local_fixture"):
        typer.echo("Unexpected suggestion response.", err=True)
        raise typer.Exit(1)
    typer.echo(f"{row['ecosystem']} {row['name']} {row['status']}")
    if row["status"] != "present":
        raise typer.Exit(3)


@app.command()
def check(ecosystem: str, package: str):
    """Exit successfully only for a verified allow of the requested release."""
    ecosystem = ecosystem.lower()
    name, _, version = package.rpartition("==" if ecosystem == "pypi" else "@")
    if ecosystem == "pypi":
        from packaging.utils import canonicalize_name
        from packaging.version import Version

        try:
            name = canonicalize_name(name, validate=True)
            version = str(Version(version))
        except ValueError:
            raise typer.BadParameter("Use an exact release, e.g. idna==3.10")
    if not name or not version or (name.startswith("@") and "/" not in name):
        raise typer.BadParameter(
            "Use a package with an exact version, e.g. lodash@4.18.1"
        )
    v = post(
        "verdicts", dict(ecosystem=ecosystem, name=name, version=version, client="cli")
    )
    if (
        (v.get("ecosystem"), v.get("name"), v.get("version"))
        != (ecosystem, name, version)
        or v.get("action") not in ("allow", "quarantine", "block")
        or not verified(post("verify", v))
    ):
        typer.echo("Verdict identity or verification failed.", err=True)
        raise typer.Exit(1)
    typer.secho(
        v["action"].upper(),
        fg={"allow": "green", "block": "red", "quarantine": "yellow"}[v["action"]],
    )
    print(
        "Wheel policy" if ecosystem == "pypi" else f"{v['risk_score']:.3f}",
        v["verdict_id"],
        *v["reasons"],
        sep="\n",
    )
    if v["action"] != "allow":
        raise typer.Exit(3 if v["action"] == "quarantine" else 4)


@app.command()
def verify(verdict_id: str):
    r = post("verify", dict(verdict_id=verdict_id))
    for k, name in [
        ("ed25519", "Ed25519"),
        ("ml_dsa_65", "ML-DSA-65"),
        ("chain_ok", "Chain"),
    ]:
        print(name, "OK" if r.get(k) is True else "FAILED")
    if not verified(r):
        raise typer.Exit(1)


@app.command()
def sbom(lockfile: str, output: str = typer.Option("-", "-o", "--output")):
    """Export CycloneDX 1.6 for an npm v2/v3 lockfile."""
    import sys, json, psycopg
    from pathlib import Path
    from .sbom import build
    from app import audit
    from app.signer import Signer

    try:
        lock = (
            json.load(sys.stdin)
            if lockfile == "-"
            else json.loads(Path(lockfile).read_bytes())
        )
    except (ValueError, OSError) as exc:
        raise typer.BadParameter("Cannot read the npm lockfile as JSON") from exc
    signer = Signer()
    if audit.check() is not None:
        raise typer.BadParameter("Audit verification failed")
    with psycopg.connect() as db:

        def lookup(name, version):
            row = db.execute(
                "SELECT body FROM verdicts JOIN audit_entries USING(verdict_id) WHERE ecosystem='npm' AND name=%s AND version=%s ORDER BY index DESC LIMIT 1",
                (name, version),
            ).fetchone()
            if row:
                doc = row[0]
                if (
                    doc["name"] != name
                    or doc["version"] != version
                    or not all(signer.verify(doc).values())
                ):
                    raise typer.BadParameter("Invalid stored verdict")
                return doc

        try:
            data = json.dumps(build(lock, lookup), indent=2)
        except ValueError as exc:
            raise typer.BadParameter(str(exc)) from exc
    if output == "-":
        print(data)
    else:
        Path(output).write_text(data + "\n")


if __name__ == "__main__":
    app()
