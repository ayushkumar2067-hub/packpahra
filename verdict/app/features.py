"""Numeric inputs shared by training and inference."""

FIELDS = [
    "has_install_script",
    "install_script_network",
    "install_script_reads_secrets",
    "child_process",
    "dynamic_eval",
    "long_base64",
    "entropy_max",
    "minified_ratio",
    "network",
    "recent",
    "similar_name",
    "new_destination",
    "single_maintainer",
]


def vector(f):
    values = dict(
        f,
        recent=(f.get("age_days") or 0) < 7,
        similar_name=0 < f.get("distance", 99) <= 2,
        single_maintainer=f.get("maintainers") == 1,
        new_destination=bool(f.get("new_hosts") or f.get("new_email_addresses")),
    )
    return [float(values.get(field, 0)) for field in FIELDS]
