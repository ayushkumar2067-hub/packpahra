"""Trusted launcher, invoked with isolated Python before any package command."""

import ctypes as c
import errno
import os
import resource
import sys


def restrict():
    if os.getuid() != 65534 or os.getgid() != 65534 or os.getgroups():
        raise RuntimeError("unexpected hook identity")
    for kind, limit in (
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_NOFILE, 128),
        (resource.RLIMIT_CPU, 20),
        (resource.RLIMIT_FSIZE, 8 * 1024**2),
    ):
        resource.setrlimit(kind, (limit, limit))
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [c.c_uint32]
    lib.seccomp_init.restype = c.c_void_p
    lib.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
    lib.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    lib.seccomp_load.argtypes = [c.c_void_p]
    lib.seccomp_release.argtypes = [c.c_void_p]
    ctx = lib.seccomp_init(
        0x7FFF0000
    )  # SCMP_ACT_ALLOW on top of Docker's default profile
    if not ctx:
        raise RuntimeError("seccomp initialization failed")
    try:
        for name in (
            "socket",
            "connect",
            "bind",
            "listen",
            "accept",
            "accept4",
            "ptrace",
            "process_vm_readv",
            "process_vm_writev",
            "mount",
            "umount2",
            "unshare",
            "setns",
            "bpf",
            "keyctl",
            "io_uring_setup",
            "memfd_create",
            "kill",
            "pidfd_send_signal",
            "setsid",
            "setpgid",
        ):
            nr = lib.seccomp_syscall_resolve_name(name.encode())
            if nr < 0 or lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, nr, 0):
                raise RuntimeError("seccomp rule failed")
        if lib.seccomp_load(ctx):
            raise RuntimeError("seccomp load failed")
    finally:
        lib.seccomp_release(ctx)


if __name__ == "__main__":
    restrict()
    os.execv(
        "/bin/sh",
        ["/bin/sh", "-c", 'exec /bin/sh -c "$1" 2>/dev/null', "hook", sys.argv[1]],
    )
