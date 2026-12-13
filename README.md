# SmartProBono Counsel

**Open legal intelligence. Research. Review. Draft. Collaborate.**

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Development preview](https://img.shields.io/badge/status-development%20preview-orange.svg)](https://github.com/BTheCoderr/SmartProBonoCounsel/pull/5)

[Explore the source](https://github.com/BTheCoderr/SmartProBonoCounsel/tree/fix/local-vector-storage) · [Frontend preview](https://bthecoderr.github.io/SmartProBonoCounsel/) · [Contribute](CONTRIBUTING.md) · [Roadmap](https://github.com/BTheCoderr/SmartProBonoCounsel/blob/fix/local-vector-storage/ROADMAP.md)

## Open-source legal AI, on infrastructure you control

Counsel is an independently maintained, self-hostable legal AI workspace for legal professionals, legal aid organizations, researchers, students and developers. Its source code is available under the OSI-approved Apache License 2.0.

| Workspace | Capability in development |
| --- | --- |
| Research | Source-backed research, document retrieval and citation evidence |
| Documents | Upload, indexing, semantic search and document organization |
| Contracts | Review, compare and draft contracts; tabular review |
| Drafting & workflows | Document drafting, repeatable review and research workflows |
| Matters | Workspace organization, access controls and collaboration |
| Patent Studio | Invention disclosure, claim mapping, manual prior-art and Office Action workbenches; stored MPEP search |

Some capabilities are inherited from CaseCite. Counsel-specific work and verification status are documented in the [changelog](https://github.com/BTheCoderr/SmartProBonoCounsel/blob/fix/local-vector-storage/CHANGELOG.md) and [release evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/blob/fix/local-vector-storage/docs/community-release-evidence.md). Not every feature has been validated with live providers or production workloads.

## Try the project

- [Frontend preview](https://bthecoderr.github.io/SmartProBonoCounsel/) — interface only; no working hosted application backend is promised.
- [Public application source](https://github.com/BTheCoderr/SmartProBonoCounsel/tree/fix/local-vector-storage) — the complete development tree is on `fix/local-vector-storage` while [PR #5](https://github.com/BTheCoderr/SmartProBonoCounsel/pull/5) is undergoing release review.
- [Installation and configuration](https://github.com/BTheCoderr/SmartProBonoCounsel/blob/fix/local-vector-storage/docs/deployment.md) — Docker, PostgreSQL, Redis and configurable AI providers.
- [Development setup](https://github.com/BTheCoderr/SmartProBonoCounsel/blob/fix/local-vector-storage/CONTRIBUTING.md) — Python backend, React frontend, tests and contribution workflow.

To inspect the source locally:

```bash
git clone --branch fix/local-vector-storage https://github.com/BTheCoderr/SmartProBonoCounsel.git
cd SmartProBonoCounsel
```

Follow the deployment guide before starting a local instance. Use fictional data only while evaluating the development preview. Never commit credentials or expose a development instance to the public internet.

## Architecture

React / TypeScript frontend → Python / FastAPI backend → PostgreSQL, Redis and persistent document/vector storage. AI providers are configurable; model inference and embedding services may have separate costs and data-handling terms. See [data flows](https://github.com/BTheCoderr/SmartProBonoCounsel/blob/fix/local-vector-storage/docs/subprocessors.md).

## Release readiness

The first Community Edition release is in review, not published. The latest verified engineering evidence includes passing [CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49085699174), [vector storage verification](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49085699145) and [workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49085699143) on source commit [`8b60467`](https://github.com/BTheCoderr/SmartProBonoCounsel/commit/8b604670e63e178262d24b0f536e5954432eae17). These runs are not a certification, a deployment or proof of subsequent changes.

Remaining release work includes distributed license and asset review, clean-install acceptance, real-provider verification, hosted security/privacy checks and maintainer approval. See [release gates](https://github.com/BTheCoderr/SmartProBonoCounsel/blob/fix/local-vector-storage/docs/community-edition-release-gates.md).

## Join the community

- [Report a bug or propose a feature](https://github.com/BTheCoderr/SmartProBonoCounsel/issues/new/choose) (never include confidential information).
- [Contribution guide](CONTRIBUTING.md) and [Code of Conduct](CODE_OF_CONDUCT.md).
- [Security reporting](SECURITY.md) and [support](SUPPORT.md).
- Infrastructure sponsors: contact [the maintainer](mailto:bferrell@smartprobono.org) about hosting a controlled public Community Edition.

## License and provenance

Apache License 2.0 — [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). Counsel is derived from [CaseCite](https://github.com/thomasunise/casecite), copyright 2026 Thomas Unise, from the Apache-2.0 baseline [`bf235d4`](https://github.com/thomasunise/casecite/tree/bf235d45389a30670c32a12fcdfbd32204ca814e). Upstream attribution and applicable notices are retained. Counsel is independently maintained; upstream endorsement is not implied. Dependencies and third-party assets have their own terms.

Counsel is a research aid, not legal advice or a substitute for professional judgment. Verify sources and outputs. Do not upload confidential client materials to the public preview.

**Learn. Prepare. Connect.**
