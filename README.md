# PackPahra

[![Launch PackPahra](https://img.shields.io/badge/Launch%20PackPahra-Open%20dashboard-3fe0a2?style=for-the-badge)](https://packpahra.vercel.app/)

**[Open the public dashboard](https://packpahra.vercel.app/)** · No login, installation or Docker required.

[Watch the narrated demo · 3:52](https://packpahra.vercel.app/demo)

Under **Try a live example**, click any button to run a fresh registry and OSV check. No typing required.

| Button | Release | What to look for |
| --- | --- | --- |
| 🟢 **Allow** | `lodash@4.18.1` | No blocking advisory in the metadata check |
| 🟡 **Quarantine** | `urllib3==1.26.4` | High-severity advisory requiring review |
| 🔴 **Block** | `minimist@1.2.5` | Critical advisory |

The labels describe expected outcomes. Each click uses current data, so results can change. If the registry is unreachable, the dashboard identifies the saved example. An incomplete OSV check cannot produce an allow.

Select any of the six captured gateway results to inspect its evidence. **Export SBOM** downloads the session inventory. **Reset demo** clears live lookups and restores the six examples.

Only check public packages. Your browser sends the name and version to npm or PyPI and OSV. Live results screen registry metadata and advisories, and hold unknown severities for review. They are unsigned and may differ from the captured examples. Use the **One command for judges** section below for archive inspection, npm model scoring, sandbox tests, signing and install enforcement.

**A self-hosted security gate for npm archives and supported PyPI wheels requested by developers, CI and AI agents.**

ActTrident AI Hackathon 2026 · Software Supply Chain Security & Policy Enforcement · [Round 1 proposal compared with the working build](docs/ROUND1.md)

An install hook can run before anyone has read the source. PackPahra checks the exact release before handing over a tarball. Even a low-scoring package can be quarantined when a version diff finds a new recipient. The full gateway signs each decision with Ed25519 and ML-DSA-65.

## Demo video

**[Play the walkthrough in your browser](https://packpahra.vercel.app/demo)** · [Download MP4](https://raw.githubusercontent.com/ayushkumar2067-hub/packpahra/main/docs/PackPahra.mp4?v=voice2) · [Read the transcript](docs/TRANSCRIPT.md)

The walkthrough runs **3:52** and includes an English AI voiceover. Press Play or select a chapter to start with sound. Use the player’s caption control for the full narration.

| Time | What to look for |
|---|---|
| 0:00 | Open the GitHub README and launch the public dashboard |
| 0:16 | Allow · Check `lodash@4.18.1` and read the live result |
| 0:27 | Quarantine · Inspect the high-severity advisory for `urllib3==1.26.4` |
| 0:38 | Block · Inspect the critical advisory for `minimist@1.2.5` |
| 0:49 | Compare the three live results with the saved examples |
| 1:00 | Switch from live advisory screening to the full gateway |
| 1:07 | Clone the public repository and run `bash judge.sh --extended` |
| 1:40 | npm dashboard · Lodash 4.18.1 allowed, Lodash 4.17.21 quarantined and Minimist 1.2.5 blocked |
| 2:16 | PyPI dashboard · idna 3.10 allowed, urllib3 1.26.4 quarantined and Django 2.2.1 blocked |
| 2:52 | Live PyPI check of a known project and an invented name, followed by the saved watchlist entry |
| 3:09 | Simulated registration · compare policy decisions for 10-day-old and 40-day-old releases |
| 3:22 | Sandbox probe · verify denied sockets, resource limits and unprivileged execution |
| 3:44 | Team credits and AI disclosure |

The first minute shows a signed-out browser running live registry and OSV checks. At 1:00, the video switches to the full Docker workflow with a condensed terminal replay and dashboard captures from the same fresh clone. Match the six verdict IDs to the [npm report](docs/demo-run.json) and [PyPI report](docs/wheel-checks.json). The [terminal transcript](docs/demo-terminal.txt) includes the extra commands used to show the live name lookup, individual watchlist tests and sandbox probe. The registration is simulated. No package was published.

[Architecture](docs/ARCHITECTURE.md) · [Security and privacy](docs/SECURITY.md) · [Latest test results](docs/defence-checks.txt) · [Benchmark log](docs/validation.txt) · [Signed fixture evidence](docs/evidence.json) · [Benchmarks](docs/BENCHMARKS.md) · [Sample SBOM](docs/example.cdx.json) · [AI and open-source disclosure](docs/AI_USAGE.md)

## One command for judges

The [public dashboard](https://packpahra.vercel.app/) works on its own. Follow these steps to reproduce the complete stack.

Start Docker with Compose v2 or later. If you need the source, clone it first.

```sh
git clone https://github.com/ayushkumar2067-hub/packpahra.git
cd packpahra
```

From the repository root, run the command shown in the video.

```sh
bash judge.sh --extended
```

This starts all nine services, checks three npm releases and three PyPI wheels, tests the watchlist with simulated registration data and verifies hook restrictions in a disposable sandbox. Keep ports 4873, 8000 and 8081 free. The build and live checks require internet access to GitHub, npm, OSV, PyPI and files.pythonhosted.org. Docker supplies Python and Node.js.

Look for **PASS 6/6** and open the [dashboard](http://localhost:8000/dashboard). Select a release to inspect its signed verdict. The command writes `screenshot-checks.json` and `wheel-checks.json` and leaves the stack running. Stop with `docker compose down`.

For a shorter npm-only check, use `bash judge.sh` and look for **PASS 3/3**. A mismatch or unavailable service returns a nonzero exit code. The judge client waits up to seven minutes for each wheel response while the service downloads and inspects it. Advisories can change. Check the terminal output before relying on an earlier report.

If a wheel check times out, the server may still be downloading the file. Two active downloads occupy both inspection slots. Let them finish before retrying. On a dedicated local demo stack, `docker compose restart verdict` frees the slots by interrupting all in-flight verdict requests. Then rerun `bash judge.sh --extended`.

### Python wheel results

| PyPI release | Gateway decision | What the check verifies |
|---|---|---|
| `idna==3.10` | Allow · HTTP 200 | The downloaded wheel matches the SHA-256 in the index and signed decision. |
| `urllib3==1.26.4` | Quarantine · HTTP 403 | A high severity advisory holds the wheel for review. |
| `Django==2.2.1` | Block · HTTP 403 | Critical advisories deny the download. |

Both denials return JSON with a verdict ID. The script verifies both signatures, the audit chain and the mixed npm/PyPI inventory. [Recorded Python results](docs/wheel-checks.json) · [Live test script](demo/python_checks.py)

## npm dashboard examples

We checked **11 npm releases from eight GitHub projects**. The gateway served eight, held two for review and blocked one. Each dashboard screenshot shows the signed audit entry. Select an image to read it at full size.

| Passed · Allow | Flagged · Quarantine | Blocked · Block |
|---|---|---|
| [![Allowed lodash 4.18.1, audit entry 106](docs/passed.jpg)](docs/passed.jpg) | [![Quarantined lodash 4.17.21, audit entry 126](docs/flagged.jpg)](docs/flagged.jpg) | [![Blocked minimist 1.2.5, audit entry 123](docs/blocked.jpg)](docs/blocked.jpg) |
| **`lodash@4.18.1`** | **`lodash@4.17.21`** | **`minimist@1.2.5`** |
| HTTP 200 · The download matched the signed SHA-256. | HTTP 403 · A high severity advisory held the release for review. | HTTP 403 · A critical advisory triggered a denial. |

Both signatures and the audit chain verified for all 11 decisions. These results apply to the exact releases tested. An allow means no policy rule stopped that download.

[All 11 results and reproduction steps](docs/REVIEW.md) · [Machine-readable evidence](docs/repository-checks.json)

## From Round 1 to the working prototype

The Round 1 proposal asked how a team could check a dependency chosen by an AI coding agent before its install scripts run. The prototype enforces decisions for npm archives through the Go gateway and supported Python wheels through a local pip index. The CLI and MCP tools let developers and agents check a version first. Direct downloads and existing client caches can bypass the gateway.

| Round 1 goal | What judges can verify today | Remaining work |
|---|---|---|
| Gate package installs | npm proxy, PyPI wheel index, CLI with CI exit codes and three MCP tools | Native wheels, source builds, a dedicated CI action and enforcement outside the configured registry |
| Detect invented names and risky changes | MCP suggestion checks, persistent missing-name monitoring, OSV, npm release diffs and name similarity | Independent multi-model research, human review workflow and reporting to OSV |
| Explain the decision | The npm XGBoost model uses 13 inputs. The dashboard shows the five largest SHAP contributions and the rules that fired. | Reviewer feedback, real-world evaluation and local language-model explanations |
| Inspect install hooks | A worker consumes NATS jobs and sends hooks to an offline Docker runner with strace, a hook-specific seccomp filter and resource limits. The original and follow-up verdicts stay linked. | gVisor, Falco and independently scaled worker pools |
| Prove what was checked | Ed25519 and ML-DSA-65 signatures, a hash chain, a Merkle root and a CycloneDX 1.6 inventory | Signing the entire SBOM, a separate cryptographic inventory and external audit checkpoints |

**What the build adds beyond the core MVP.** The judge script compares real gateway responses with signed decisions. It checks the downloaded bytes on allow and the returned verdict ID on denial. The extended demo also shows the same package changing from allow to quarantine when a new recipient appears, plus a failed sandbox run that stays quarantined.

**How to read the evidence.** All three dashboard examples show a model score near 0.2%. The policy distinguishes them using advisory severity. The warm API met the proposed latency and throughput targets for one repeated release. The [benchmark](docs/BENCHMARKS.md) and [model evaluation](docs/EVALUATION.md) explain why those figures cannot establish production capacity or real-world detection rates.

[Slide-by-slide comparison, measurements and production gaps](docs/ROUND1.md)

## Team and AI disclosure

Adwitya Xavier Majhi, Ayush Kumar and Sashanth S R developed the original PackPahra concept, selected the problem and designed the approach presented in the project brief. Our design brings install-time enforcement, agent checks, release comparisons and independently checkable signatures into one workflow.

We used OpenAI Codex extensively to implement the design, generate fixtures and tests, train and evaluate the prototype model, debug the services, run benchmarks, and prepare documentation and the video. Claude Code later refreshed the dashboard theme, accessibility and keyboard navigation, and reviewed this README. XGBoost scores releases at runtime. OPA makes the policy decision. [Detailed disclosure](docs/AI_USAGE.md)

## Optional extended demo

Use Git, Bash, curl 7.71+, Docker Desktop with Compose v2 or later, Node.js 20+ and npm. Start Docker and make sure local ports 4873, 8000 and 8081 are free. The build and live checks need internet access. On Apple Silicon, Docker Desktop may use amd64 emulation for OPA.

If you already ran either judge command, skip this setup block and continue with the seed script. For manual setup, the health check retries while the API starts.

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

Both judge commands already run this npm check. To repeat just the verification against a running stack with OSV enabled, use the following command. It reads tagged GitHub manifests, requests each release through the gateway and verifies both signatures and the audit chain.

```sh
docker compose exec -T verdict python - --screenshots < demo/repository_checks.py > screenshot-checks.json
```

Expect `lodash@4.18.1 allow 200`, `lodash@4.17.21 quarantine 403` and `minimist@1.2.5 block 403`. Refresh the [dashboard](http://localhost:8000/dashboard) and select each version to see the corresponding panel. Audit numbers and IDs vary by installation. The command exits nonzero on a mismatch. Live advisories may change over time. Omit `--screenshots` to check all 11 releases.

## How it works

```mermaid
flowchart LR
  npm --> Gateway --> API
  pip --> SimpleIndex --> API
  SimpleIndex --> PyPI
  API --> Watchlist --> PostgreSQL
  Gateway --> Verdaccio
  CLI --> API
  MCP --> API
  API --> Redis
  API -->|npm| Scan --> XGBoost --> OPA
  API -->|PyPI| Wheel[Wheel inspection] --> OPA
  API --> JetStream --> Worker --> Sandbox
  Worker --> JetStream --> API
  OPA --> Signer --> PostgreSQL
```

Use the [API explorer](http://localhost:8000/docs) to inspect requests. In the full gateway, a critical or malicious OSV advisory blocks a release and a high-severity advisory holds it for review. Moderate, low and unlabeled advisories appear in the signed verdict but do not stop the download on their own. The public dashboard is stricter here and holds unlabeled advisories for review. The gateway on port 8081 refuses blocked, quarantined and unavailable decisions. It checks the actual archive against the signed SHA-256 before serving it. The dashboard exports a CycloneDX inventory of recent reviewed releases. For a specific application, use the lockfile CLI instead.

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

## Python packages

In the dashboard, enter `idna==3.10` for a Python wheel or `lodash@4.18.1` for npm. These commands check the signed decision and download an allowed wheel into a temporary folder in the verdict container. No package installation is needed.

```sh
./packpahra check pypi idna==3.10
docker compose exec -T verdict python -m pip download --disable-pip-version-check --no-deps --no-cache-dir --only-binary=:all: --index-url http://localhost:8000/simple/ idna==3.10 -d /tmp/packpahra-demo
```

For a host pip client use `http://127.0.0.1:8000/simple/` as the sole index. Extra indexes, direct URLs and caches can bypass the gate. The example checks a single artifact with dependencies disabled. An ordinary resolver may choose another available version after a denial.

The index supports Python 3 wheels tagged with ABI `none` and platform `any`. It omits yanked files and excludes source distributions and native wheels. The service verifies the exact file, inspects the ZIP in memory and applies OSV, release age, watchlist and wheel rules. Startup hooks and suspected executable files trigger review. The dashboard displays **Policy** for Python releases because the npm model has no Python training data. No Python package code runs during inspection. The dashboard inventory covers both registries. Lockfile export remains npm-only.

## Missing agent suggestions

MCP release checks automatically look up the public project name first. You can also check just a name and inspect the local watchlist.

```sh
./packpahra suggest pypi idna
./packpahra suggest npm lodash
curl -fsS http://127.0.0.1:8000/v1/suggestions
```

Only use public names. A confirmed project-level miss enters PostgreSQL and returns `missing`. A miss on a specific version, a timeout or a rate limit does not add a name. The monitor polls up to ten due names per minute, with at least 15 minutes between scheduled checks. A repeat suggestion rechecks immediately. A watched project that appears returns `appeared`. Both watch states and local fixtures give CLI exit 3. An unexpected status or name mismatch gives exit 1. A `present` result establishes existence only.

For a previously missing name, policy blocks releases younger than 30 days and holds older ones for review. A missing name can also be a typo. The observation alone cannot establish whether an AI invented it or whether a publisher is malicious. The tool observes submitted suggestions and never publishes packages or submits allegations to OSV.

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

The stdio tools are `check_suggestion(ecosystem, name)`, `check_package(ecosystem, name, version)` and `safe_install_command(name, version)`. The first two take `npm` or `pypi`. For a signed release the agent checks the requested identity and asks the local verifier to validate both signatures and the audit chain. The last tool suggests an npm command only after a verified allow and never executes it. A missing project has no signed artifact verdict because no archive exists.

## Validation and performance

After either judge command, run the full test suites and warm API benchmark. The extended command already runs the ecosystem tests, so they count only once in the total.

```sh
docker compose exec -T verdict python -m pytest -q
docker compose -f docker-compose.yml -f tools.yml run --rm go go test -v ./...
docker compose run --rm opa test /policy -v
docker compose -f docker-compose.yml -f tools.yml run --rm --build -T mcp python - < mcp_server/test_server.py
bash ml/reproduce.sh
docker compose -f docker-compose.yml -f tools.yml run --rm k6 run --quiet /bench/verdict_load.js
```

To reproduce the [fixture evidence](docs/evidence.json), first complete the **Optional extended demo** above, including the two offline hook traces. The six public releases in the judge command do not create these local fixture records.

```sh
docker compose exec -T verdict python - < demo/evidence.py
```

All [125 local tests](docs/defence-checks.txt) passed across the Python service and CLI (91), Go (5), Rego (23) and MCP (6). In the [16 December benchmark](docs/validation.txt), with 50 concurrent users repeatedly checking one warm release, API p95 was 15.75 ms. An earlier cold test of 20 releases measured 1.55 s p95. See [review and fixes](docs/REVIEW.md), [benchmarks](docs/BENCHMARKS.md) and [model evaluation](docs/EVALUATION.md).

The bootstrap model uses 228 assumed-benign installed npm dependencies, 120 simulated clean hooks for training and 400 synthetic risk patterns. Held-out metrics describe this sample only. Run `bash ml/reproduce.sh` after setup to retrain in a disposable container and compare the model and feature list byte for byte. The [numeric reference sample](ml/reference.json) contains only feature vectors and labels. The [evaluation](docs/EVALUATION.md) also excludes repeated vectors in a separate check.

To train a different model and replace the local artifacts, rebuild with `bash ml/rebuild.sh /absolute/path/to/node_modules /another/node_modules` using two trusted dependency trees. Results vary by inputs. Rebuild and restart after changes to policy or model.

## Scope and shutdown

This local hackathon prototype uses Docker isolation and strace. It runs explicit lifecycle hooks without installing dependencies. It cannot reproduce every npm environment. Production use requires stronger isolation, authentication and key management. Direct downloads, preexisting caches and lockfiles can bypass a registry-only gate. See [security boundaries](docs/SECURITY.md).

Stop with `docker compose down`. Preserve the named volumes to retain keys, queues and audit history.

### Local dashboard shortcuts

Select an action total to filter the table. Press `/` to search by package or version. In the list, use the up and down arrow keys to move the selection, Enter to move focus to the selected record and Escape to return to the list. The search term and action filter stay in the address bar, so a filtered view survives a reload and can be shared, for example `http://localhost:8000/dashboard?action=block`. On a phone the record opens below the list, with **Back to list** at the top. The history strip shows the latest 100 decisions in chronological order. The selected record shows signature verification, sandbox results and each model signal’s direction. The audit root and identifiers have copy controls.

The interface uses a dark charcoal theme with an emerald accent. Green, amber and red always mean allow, quarantine and block. All text meets the WCAG AA contrast level, and most of it exceeds 7:1. Controls are at least 44 px tall and the layout honours reduced-motion settings.

### Redeploy the public dashboard

The public dashboard at [packpahra.vercel.app](https://packpahra.vercel.app/) is a static export of the [hosted build](hosted/). It needs no server, database or environment variables. Rebuild it after any change to `verdict/app/dashboard.html` or `verdict/app/ui/`, then deploy the folder with the Vercel CLI:

```sh
python3 hosted/build.py /tmp/packpahra-worker.mjs
python3 hosted/static.py /tmp/packpahra-worker.mjs /tmp/packpahra
cd /tmp/packpahra && npx vercel deploy --prod
```

The export writes a `vercel.json` with the same content security policy and headers as the Cloudflare Worker in `hosted/worker.mjs`, which still works as an alternative host.
