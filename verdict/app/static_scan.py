"""Scan a bounded gzip stream entirely in memory, without extracting paths."""

import gzip, io, json, math, re, tarfile
from collections import Counter
from pathlib import PurePosixPath

LIMIT = 50 * 1024**2
SECRET = re.compile(
    r"\.npmrc|\.ssh|\.aws|\.git-credentials|process\.env.{0,64}(?:TOKEN|KEY|SECRET)"
)
NET = re.compile(r"https?\.(?:get|request)|fetch\s*\(|net\.connect|\b(?:wget|curl)\b")


def scan(blob, name, version):
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("archive too large")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tar:
        for i, member in enumerate(tar):
            path = PurePosixPath(member.name)
            if (
                i >= 10000
                or path.parts[:1] != ("package",)
                or path.is_absolute()
                or ".." in path.parts
                or "\\" in member.name
                or member.issparse()
                or path in files
                or member.size < 0
            ):
                raise ValueError("unsafe archive")
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("non-regular member")
            files[path] = tar.extractfile(member).read()
    manifest = files.get(PurePosixPath("package/package.json"))
    if not manifest:
        raise ValueError("missing package manifest")
    meta = json.loads(manifest)
    if not isinstance(meta, dict) or not isinstance(meta.get("scripts", {}), dict):
        raise ValueError("invalid package manifest")
    if (meta.get("name"), meta.get("version")) != (name, version):
        raise ValueError("identity mismatch")
    hooks = {
        k: v
        for k, v in meta.get("scripts", {}).items()
        if k in ("preinstall", "install", "postinstall")
    }
    if any(not isinstance(value, str) for value in hooks.values()):
        raise ValueError("invalid lifecycle command")
    js = [
        b
        for path, b in files.items()
        if path.suffix in (".js", ".cjs", ".mjs", ".ts", ".jsx")
    ]
    entropy = [
        -sum((n / len(b)) * math.log2(n / len(b)) for n in Counter(b).values())
        for b in js
        if b
    ]
    code = "\n".join(hooks.values()) + "\n" + b"\n".join(js).decode("utf8", "replace")
    reads = sorted(set(SECRET.findall(code)))
    network = bool(NET.search(code))
    return dict(
        crypto_indicators=sorted(
            set(
                re.findall(
                    r"\b(?:sha256|sha512|aes-256-gcm|ed25519|rsa|md5|sha1)\b",
                    code.lower(),
                )
            )
        ),
        implicit_native_build=PurePosixPath("package/binding.gyp") in files
        and not any(k in hooks for k in ("install", "preinstall"))
        and meta.get("gypfile") is not False,
        scripts=hooks,
        has_install_script=bool(hooks),
        install_script_network=bool(hooks and network),
        install_script_reads_secrets=bool(hooks and reads),
        secret_reads=reads,
        network=network,
        child_process=bool(re.search(r"child_process|\b(exec|spawn)\s*\(", code)),
        dynamic_eval=bool(re.search(r"\beval\s*\(|new Function\s*\(", code)),
        long_base64=bool(re.search(r"[A-Za-z0-9+/]{201}", code)),
        entropy_max=max(entropy, default=0),
        entropy_mean=sum(entropy) / max(len(entropy), 1),
        hosts=sorted(set(re.findall(r"https?://([\w.-]+)", code))),
        email_addresses=sorted(
            set(
                re.findall(
                    r"(?<![\w.+-])[\w.+-]{1,64}@[\w.-]{1,128}\.[a-zA-Z]{2,24}", code
                )
            )
        ),
        file_count=len(files),
        minified_ratio=sum(len(b) > 500 * max(1, b.count(b"\n")) for b in js)
        / max(1, len(js)),
    )
