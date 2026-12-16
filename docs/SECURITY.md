# Security boundaries

## Public dashboard

The [hosted version](https://packpahra.opencormorant64.chatgpt.site/) serves a browser-only checker. Its [source](../hosted/) combines the dashboard with six captured results. Signature verification occurred at capture. Live checks use direct browser connections to the public registry and OSV, which receive the release query and the visitor’s network address. The hosting service only serves page assets. Session results live in memory. Reloading or resetting clears them. Public checks do not inspect archives, execute code, sign verdicts or enforce installs.

## Full Docker stack

Local evaluation only. The unauthenticated dashboard, registry and API bind to loopback. Local processes can call them, including anonymous publication for the reserved fixtures. Never expose those ports publicly. The demo database password is for disposable development.

## Data handling

Registry requests can disclose package names and versions to the upstream registry. With OSV enabled, the advisory lookup also sends package identity and version to OSV. The judge script contacts GitHub for public manifests. Use public packages for this demonstration. The model runs locally. PostgreSQL retains signed decisions and identifiers, and local volumes hold keys, archives and queue state across shutdowns. Treat exported inventories and reports as dependency information. Restrict access to the Docker host and review exports before sharing.

| STRIDE threat | Prototype control and remaining work |
| --- | --- |
| Spoofing | Fixed registry and API origins. Add service authentication and TLS before remote use. |
| Tampering | Tarball hash comparison, dual signatures, append-only triggers and a hash chain. Database administrators can override triggers. Anchor roots externally to detect history rollback. |
| Repudiation | Verdict IDs and timestamps identify decisions. User identity and per-install logs are outside the signed record. |
| Information disclosure | Public npm package names and versions can reach npm and OSV. Set OSV_ENABLED=false to disable OSV. Registry paths appear in logs. Avoid private names and sensitive archives. |
| Denial of service | Download and unpacking limits of 50 MiB, member limit of 10,000, network timeouts. CPU and aggregate memory still require quotas and rate limiting. |
| Elevation of privilege | The API never executes packages. Only the offline runner executes hooks. No Docker socket is mounted. Restrict registry access and use non-root workers before deployment. |

The Go edge denies unsupported routes and unavailable verdicts. It supports standard registry tarball paths only. A cached allow covers one digest. The API can reuse a response for one second before fetching the archive again. Redis decisions last five minutes and may lag new advisories. Quarantines bypass both caches. With OSV enabled, failed or incomplete checks cause quarantine. Explicit offline mode reports disabled. Only known fixture hashes are exempt from online lookup. Critical advisory labels and malicious records block a release. High severity labels require review. Restart both policy and API services after rule changes.

Static indicators cover package code including comments and unreachable paths. Install-hook attribution uses package-wide co-occurrence. It can overstate behavior and miss obfuscated flows. Dynamic analysis is limited to explicit lifecycle hooks. The CLI and MCP tool advise clients. Only traffic actually routed through the gateway is gated.

Ed25519 uses cryptography. ML-DSA-65 uses pqcrypto in place of liboqs-python. Keys are generated in a Docker volume with mode 0600. Keep backups separate from the database and use an HSM or Vault with a rotation plan for deployment. No private keys belong in source control.

## Offline runner

The networkless Docker container has a read-only root, a 128 MiB tmpfs, 512 MiB memory, one CPU, 64 PIDs and no new privileges. The supervisor retains SETUID, SETGID and KILL for dropping privileges and enforcing a timeout. The child uses UID and GID 65534, a minimal environment and a fake home. The root-only shared spool is separate from the child’s temporary workspace. The supervisor rejects unsafe archive members and limits unpacked bytes. It exits after each job so the container restarts with fresh temporary storage.

This is the Docker fallback, without gVisor. strace observes shell starts, secret-path opens and IP connection attempts. Observed attempts do not establish successful reads or transfers. A 60-second timeout, failed hook, missing trace or digest mismatch holds the release. The runner does not install dependencies, permit outbound network access or simulate implicit native builds. Only exercise the supplied harmless fixtures on the development stack. Use a separate hardened VM for production review. The internal NATS network and spool are trusted. Add broker authentication, per-subject authorization and signed worker results before sharing the environment.

## Additional sandbox controls

The offline npm runner uses private temporary storage mounted noexec, IPC disabled via Compose `ipc: none`, and a non-root hook process. A trusted launcher runs in isolated Python mode and adds a libseccomp filter before starting the shell. It denies socket creation and selected process, kernel and namespace operations. Failed setup prevents the shell from launching. Limits include 128 file descriptors, 20 CPU seconds per process, 8 MiB per file, no core dumps and a 60-second wall-clock deadline across hooks. An oversized trace fails review. The supervisor terminates the process group on timeout.

The isolation check runs as UID/GID 65534 in a disposable container and verifies resource limits, no-new-privileges, inaccessible spool, noexec and denied IPv4, IPv6 and Unix sockets. This remains a shared-kernel sandbox on runc. A seccomp filter and Docker isolation do not establish VM-grade isolation. Review only the supplied harmless fixtures here. gVisor and Falco are future work.

## Python and agent boundaries

PyPI requests send the project and version to PyPI, filenames to the file host and identifiers to OSV when enabled. Wheel inspection limits the archive and declared expanded data to 50 MiB each and 10,000 entries. It checks selected file indicators, paths and identity. It cannot establish the safety of import-time behavior or verify publisher provenance. Treat moderate or unlabeled advisories as visible findings even when policy allows the file.

Public suggestion checks query npm or PyPI directly even if OSV is disabled. Do not use private project names. Confirmed misses persist locally with timestamps and can be listed without authentication from the loopback API. A previously absent name is a risk signal, not proof of malicious intent. Keep the deployment local and restrict host access. An authenticated review and retention process is required before shared use.
