# PackPahra

**A self-hosted security gate for npm installs requested by developers, CI and AI agents.**

ActTrident AI Hackathon 2026 · Software Supply Chain Security & Policy Enforcement · [Round 1 proposal compared with the working build](#from-round-1-to-the-working-prototype)

An install hook can run before anyone has read the source. PackPahra checks the exact release before handing over a tarball. Even a low-scoring package can be quarantined when a version diff finds a new recipient. Each decision is signed with Ed25519 and ML-DSA-65.

**[Watch or download the 90-second demo (MP4)](https://raw.githubusercontent.com/ayushkumar2067-hub/packpahra/main/docs/PackPahra.mp4)** · [Video in the repo](docs/PackPahra.mp4) · [Results from this run](docs/demo-run.json)

The captioned video shows the public clone at 0:06, `bash judge.sh` at 0:11 and the dashboard decisions at 0:34 (allow), 0:46 (quarantine) and 0:58 (block). The terminal replay condenses Docker output. Dashboard captures come from that same run.

[Architecture](docs/ARCHITECTURE.md) · [Security and privacy](docs/SECURITY.md) · [Test evidence](docs/evidence.json) · [Benchmarks](docs/BENCHMARKS.md) · [Sample SBOM](docs/example.cdx.json) · [AI and open-source disclosure](docs/AI_USAGE.md)

## One command for judges

Start Docker with Compose v2 or later. If you need the source, clone it first.

```sh
git clone https://github.com/ayushkumar2067-hub/packpahra.git
cd packpahra
```

From the repository root, run this in Bash.

```sh
bash judge.sh
```

The command builds and starts all nine services, waits for readiness and checks the three releases below. It uses Compose defaults on a fresh clone. No host Node.js, npm, Python or manual setup is needed for these checks. Keep ports 4873, 8000 and 8081 free and allow internet access for the build, GitHub, npm and OSV.

Look for **PASS 3/3** and open the [dashboard](http://localhost:8000/dashboard). Select a release to inspect its signed verdict. The command writes `screenshot-checks.json` on success and leaves the stack running. Rerun the same command to check again. Stop with `docker compose down`.

A mismatch or unavailable service returns a nonzero exit code. Live advisories can change. Check the terminal output before relying on a saved report from a previous run.

## Three live dashboard results

We checked **11 npm releases from eight GitHub projects**. The gateway served eight, held two for review and blocked one. Each dashboard screenshot shows the signed audit entry. Select an image to read it at full size.

| Passed · Allow | Flagged · Quarantine | Blocked · Block |
|---|---|---|
| [![Allowed lodash 4.18.1, audit entry 106](docs/passed.jpg)](docs/passed.jpg) | [![Quarantined lodash 4.17.21, audit entry 126](docs/flagged.jpg)](docs/flagged.jpg) | [![Blocked minimist 1.2.5, audit entry 123](docs/blocked.jpg)](docs/blocked.jpg) |
| **`lodash@4.18.1`** | **`lodash@4.17.21`** | **`minimist@1.2.5`** |
| HTTP 200 · The download matched the signed SHA-256. | HTTP 403 · A high severity advisory held the release for review. | HTTP 403 · A critical advisory triggered a denial. |

Both signatures and the audit chain verified for all 11 decisions. These results apply to the exact releases tested. An allow means no policy rule stopped that download.

[All 11 results and reproduction steps](docs/REVIEW.md#eight-public-projects-eleven-releases) · [Machine-readable evidence](docs/repository-checks.json)

## From Round 1 to the working prototype

The Round 1 proposal asked how a team could check a dependency chosen by an AI coding agent before its install scripts run. The prototype enforces decisions for npm archives requested through the Go gateway. The CLI and MCP tools let developers and agents check a version first. Direct downloads and existing client caches can bypass the gateway.

| Round 1 goal | What judges can verify today | Remaining work |
|---|---|---|
| Gate package installs | npm proxy, CLI with CI exit codes and two MCP tools | PyPI, a dedicated CI action and enforcement outside the configured registry |
| Detect invented names and risky changes | A one-name demo watchlist, package age, name similarity, OSV advisories and version comparisons | Automated name collection, registry monitoring and reporting to OSV |
| Explain the decision | XGBoost uses 13 inputs. The dashboard shows the five largest SHAP contributions and the rules that fired. | Reviewer feedback, real-world evaluation and local language-model explanations |
| Inspect install hooks | A worker consumes NATS jobs and sends hooks to an offline Docker runner with strace. The original and follow-up verdicts stay linked. | gVisor, Falco and independently scaled worker pools |
| Prove what was checked | Ed25519 and ML-DSA-65 signatures, a hash chain, a Merkle root and a CycloneDX 1.6 inventory | Signing the entire SBOM, a separate cryptographic inventory and external audit checkpoints |

**What the build adds beyond the core MVP.** The judge script compares real gateway responses with signed decisions. It checks the downloaded bytes on allow and the returned verdict ID on denial. The extended demo also shows the same package changing from allow to quarantine when a new recipient appears, plus a failed sandbox run that stays quarantined.

**How to read the evidence.** All three dashboard examples show a model score near 0.2%. The policy distinguishes them using advisory severity. The warm API met the proposed latency and throughput targets for one repeated release. The [benchmark](docs/BENCHMARKS.md) and [model evaluation](docs/EVALUATION.md) explain why those figures cannot establish production capacity or real-world detection rates.

[Slide-by-slide comparison, measurements and production gaps](docs/ROUND1.md)

## Team and AI disclosure

Adwitya Xavier Majhi, Ayush Kumar and Sashanth S R developed the original PackPahra concept, selected the problem and designed the approach presented in the project brief. Our design brings install-time enforcement, agent checks, release comparisons and independently checkable signatures into one workflow.

We used OpenAI Codex extensively to implement the design, generate fixtures and tests, train and evaluate the prototype model, debug the services, run benchmarks, and prepare documentation and the video. XGBoost scores releases at runtime. OPA makes the policy decision. [Detailed disclosure](docs/AI_USAGE.md)

## Optional extended demo

Use Git, Bash, curl 7.71+, Docker Desktop with Compose v2 or later, Node.js 20+ and npm. Start Docker and make sure local ports 4873, 8000 and 8081 are free. The build and live checks need internet access. On Apple Silicon, Docker Desktop may use amd64 emulation for OPA.

If you already ran `bash judge.sh`, skip this setup block and continue with the seed script. For manual setup, the health check retries while the API starts.

```sh
[ -f .env ] || cp .env.example .env
docker compose up -d --build
curl -fsS --retry 30 --retry-all-errors --retry-delay 2 http://127.0.0.1:8000/healthz
```

Seed local fixtures, exercise the sandbox and export a CycloneDX inventory.

```sh
bash demo/seed.sh
bash demo/run_demo.sh
docker compose exec -T verdict python - < demo/sandbox_test.py
./packpahra sbom demo/package-lock.json -o sbom.cdx.json
```

Open the [dashboard](http://localhost:8000/dashboard) and enter an exact release such as `pp-demo-trace@1.0.0`. Select a decision to inspect the policy reasons, SHAP contributions, trace and signatures. A pending verdict remains part of the history. Click **Check trace result** for the follow-up. An allowed repeat may return immediately from cache.

| Release | Expected result | Evidence |
| --- | --- | --- |
| lodash@4.18.1 | Allow twice | The second check reuses a verdict ID |
| pp-demo-tokengrab@1.0.0 | Block | Inert hook, credential and network indicators |
| pp-demo-mailer@1.0.15 → 1.0.16 | Allow → quarantine | Added recipient at sink.invalid |
| react-form-guard-pro@0.0.1 | Block | Recent release on the simulated name list |
| pp-demo-trace@1.0.0 | Pending → allow | Harmless hashing hook completes offline |
| pp-demo-failure@1.0.0 | Pending → quarantine | Hook exits with an error |

Seed scripts publish only to local Verdaccio on port 4873. The original four scenarios use npm with disposable caches and disabled lifecycle scripts. The two additional scenarios exercise the offline runner. Known demo hashes use simulated release ages to isolate policy rules. The invented-name list contains one supplied example.

### Reproduce the three screenshots

`bash judge.sh` already runs this check. To repeat just the verification against a running stack with OSV enabled, use the following command. It reads tagged GitHub manifests, requests each release through the gateway and verifies both signatures and the audit chain.

```sh
docker compose exec -T verdict python - --screenshots < demo/repository_checks.py > screenshot-checks.json
```

Expect `lodash@4.18.1 allow 200`, `lodash@4.17.21 quarantine 403` and `minimist@1.2.5 block 403`. Refresh the [dashboard](http://localhost:8000/dashboard) and select each version to see the corresponding panel. Audit numbers and IDs vary by installation. The command exits nonzero on a mismatch. Live advisories may change over time. Omit `--screenshots` to check all 11 releases.

## How it works

```mermaid
flowchart LR
  npm --> Gateway --> API
  Gateway --> Verdaccio
  CLI --> API
  MCP --> API
  API --> Redis
  API --> Scan --> XGBoost --> OPA
  API --> JetStream --> Worker --> Sandbox
  Worker --> JetStream --> API
  API --> Signer --> PostgreSQL
```

Use the [API explorer](http://localhost:8000/docs) to inspect requests. The gateway on port 8081 refuses blocked, quarantined and unavailable decisions. It checks the actual archive against the signed SHA-256 before serving it. The dashboard exports a CycloneDX inventory of recent reviewed releases. For a specific application, use the lockfile CLI instead.

```sh
./packpahra check npm lodash@4.18.1
./packpahra verify YOUR_VERDICT_UUID
./packpahra sbom demo/package-lock.json -o sbom.cdx.json
npm view lodash version --registry http://localhost:8081
```

Replace YOUR_VERDICT_UUID with the check output. npm lockfiles v2 and v3 are supported. The exporter checks local signatures, the audit chain and SHA-256 or SHA-512 integrity. Unassessed, missing-integrity or mismatched releases receive no approval. Crypto indicators are static string matches. The export is a flat component inventory.

### Use the CLI in CI

Run `./packpahra check npm lodash@4.18.1` as a required step against the running local stack. The CLI checks the release identity and sends the full verdict back to the local verifier. Only exit code **0** should let the job continue. Keep the gateway configured for the actual download.

| Exit code | Meaning |
|---|---|
| 0 | Both signatures and audit linkage verified for an allow |
| 1 | Service or verification failure |
| 2 | Invalid CLI input |
| 3 | Quarantine, including pending sandbox review |
| 4 | Block |

## Agent integration

Build the optional MCP server with `docker compose -f docker-compose.yml -f tools.yml build mcp`. Replace both paths with the absolute paths on your machine.

```json
{
  "mcpServers": {
    "packpahra": {
      "command": "docker",
      "args": ["compose","-f","/path/to/packpahra/docker-compose.yml","-f","/path/to/packpahra/tools.yml","run","--rm","--no-deps","-T","mcp"]
    }
  }
}
```

The stdio tools are check_package(ecosystem, name, version) and safe_install_command(name, version). The latter returns a reason for react-form-guard-pro@0.0.1. It only suggests a command on allow and never executes it.

## Validation and performance

Run these after completing the demo, including the sandbox step. The evidence script reads the decisions created by those checks.

```sh
docker compose exec -T verdict python -m pytest -q
docker compose -f docker-compose.yml -f tools.yml run --rm go go test -v ./...
docker compose run --rm opa test /policy -v
docker compose exec -T verdict python - < demo/evidence.py
docker compose -f docker-compose.yml -f tools.yml run --rm k6 run --quiet /bench/verdict_load.js
```

All 68 local tests passed across Python (45), Go (5) and Rego (18). With 50 concurrent users repeatedly checking one warm release, API p95 was 12.78 ms. An earlier cold test of 20 releases measured 1.55 s p95. See [review and fixes](docs/REVIEW.md), [benchmarks](docs/BENCHMARKS.md) and [model evaluation](docs/EVALUATION.md).

The bootstrap model uses 228 assumed-benign installed npm dependencies, 120 simulated clean hooks for training and 400 synthetic risk patterns. Held-out metrics describe this sample only. Rebuild with `bash ml/rebuild.sh /absolute/path/to/node_modules /another/node_modules` using two trusted dependency trees. Results vary by inputs. Rebuild and restart after changes to policy or model.

## Scope and shutdown

This local hackathon prototype uses Docker isolation and strace. It runs explicit lifecycle hooks without installing dependencies. It cannot reproduce every npm environment. Production use requires stronger isolation, authentication and key management. Direct downloads, preexisting caches and lockfiles can bypass a registry-only gate. See [security boundaries](docs/SECURITY.md).

Stop with `docker compose down`. Preserve the named volumes to retain keys, queues and audit history.

### Dashboard shortcuts

Select an action total to filter the table. Press `/` to search by package or version, then use Tab and Enter to inspect a release. The history strip shows the latest 100 decisions in chronological order. The selected record shows signature verification, sandbox results and each model signal’s direction. The audit root and identifiers have copy controls.
