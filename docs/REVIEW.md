# PackPahra review • 16 December 2026

## What the live checks found

Before the changes, the gateway’s decision service allowed minimist 1.2.5, lodash 4.17.20 and lodash 4.17.21 even though OSV returned critical or high severity advisories. The policy only considered primary identifiers beginning with MAL-. The new default blocks MAL records and critical advisories, quarantines high advisories and holds a release when an enabled OSV lookup fails or returns incomplete data. Other severity labels are recorded for review. Severity uses OSV’s database_specific.severity label. The model score is separate from these rules.

The old lodash 4.17.21 example now produces a quarantine. The walkthrough, checks and benchmark use 4.18.1 as the allowed release. Historical signed records remain unchanged, including the old policy’s decisions.

## Findings and fixes

These 16 findings group related symptoms by underlying cause. They include review findings covered by local test fixtures as well as observed live failures. They are not 16 independently discovered security vulnerabilities.

| # | Problem | Change |
|---|---|---|
| 1 | OSV discarded severity and MAL aliases, allowing affected versions | Preserve active advisory IDs, check aliases and apply OPA severity rules. Update outdated demo baseline. |
| 2 | The demo name prefix or a watchlisted name silently skipped OSV | Exempt only known fixture archive hashes when OSV is enabled. |
| 3 | Failed, partial or malformed OSV replies could lead to approval or an exception | Treat these as unavailable and quarantine. Explicit offline mode remains configurable. |
| 4 | Configuration changes could reuse cached decisions or old pending assessments | Include registry, lists, demo metadata and advisory settings in the key. Hold stale follow-ups. |
| 5 | Cache verification did not validate the unsigned audit reference | Compare cached decisions against the persisted record before reusing them. |
| 6 | Gateway and API accepted malformed release versions | Validate exact SemVer syntax on both paths, including prerelease and build identifiers. |
| 7 | Missing releases and invalid archives caused generic server errors | Return a structured 404, 422 or 502 depending on the failure. |
| 8 | Static inspection accepted archive roots the offline runner rejected | Enforce the package directory and validate the package manifest and script types. |
| 9 | A native build without explicit lifecycle scripts could pass unnoticed | Hold implicit binding.gyp builds for manual review. |
| 10 | Version comparisons counted unchanged lines in modified scripts as new | Count only inserted and replaced lines. |
| 11 | Gateway trusted an allow for a different package identity | Require matching ecosystem, name, version and archive hash. |
| 12 | Incomplete trace results could be treated as a successful run | Require a shell observation and both boolean signals for completed traces. |
| 13 | A midrange score could queue an empty trace without a hook | Quarantine midrange releases through policy and queue only explicit hooks. |
| 14 | Multiple incompatible lockfile digests for one algorithm used the last value | Mark the integrity ambiguous and omit approval. |
| 15 | Malformed CLI input and HTTP errors could produce a traceback | Report input and service errors with nonzero exit status. |
| 16 | Editing the release while a dashboard check was pending could display a result beside another name | Keep the submitted input read-only until the check finishes. Show advisory IDs in the selected record. |

## Eight public projects, eleven releases

The [machine-readable results](repository-checks.json) contain manifest blob IDs, signed verdict identifiers, advisory IDs, archive hashes and verification results. Each row uses a tagged GitHub package.json, checks the Git blob SHA and matches the package name and version to the published npm release. The harness checks for install hooks, requests the tarball through the Go gateway and verifies both signatures and audit linkage. It compares every HTTP 200 body against the signed SHA-256 and checks every 403 verdict ID. No third-party test suites or install scripts run.

| GitHub project | Release | Decision | HTTP |
|---|---|---|---|
| [chalk/chalk](https://github.com/chalk/chalk/blob/v5.4.1/package.json) | chalk@5.4.1 | allow | 200 |
| [sindresorhus/escape-string-regexp](https://github.com/sindresorhus/escape-string-regexp/blob/v5.0.0/package.json) | escape-string-regexp@5.0.0 | allow | 200 |
| [sindresorhus/p-limit](https://github.com/sindresorhus/p-limit/blob/v6.2.0/package.json) | p-limit@6.2.0 | allow | 200 |
| [vercel/ms](https://github.com/vercel/ms/blob/2.1.3/package.json) | ms@2.1.3 | allow | 200 |
| [uuidjs/uuid](https://github.com/uuidjs/uuid/blob/v11.1.1/package.json) | uuid@11.1.1 | allow | 200 |
| [tj/commander.js](https://github.com/tj/commander.js/blob/v12.1.0/package.json) | commander@12.1.0 | allow | 200 |
| [lodash/lodash](https://github.com/lodash/lodash/blob/4.17.20/package.json) | lodash@4.17.20 | quarantine | 403 |
| [minimistjs/minimist](https://github.com/minimistjs/minimist/blob/v1.2.5/package.json) | minimist@1.2.5 | block | 403 |
| [minimistjs/minimist](https://github.com/minimistjs/minimist/blob/v1.2.8/package.json) | minimist@1.2.8 | allow | 200 |
| [lodash/lodash](https://github.com/lodash/lodash/blob/4.17.21/package.json) | lodash@4.17.21 | quarantine | 403 |
| [lodash/lodash](https://github.com/lodash/lodash/blob/4.18.1/package.json) | lodash@4.18.1 | allow | 200 |

GitHub Advisory Database references include [Minimist](https://github.com/advisories/GHSA-xvch-5gv4-984h), [Lodash before 4.17.21](https://github.com/advisories/GHSA-35jh-r3h4-6jhm) and [Lodash including 4.17.21](https://github.com/advisories/GHSA-r5fr-rjxr-66jc). A flag applies to the release tested. It makes no claim about the current repository, its maintainers or malicious intent. Matching names and versions does not establish source-to-binary provenance. An allow means no current rule fired. This small sample cannot establish a real-world detection rate.

To reproduce, start the stack with OSV enabled, then run from the project root.

```sh
docker compose exec -T verdict python - < demo/repository_checks.py > /tmp/packpahra-checks.json
```

The command exits nonzero for an unexpected result. The test uses live GitHub, npm and OSV data. Review changes in advisories before updating expectations.
