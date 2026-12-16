"""Sample local npm dependencies as presumed benign and synthesize risk signals."""

from pathlib import Path
import json, random, sys, tarfile, io
from app.static_scan import scan
from app.features import vector

rng = random.Random(42)
rows = []
seen = set()
for root in map(Path, sys.argv[1:]):
    for p in sorted(root.rglob("package.json")):
        if (
            p.parent.parent.name != "node_modules"
            and not p.parent.parent.name.startswith("@")
        ):
            continue
        meta = json.loads(p.read_text())
        name = meta.get("name")
        if (
            not name
            or name.startswith("@oai")
            or name in seen
            or "version" not in meta
            or meta.get("private")
        ):
            continue
        files = [
            f
            for f in p.parent.rglob("*")
            if f.is_file()
            and not f.is_symlink()
            and "node_modules" not in f.relative_to(p.parent).parts
            and (f == p or f.suffix in (".js", ".mjs", ".cjs", ".ts"))
        ]
        if sum(f.stat().st_size for f in files) > 3_000_000:
            continue
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=1) as t:
            for f in files:
                t.add(f, "package/" + str(f.relative_to(p.parent)), recursive=False)
        f = scan(buf.getvalue(), name, meta["version"])
        seen.add(name)
        f.update(
            age_days=rng.randrange(90),
            maintainers=rng.randint(1, 5),
            distance=rng.randint(1, 10),
            new_hosts=rng.random() < 0.1,
        )
        rows.append([vector(f), 0, name])
print("Local packages:", len(rows))
for i in range(400):
    f = dict(
        age_days=rng.randrange(60),
        maintainers=rng.randint(1, 5),
        distance=rng.randint(1, 10),
        entropy_max=rng.uniform(3, 6),
        network=rng.random() < 0.4,
        child_process=rng.random() < 0.3,
    )
    f.update(
        rng.choice(
            [
                dict(
                    has_install_script=True,
                    install_script_network=True,
                    install_script_reads_secrets=True,
                    network=True,
                ),
                dict(
                    dynamic_eval=True,
                    long_base64=True,
                    entropy_max=rng.uniform(5.8, 7),
                    minified_ratio=rng.random(),
                ),
                dict(distance=1, age_days=1, maintainers=1, has_install_script=True),
                dict(
                    new_hosts=True,
                    network=True,
                    child_process=True,
                    has_install_script=True,
                ),
            ]
        )
    )
    rows.append([vector(f), 1, "synthetic"])
Path("ml/dataset.json").write_text(json.dumps(rows))
