"""Compare indicators to the immediately preceding published release."""


def diff(now, old):
    old = old or now
    changes = {
        "new_" + k: sorted(set(now[k]) - set(old[k]))
        for k in ("hosts", "email_addresses", "secret_reads")
    }
    changes["new_install_scripts"] = [
        k for k, v in now["scripts"].items() if old["scripts"].get(k) != v
    ]
    changes["lines_added_in_scripts"] = sum(
        len(now["scripts"][k].splitlines()) for k in changes["new_install_scripts"]
    )
    return changes
