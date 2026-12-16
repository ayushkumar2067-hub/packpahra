"""Compare indicators to the immediately preceding published release."""

from difflib import SequenceMatcher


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
        end - start
        for k in changes["new_install_scripts"]
        for op, _, _, start, end in SequenceMatcher(
            None, old["scripts"].get(k, "").splitlines(), now["scripts"][k].splitlines()
        ).get_opcodes()
        if op in ("insert", "replace")
    )
    return changes
