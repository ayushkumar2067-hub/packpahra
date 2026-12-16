# Team contribution and use of AI

The project concept, problem selection, proposed architecture and demonstration scenarios came from the PackPahra team’s brief. The team members are Adwitya Xavier Majhi, Ayush Kumar and Sashanth S R.

OpenAI Codex translated that design into the working prototype. Its contributions included substantial code generation across the Go proxy, Python services, Docker configuration, policy, queue, sandbox, CLI, dashboard and MCP server. It also helped create the inert fixtures, generate synthetic training features, train and evaluate XGBoost, run local tests and benchmarks, diagnose false positives, and prepare documentation and the captioned walkthrough.

The [demo](PackPahra.mp4) opens with a signed-out Chrome recording of the public GitHub README at commit `1cb020b` and the deployed website. Codex used Playwright to click the launch link and all three live examples, checked their results, highlighted the pointer, adjusted playback timing and added captions. The public website returned unsigned metadata checks.

The full gateway segment starts at 1:00 and uses a timed replay of commands and output from a public clone of commit `7200691`. We condensed Docker logs, used cached build layers and started with empty application volumes. The six dashboard captures, [npm report](demo-run.json), [wheel report](wheel-checks.json) and [terminal transcript](demo-terminal.txt) come from that run. The PyPI lookup for the invented name used the live registry. Temporary test tables simulated registration. The isolation test used a disposable container. Codex prepared the captions and assembled the walkthrough. The README screenshots and [extended fixture evidence](evidence.json) are separate runs. Verdict IDs and audit roots vary. The project uses XGBoost and deterministic OPA rules at runtime. No hosted generative model receives package source for a verdict.

## English narration

Codex scripted the [voiceover](TRANSCRIPT.md) to follow the captured actions. We generated the speech locally with the [Kokoro model](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX) and the bundled `af_heart` voice using `kokoro-js` 1.2.1. The narrator is synthetic. FFmpeg normalized the audio and added it to the original 1080p video. The web player includes optional timed captions.

## Open-source components, tools and external data

| Role | What we used |
|---|---|
| Gateway and registry | Go standard library for HTTP forwarding and hashing, Verdaccio for local npm metadata and archives |
| Assessment | Python, FastAPI and Uvicorn for the API, HTTPX for requests, RapidFuzz for name matching, NumPy and XGBoost for model features and scores, Open Policy Agent for Rego rules |
| Storage and verification | PostgreSQL and Psycopg for audit records, Redis for caching, cryptography for Ed25519 and pqcrypto for ML-DSA-65 |
| Dynamic review | Docker Compose for local services, NATS JetStream for jobs, Node.js and strace for offline hook observation |
| Developer interfaces | Typer for the CLI, MCP Python SDK for agent tools and CycloneDX for the inventory format |
| Testing and media | pytest, Go tests, OPA tests, npm, k6, browser automation, Pillow for title and caption graphics and FFmpeg for video encoding |
| Public data | GitHub release manifests, npm registry archives and OSV advisory metadata. The comparison uses public releases without running their install scripts. |

See [Python dependencies](../verdict/requirements.txt), [service images](../docker-compose.yml), [optional tools](../tools.yml) and the Dockerfiles in each service directory for versions and build details.

## Design and review

The dashboard redesign drew on Hallmark, Taste Skill, Vercel’s Web Interface Guidelines and VoltAgent’s design reference collection. Codex implemented the layout and controls in local HTML, CSS and JavaScript and tested the rendered dashboard at desktop, tablet and phone widths. The running application does not need these design tools or a third-party design API.

A later revision used Anthropic’s Claude Code to audit the dashboard against the same references and to refresh it. It replaced the blue-tinted palette with charcoal neutrals, an emerald accent and soft ambient gradients, while keeping green, amber and red for allow, quarantine and block. It also raised text to at least 12 px, limited font weights to three and enlarged controls to 44 px. Other changes include a reduced-motion path, a visible label for the release field on phones, list navigation with the arrow keys, shareable filter URLs, a structured empty state and clearer error messages. Claude Code checked the result at 1440 px and 375 px in a browser, rebuilt the hosted dashboard bundle and reviewed the README against the code. The README screenshots and the demo video predate this revision and show the earlier palette.

Codex also assisted with a follow-up code review and regression checks using the tagged manifests of eight GitHub projects, their npm releases and published OSV advisory metadata. The review is documented in docs/REVIEW.md.

Codex helped implement the PyPI index and wheel checks, persistent suggestion monitoring, sandbox restrictions and their tests. These additions use PyPI metadata, Python packaging for name and wheel parsing, the standard ZIP and email libraries for inspection, and Alpine libseccomp for hook restrictions. The monitor checks submitted public suggestions against npm or PyPI. It does not use a hosted model to generate names.

Codex also helped review the agent and CLI checks, add regression tests, and reproduce the training run. The numeric reference data stores 13 features and one binary label per row. It omits dependency names, file paths and source code. The training script generates the extra clean hooks from a fixed seed. The reference data uses the same pattern generator for both sides of the random split, so its accuracy cannot predict performance on new threats.
