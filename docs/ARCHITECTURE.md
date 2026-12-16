# Request flow

```mermaid
flowchart LR
  npm --> Go
  pip --> FastAPI
  FastAPI --> PyPI
  FastAPI --> Watchlist --> PostgreSQL
  Go --> Verdaccio --> npmjs
  Go --> FastAPI
  CLI --> FastAPI
  MCP --> FastAPI
  Dashboard --> FastAPI
  FastAPI --> Redis
  FastAPI --> Verdaccio
  FastAPI --> OSV
  FastAPI -->|npm| Scanner --> XGBoost --> OPA
  FastAPI -->|PyPI| Wheel[Wheel inspection] --> OPA
  OPA --> Signer --> PostgreSQL
  FastAPI --> JetStream --> Worker --> Sandbox
  Worker --> JetStream --> FastAPI
```

The two registries share policy, signatures and audit storage. Only npm uses the trained model and hook runner. The Python path checks wheel metadata, hashes, archive structure and advisory signals. For a dashboard or CLI check the API returns a decision. For an archive request the registry endpoint also enforces that decision.

## npm download path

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

## Python download path

The FastAPI service also serves a pip-compatible [simple repository index](https://packaging.python.org/en/latest/specifications/simple-repository-api/) at `/simple/{name}/`. It constructs local links from [PyPI JSON metadata](https://docs.pypi.org/api/json/). Each link carries a SHA-256 fragment and the Python version requirement. Downloads under `/wheels/` reselect the named release and filename from the registry. Only HTTPS files on files.pythonhosted.org under /packages/ are accepted. Redirects are disabled. For registry metadata and wheel downloads, a network error, timeout, remote protocol error or HTTP 502, 503 or 504 triggers one retry after half a second. A second failure stops the request. Integrity errors and policy decisions never trigger retries. The service checks size, SHA-256, filename, internal METADATA name and version, and bounded ZIP members before calling OPA.

Two concurrent wheel assessments are permitted per API process. A release with multiple eligible files requires a file-specific index request. The API signs each wheel decision with its filename and digest and serves the same in-memory bytes only after an allow and successful signature verification. The shared archive hash fields retain their original `tarball_` prefix. Python decisions skip the npm cache, npm model, npm version diff and lifecycle runner. Their score and model version are null. The dashboard inventory groups decisions by ecosystem, name, version and filename.

## Tracking public agent suggestions

MCP release checks and `POST /v1/suggestions` use public project lookups in the requested ecosystem. A recognized project-level 404 body creates a PostgreSQL record keyed by registry and normalized name. A missing version alone cannot create one. A missing project has no artifact to sign. The MCP tool returns quarantine with a null verdict ID. A later release receives a signed decision that includes the prior miss.

The service loads watched identities on startup. Membership changes the npm response and Redis cache identities and invalidates stale pending assessments. A background task checks up to ten due projects per minute. Polling stops after first appearance and the name remains watched. The monitor caps storage at 1,000 identities and assumes a single FastAPI process. Multiple replicas would require coordinated refresh and invalidation. The dashboard release form does not enroll suggestions. The [extended checks](../verdict/tests/test_ecosystems.py) simulate a registration in temporary tables and test both ages against the running OPA service.
