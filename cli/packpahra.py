"""Check npm releases and verify signed audit entries."""

import os, typer, httpx

app = typer.Typer()


def post(path, body):
    r = httpx.post(
        os.getenv("PACKPAHRA_API", "http://127.0.0.1:8000") + "/v1/" + path,
        json=body,
        timeout=60,
    )
    if r.is_error:
        typer.echo(
            f"PackPahra request failed (HTTP {r.status_code}). Check the name, exact version and service availability.",
            err=True,
        )
        raise typer.Exit(1)
    return r.json()


@app.command()
def check(ecosystem: str, package: str):
    name, _, version = package.rpartition("@")
    if not name or not version or (name.startswith("@") and "/" not in name):
        raise typer.BadParameter(
            "Use a package with an exact version, e.g. lodash@4.18.1"
        )
    v = post(
        "verdicts", dict(ecosystem=ecosystem, name=name, version=version, client="cli")
    )
    typer.secho(
        v["action"].upper(),
        fg={"allow": "green", "block": "red", "quarantine": "yellow"}[v["action"]],
    )
    print(f"{v['risk_score']:.3f}", v["verdict_id"], *v["reasons"], sep="\n")


@app.command()
def verify(verdict_id: str):
    r = post("verify", dict(verdict_id=verdict_id))
    for k, name in [
        ("ed25519", "Ed25519"),
        ("ml_dsa_65", "ML-DSA-65"),
        ("chain_ok", "Chain"),
    ]:
        print(name, "OK" if r[k] else "FAILED")
    if not all((r["ed25519"], r["ml_dsa_65"], r["chain_ok"])):
        raise typer.Exit(1)


@app.command()
def sbom(lockfile: str, output: str = typer.Option("-", "-o", "--output")):
    """Export CycloneDX 1.6 for an npm v2/v3 lockfile."""
    import sys, json, psycopg
    from pathlib import Path
    from .sbom import build
    from app import audit
    from app.signer import Signer

    lock = (
        json.load(sys.stdin)
        if lockfile == "-"
        else json.loads(Path(lockfile).read_bytes())
    )
    signer = Signer()
    if audit.check() is not None:
        raise typer.BadParameter("Audit verification failed")
    with psycopg.connect() as db:

        def lookup(name, version):
            row = db.execute(
                "SELECT body FROM verdicts JOIN audit_entries USING(verdict_id) WHERE name=%s AND version=%s ORDER BY index DESC LIMIT 1",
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

        data = json.dumps(build(lock, lookup), indent=2)
    if output == "-":
        print(data)
    else:
        Path(output).write_text(data + "\n")


if __name__ == "__main__":
    app()
