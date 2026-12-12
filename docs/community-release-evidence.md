# Community Edition v0.1.0 candidate — review gates

Status: development preview. No release, registry push, production deployment, or merge authorized by this document.

## Verified evidence

These are historical CI executions, not a certification of every subsequent commit.

| Scope | Evidence | Limit |
|---|---|---|
| Archived Rhode Island statutes | [Run 48804573154](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48804573154) | Eight named sections, isolated database |
| Archived federal statutes | [Run 48805000341](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48805000341) | Four Title 35 sections, 2024 edition |
| Live federal research | [Run 48805741282](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48805741282) | Selected question, real model |
| Local hybrid ranking | [Run 48841483004](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48841483004) | 24 flattened CAP-derived records |
| Independent semantic retrieval | [Run 48902751468](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48902751468) | Opinion prefixes, small evaluation corpus; not a relevance benchmark |
| Citation evidence | [Run 48904494082](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48904494082) | Limited live language scan, hierarchy fixtures; not a citator |
| Strict quotes and frontend build | [Run 48905043309](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48905043309) | Regression tests |
| Authenticated research memo journey | [Run 48905178000](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48905178000) | Isolated backend, synthetic archive, mock model; plain-text export |

## Release gates (open until verified on the candidate)

- [ ] Full blocking lint, format, type checking, backend and frontend test suites.
- [ ] Dependency audits, secret scanning, CodeQL findings triage and container scan.
- [ ] Fresh Docker installation, startup, restart, migrations, data persistence and restore test.
- [ ] Inspect actual SBOM, distributed license and notice inventory, source provenance and model/data licenses.
- [ ] Review provider disclosure and opt-in public archives; no evaluation or synthetic corpus in deployed research.
- [ ] Verify actual UI across desktop/mobile, access control, account deletion, and supported Word host.
- [ ] Real authenticated research against configured providers with evidence inspection, appropriate rate and spend limits.
- [ ] Review approved Rhode Island archive and operator documentation; no claim of complete coverage, current legal validity, or binding authority.
- [ ] Release approval from maintainer; no automatic merge or production deployment.

## Optional research setup

Default historical research is disabled without an operator-selected archive. Use absolute local paths, review the structured Rhode Island corpus before assigning a reviewed corpus name, and do not include client documents in the public archive. Optional local models require separately installed compatible dependencies and reviewed model files. The independent Granite index embeds only opinion prefixes, is limited to 1,000 scoped opinions and 32 MiB of source text, and rejects stale snapshots. BM25 remains the default absent configured models or snapshots.

USPTO API onboarding, a complete reviewed historical corpus and production deployment are not included in the verified scope.
