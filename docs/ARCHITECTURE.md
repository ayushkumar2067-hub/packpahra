# Request flow

```mermaid
flowchart LR
  npm --> Go
  Go --> Verdaccio --> npmjs
  Go --> FastAPI
  CLI --> FastAPI
  MCP --> FastAPI
  Dashboard --> FastAPI
  FastAPI --> Redis
  FastAPI --> Verdaccio
  FastAPI --> OSV
  FastAPI --> Scanner --> XGBoost --> OPA
  OPA --> Signer --> PostgreSQL
  FastAPI --> JetStream --> Worker --> Sandbox
  Worker --> JetStream --> FastAPI
```

1. npm requests metadata. The Go proxy rewrites tarball URLs to its configured public address.
2. A tarball request becomes a check for an exact npm name and version.
3. FastAPI downloads the archive from a fixed origin and hashes it. Redis can return a signed decision for the same identity, content, policy and model for five minutes.
4. On misses, the service reads registry metadata, optionally queries OSV and scans bounded tar streams without extracting to disk.
5. The scanner compares indicators against the preceding published version. XGBoost provides the score and its five largest absolute TreeSHAP contributions in log odds.
6. Rego applies deterministic rules and score thresholds. Block takes precedence over quarantine. Pending requests for the same key share one job. Completed quarantines can be reassessed.
7. Ed25519 and ML-DSA-65 sign canonical JSON. A transaction locks the audit table, reads its head and appends the signed body and linked SHA-256 digest atomically.
8. Go denies uncertain responses and both non-allow actions. For an allow it checks the actual tarball digest before sending bytes.

The dashboard and CLI read the same verdicts. Verification recomputes the hash chain and checks the selected signed body. The Merkle tree duplicates odd leaves. A cache hit reuses an existing decision, so audit entries count decisions rather than install attempts.

Future deployment work includes authenticated clients, stronger worker isolation, Kubernetes scaling via KEDA, external root checkpoints and a Vault or HSM signing service.

For concurrent traffic, the API serializes requests in 256 lock stripes. Each stripe can reuse one allow or block response for up to one second before fetching the archive again. Different releases sharing a stripe wait for each other. Quarantines are never reused. The edge still checks the served bytes independently.

## Dynamic review

An explicit install hook requests a trace unless a block rule already decides the result. Midrange scores can quarantine a release without a hook. An implicit native build requires manual review. The pending decision and job are stored in one transaction. An outbox publishes to packpahra.sandbox.jobs on JetStream. A durable worker downloads the same version, checks the digest and passes the archive through a private volume to the offline runner. Results return on packpahra.sandbox.results. A durable consumer recomputes the static score, evaluates the trace in OPA and appends a new signed decision with parent_verdict_id. Trace signals affect policy directly. They are outside the trained feature set.

The transaction records the final ID once. A repeated delivery for a completed job is ignored. Failed publication is retried. A single outstanding job protects the one offline runner. The API can continue recording pending quarantines during a broker outage.
