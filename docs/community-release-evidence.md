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


## Release candidate engineering evidence — 2026-12-12

Tested source: `25835a2924a65f763fad3997c2cd50c592523a43`.

- [Main CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48994700523): all 11 jobs passed, including production setup and iMac Compose configuration validation.
- [Vector verification](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48994700493): all four jobs passed.
- [Workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48994700495): passed.
- [Backend logs](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48994700523/job/150697457219): 2467 passed, 18 skipped, 9 subtests passed; 74.34% coverage against 74% gate.
- [Docker logs](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48994700523/job/150699505433): startup/restart, persistence and blocking vulnerability policy passed.
- [SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48994700523/artifacts/16626025418): generated; distribution license review remains open.

These results apply to the tested commit, not subsequent changes. Configuration validation is not physical host acceptance. No release authorization, publication or deployment is implied.

Remaining gates: complete distributed license and asset provenance review; verify physical host storage/network isolation and administrator bootstrap; authenticated real-provider research acceptance; review skipped tests and obtain maintainer approval. Do not bundle unreviewed datasets or model weights.

## Follow-up engineering evidence — 2026-12-13

Tested source: `bcdffd8e34592f1b990dc8efd0582c6206ccac7a`.

- All 32 jobs across six workflows succeeded: [push CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032765077), [PR CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032770775), [push vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032765140), [PR vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032770738), [push workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032765094), [PR workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032770664).
- [Backend logs](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032770775/job/150821033563): 2481 passed, 18 skipped, 9 subtests passed; 74.38% coverage against 74% gate.
- [Docker job](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032770775/job/150823356196) succeeded and logs confirm [SBOM artifact](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49032770775/artifacts/16642470237) upload. Distribution license clearance remains open; review missing license metadata, bundled notices and corresponding-source obligations before distributing images.
- CI success does not establish physical iMac acceptance or read-only host preflight execution. Those gates remain open, along with real-provider acceptance and maintainer approval. No release authorization is implied. This documentation update records historical evidence only; subsequent commits require their own CI verification.
