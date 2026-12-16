# What changed after Round 1

The five-slide Round 1 submission proposed a trust gate for dependencies chosen by coding agents. The Round 2 build demonstrates a narrower end-to-end workflow. A developer, CI job or agent can ask about a specific npm version or supported PyPI wheel. When the client downloads through PackPahra, the gateway either checks and serves the archive or withholds it.

## 1. Problem and proposed solution

The strongest demonstration is a version comparison. In the [recorded run](demo-run.json), the same gateway served lodash 4.18.1 and withheld 4.17.21. The older version had a high severity advisory. The gateway also denied minimist 1.2.5 under the critical severity rule. These examples demonstrate policy enforcement for known advisories. They do not measure how well the system detects previously unseen malware.

The original claim that every install passes through the gate depends on deployment. A client can still use another registry, a direct URL or a cached archive. The [Go proxy](../gateway/main.go) covers the npm tarball requests it actually receives. The [pip index](../verdict/app/pypi.py) gates pure Python wheels. Native wheels and source builds remain outside the prototype. The [MCP tools](../mcp_server/server.py) advise the agent and never execute an installation.

## 2. Customers and the invented-name watchlist

A developer can inspect a release before accepting an agent’s suggestion. A CI job can require a verified allow. A security reviewer can check the decision, the exact archive digest and the policy reason later.

The [fixture list](../data/hallucinated_names.txt) remains available for a controlled npm demonstration. The [live monitor](../verdict/app/watch.py) also learns from public npm and PyPI suggestions submitted through MCP or the suggestion endpoint. It remembers confirmed project misses, rechecks the public registries and records first appearance. The [policy](../policy/packpahra.rego) blocks releases younger than 30 days for these names and quarantines older releases. The test simulates a registration without publishing anything. Independent prompting of external models and reporting to OSV remain future work.

The proposal’s competitor table, market sizing, pricing and compliance goals remain business assumptions. The demo establishes a technical workflow. It does not establish comparative superiority, regulatory compliance or commercial demand.

## 3. Detection and engineering targets

The Go proxy calls a Python FastAPI verdict service. [Thirteen numeric inputs](../verdict/app/features.py) feed XGBoost. [TreeSHAP](../verdict/app/scoring.py) identifies the five largest contributions by magnitude. OPA applies separate policy rules, including advisory and trace findings. A small model score cannot override a critical advisory. Explanations come from those rules and contributions. No generative model runs during a check.

| Round 1 target | Observed result | Scope |
|---|---|---|
| Cached p95 below 50 ms and more than 1,000 requests/s | [15.75 ms and 5,148.05 requests/s](validation.txt) | One repeated warm API request, 50 virtual users for 30 seconds |
| Cold p95 below 3 seconds | 1.55 seconds | Earlier build, 20 cold decisions |
| Intel below 300 ms and scan below 3 seconds | Separate timings unavailable | End-to-end measurements cannot establish either tier independently |
| 60–120 second asynchronous sandbox | Both harmless fixture paths completed with expected verdicts | The runner has a 60-second timeout. Queue latency under load remains unmeasured. |
| At least 95% recall and at most 1% false positives | 80 of 80 synthetic positives detected and 0 of 45 assumed benign samples flagged | Held-out bootstrap split only. Independent real-world validation remains open. |

See [benchmark methodology](BENCHMARKS.md) and [evaluation data](EVALUATION.md). The proposed external malware collections were outside the training run. The current training set uses synthetic patterns, simulated clean hooks and assumed-benign dependencies.

## 4. Architecture and design choices

- **Proxy and cache.** The gateway checks the served bytes against the approved digest. The API can reuse a response for one second and Redis stores allow and block decisions for five minutes. Expiration limits how long changed intelligence can go unnoticed.
- **Asynchronous review.** A database outbox and NATS JetStream carry sandbox jobs. The worker checks the archive digest before handing it to the offline runner. A final verdict links back to the original quarantine. A trace failure keeps the package on hold.
- **Proof and inventory.** The service uses cryptography for Ed25519 and pqcrypto for ML-DSA-65. PostgreSQL stores linked records. The dashboard and lockfile CLI export CycloneDX components with verdict references. Crypto string matches are hints. A signed build attestation, a standalone CBOM and in-toto integration remain future work.
- **Implementation choices.** The dashboard uses HTML, CSS and JavaScript. Docker volumes hold local artifacts. The prototype uses Docker, a per-hook seccomp filter, resource limits and strace in place of the proposed gVisor and Falco stack. There is no MinIO deployment or general plug-in framework.

## 5. Enforcement, privacy and scale

Quarantine and block both return HTTP 403. Quarantine can lead to a signed follow-up after a trace. The UI lets a reviewer inspect that follow-up. It has no human override or feedback-driven retraining workflow.

The stack binds local ports to loopback. With online checks enabled, registry and advisory services can learn the package identity and version. Signing protects the integrity of verdicts. Transport and disk encryption require separate controls.

Before shared deployment, prioritize authenticated access and service identity, hardened sandbox isolation, managed keys and external audit checkpoints. Then test mixed workloads with independent worker pools. The current runner handles one job at a time. Kubernetes, KEDA, Prometheus, Vault/HSM, OIDC, mTLS and hybrid post-quantum transport remain design goals. See the [architecture](ARCHITECTURE.md) and [security boundaries](SECURITY.md).

## Reproduce the comparison

Run [the judge command](../README.md#one-command-for-judges) first. Use the [extended demo](../README.md#optional-extended-demo) for the version diff, simulated invented name and two offline hook traces. The [11-release comparison](REVIEW.md#eight-public-projects-eleven-releases) additionally checks GitHub manifest identities, HTTP responses, served hashes, signatures and audit linkage.
