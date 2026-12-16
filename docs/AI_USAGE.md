# Team contribution and use of AI

The project concept, problem selection, proposed architecture and demonstration scenarios came from the PackPahra team’s brief. The team members are Adwitya Xavier Majhi, Ayush Kumar and Sashanth S R.

OpenAI Codex translated that design into the working prototype. Its contributions included substantial code generation across the Go proxy, Python services, Docker configuration, policy, queue, sandbox, CLI, dashboard and MCP server. It also helped create the inert fixtures, generate synthetic training features, train and evaluate XGBoost, run local tests and benchmarks, diagnose false positives, and prepare documentation and the captioned walkthrough.

The video presents recorded local results as a visual replay. The evidence file summarizes a particular run. Verdict UUIDs and Merkle roots will differ on other installations. The project uses XGBoost and deterministic OPA rules at runtime. No hosted generative model receives package source for a verdict.

Dependencies appear in verdict/requirements.txt, the service Dockerfiles and the Compose files. The Go gateway uses the standard library.

The dashboard redesign drew on Hallmark, Taste Skill, Vercel’s Web Interface Guidelines and VoltAgent’s design reference collection. Codex implemented the layout and controls in local HTML, CSS and JavaScript and tested the rendered dashboard at desktop, tablet and phone widths. The running application does not need these design tools or a third-party design API.

Codex also assisted with a follow-up code review and regression checks using the tagged manifests of eight GitHub projects, their npm releases and published OSV advisory metadata. The review is documented in docs/REVIEW.md.
