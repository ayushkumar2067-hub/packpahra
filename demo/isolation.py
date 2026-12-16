"""Verify the hook launcher from a throwaway, networkless sandbox container."""

import os, resource, socket
from pathlib import Path
from guard import restrict

os.setgroups([])
os.setgid(65534)
os.setuid(65534)
restrict()
status = Path("/proc/self/status").read_text()
assert "NoNewPrivs:\t1" in status and "Seccomp:\t2" in status
assert not os.access("/spool", os.R_OK) and not os.access("/guard.py", os.W_OK)
assert "noexec" in next(
    line for line in Path("/proc/mounts").read_text().splitlines() if " /tmp " in line
)
assert resource.getrlimit(resource.RLIMIT_CPU) == (20, 20)
assert resource.getrlimit(resource.RLIMIT_NOFILE) == (128, 128)
assert resource.getrlimit(resource.RLIMIT_FSIZE) == (8388608, 8388608)
for family in [socket.AF_INET, socket.AF_INET6, socket.AF_UNIX]:
    try:
        with socket.socket(family):
            raise AssertionError("socket unexpectedly available")
    except PermissionError:
        pass
print(
    "PASS unprivileged user, protected spool, noexec, resource limits, seccomp and denied sockets"
)
