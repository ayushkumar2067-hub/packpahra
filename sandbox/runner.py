"""One offline trace per container lifetime. The unprivileged child cannot access the spool."""

import json, os, re, subprocess, time, tarfile, io, gzip, signal
from pathlib import Path

spool = Path("/spool")
spool.chmod(0o700)
limit = 50 * 1024 * 1024


def run(path):
    with gzip.open(path, "rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("oversized archive")
    # Files are created by the supervisor in a fresh tmpfs. Drop all archive permissions.
    package = Path("/tmp/package")
    package.mkdir(mode=0o755)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tar:
        for i, m in enumerate(tar):
            p = Path(m.name)
            if (
                i >= 10000
                or p.is_absolute()
                or ".." in p.parts
                or p.parts[:1] != ("package",)
                or m.issparse()
            ):
                raise ValueError("invalid path")
            if m.isdir():
                continue
            if not m.isfile():
                raise ValueError("invalid type")
            dst = Path("/tmp") / p
            dst.parent.mkdir(parents=True, exist_ok=True)
            with dst.open("xb") as out:
                out.write(tar.extractfile(m).read())
            dst.chmod(0o755 if m.mode & 0o111 else 0o644)
    meta = json.loads((package / "package.json").read_bytes())
    home = Path("/tmp/fake")
    home.mkdir()
    (home / ".npmrc").write_text("FAKE_TOKEN_FOR_DEMO\n")
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "FAKE_HOME": str(home),
        "HOME": str(home),
        "npm_config_offline": "true",
    }
    signals = dict(
        sb_secret_reads=False, sb_connect_attempts=False, sb_exec_shell=False
    )
    deadline = time.monotonic() + 60
    for hook in ("preinstall", "install", "postinstall"):
        script = meta.get("scripts", {}).get(hook)
        if not script:
            continue
        # Redirect hook output before execution so trace lines are separate from package logs.
        with open("/tmp/trace", "wb") as trace:
            proc = subprocess.Popen(
                [
                    "strace",
                    "-f",
                    "-qq",
                    "-s",
                    "256",
                    "-e",
                    "trace=%file,%network,%process",
                    "/usr/bin/python3",
                    "-I",
                    "-S",
                    "/guard.py",
                    script,
                ],
                cwd=package,
                env=dict(env, npm_lifecycle_event=hook),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=trace,
                user=65534,
                group=65534,
                extra_groups=[],
                start_new_session=True,
            )
            while proc.poll() is None:
                if (
                    time.monotonic() > deadline
                    or os.fstat(trace.fileno()).st_size > 8 * 1024**2
                ):
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
                    return dict(status="timeout", **signals)
                time.sleep(0.03)
        with open("/tmp/trace", "rb") as stream:
            raw_trace = stream.read(8 * 1024**2 + 1)
        lines = raw_trace.decode(errors="replace")
        if len(raw_trace) >= 8 * 1024**2 or 'execve("/bin/sh"' not in lines:
            return dict(status="trace_failed", **signals)
        signals["sb_exec_shell"] |= 'execve("/bin/sh"' in lines
        signals["sb_secret_reads"] |= bool(
            re.search(
                r"open(?:at)?\(.*(?:\.npmrc|\.ssh/|\.aws/|\.git-credentials)", lines
            )
        )
        signals["sb_connect_attempts"] |= bool(
            re.search(r"(?:connect|socket)\(.*AF_INET", lines)
        )
        if proc.returncode:
            return dict(status="failed", **signals)
    return dict(status="completed", **signals)


while True:
    job = next(spool.glob("*.tgz"), None)
    if job is None:
        time.sleep(0.15)
        continue
    claimed = job.with_suffix(".running")
    job.rename(claimed)
    try:
        result = run(claimed)
    except Exception as exc:
        print(type(exc).__name__)
        result = {"status": "failed"}
    temp = job.with_suffix(".tmp")
    temp.write_text(json.dumps(result))
    temp.rename(job.with_suffix(".json"))
    claimed.unlink(missing_ok=True)
    print("sandbox", job.stem, result)
    # Docker restarts the service with a new tmpfs and PID namespace.
    break
