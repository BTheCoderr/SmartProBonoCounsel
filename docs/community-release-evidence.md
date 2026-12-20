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


## Follow-up engineering and distribution evidence — 2026-12-15

Tested PR head: `740ef03387ea012c75242bb2310d3dbafc9cd495`. All 32 jobs across six workflows passed: [PR CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468917639), [push CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468911416), [PR vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468917772), [push vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468911460), [PR workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468917684), [push workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468911400).

- Four backend regressions each recorded 2512 passed, 18 skipped, 9 subtests passed. Main PR/push coverage 74.56%/74.53% (74% gate); vector PR/push 74.53%/74.56% (50% gate). Intermittent locking did not recur in these runs; this is not proof of absence.
- PR lint job confirmed iMac Compose configuration; actual macOS preflight execution remains open.
- PR Docker job succeeded and exported [SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468917639/artifacts/16845939420) and [distribution evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49468917639/artifacts/16846787604). Downloaded and inspected both archives. Evidence source-commit.txt records `dfd0f5af71c1344550d914429ca6c07d5d8fbdc1`, not the PR head; verify the PR merge checkout provenance before treating this as a head-only image.
- SBOM contains 3972 components (297 libraries, 3665 files, 9 applications, 1 OS). Three libraries lack license entries: annotated-types 0.7.0, pdfplumber 0.11.10, github.com/tianon/gosu UNKNOWN. Python metadata lists LICENSE and LICENSE.txt for the first two but does not establish their terms. Debian gosu copyright identifies Apache-2.0; confirm actual license text inclusion. Python metadata for aiosqlite 0.20.0 lacks license, expression and license-file entries. Resolve these gaps with version-specific upstream evidence and actual distributed notices. Review GPL/LGPL/MPL obligations and tokenizer redistribution separately; tokenizer digest alone is not permission. Distribution clearance remains open.

No host acceptance, release approval or publication is implied. This is historical evidence for the tested candidate; the documentation commit requires fresh CI.

## Simulated host acceptance evidence — 2026-12-17

Tested head: `dc9099e9c6c4f657014b725e4fb047ea4f8df5a3`. All 32 jobs across six workflows passed: [PR CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49559643976), [push CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49559629038), [PR vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49559644010), [push vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49559633292), [PR workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49559644124), [push workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/49559629337).

Both main CI lint jobs explicitly passed production setup/iMac Compose validation and simulated read-only iMac preflight. Both Docker jobs passed distribution evidence upload and SBOM generation/upload. This verifies CI simulation, not actual macOS execution or distribution clearance.

Before distributing a binary image, reconcile the exact installed package versions and license texts against the SBOM and distributed notices. For GPL-covered binaries, select and implement a compliant corresponding-source delivery method under the applicable license; a generic upstream link is not sufficient evidence. Preserve exact source versions, patches and applicable build scripts; review LGPL relinking and MPL covered-source requirements separately. See [Debian redistribution guidance](https://www.debian.org/CD/vendors/legal). No source archive or written offer has been verified by this review. Keep binary publication blocked until these obligations and tokenizer redistribution are resolved. Physical host acceptance, real-provider acceptance and maintainer approval remain open. This entry records historical CI, not verification of the documentation commit itself.


## Follow-up release evidence — 2026-12-20

Verified PR head `38cb21dc09dcf0529d258c08206bd0c5dced61dd`, base `c0e292093492e9703dd12731452ebf39a9650851`, GitHub test merge ref `d3b5528354f6df7ccbce09469c3ccfc598de69a2`. All 16 jobs in the latest PR workflow attempts passed: [main CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50222762980) (11), [vector verification](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50222762963) (4), [workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50222763023) (1).

Main CI explicitly passed iMac Compose configuration, simulated read-only preflight, NOTICE freshness, clean production container startup/restart, blocking Trivy scan, distribution evidence upload and SBOM generation/upload. [SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50222762980/artifacts/17194961446) expires 2027-03-18; [distribution evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50222762980/artifacts/17194856619) expires 2027-01-01 (UTC). Artifact availability and successful generation are not distribution clearance.

For Debian binary redistribution, reconcile installed binary package versions to exact source package versions and retain the complete source package files, including the .dsc, upstream archives and Debian patches as applicable. [Debian source package format](https://www.debian.org/doc/manuals/developers-reference/resources.en.html) and [Debian redistribution guidance](https://www.debian.org/CD/vendors/legal) describe the evidence needed. Exact source reconciliation, bundled wheel libraries, tokenizer/model/data rights and recipient delivery obligations remain open. Do not publish binary images on the strength of CI alone. Actual host acceptance, real-provider acceptance and maintainer approval remain open. This entry records historical results; the documentation commit requires its own CI verification.

## Follow-up release evidence — 2026-12-20 (documentation candidate)

Verified PR head `e7743019758cdacdb04c68b29a155fcb57493d28`, base `c0e292093492e9703dd12731452ebf39a9650851`, test merge `435c47c88bf9718b6ebe0f54077dc33eccf64940`. All 16 jobs passed: [main CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50595031071) (11), [vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50595031080) (4), [workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50595031056) (1). Individual steps confirmed successful iMac Compose validation, simulated read-only preflight, NOTICE freshness, blocking Trivy scan, distribution evidence upload and SBOM generation/upload. No failed jobs identified.

[SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50595031071/artifacts/17353378650) and [distribution evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50595031071/artifacts/17353866808) are the artifacts identified in the preceding review; their contents were not re-downloaded for this entry. The previously identified gosu binary version 1.17-3+b4 maps to [Debian source 1.17-3](https://packages.debian.org/source/trixie/gosu); Debian lists Go and golang-github-moby-sys-dev among build dependencies. This mapping does not establish exact linked dependency versions or notice completeness. Retain the source descriptor, upstream archive and Debian patches, and reconcile linked Go modules and runtime notices before binary distribution. Tokenizer rights and remaining package/source obligations are still open. Physical iMac acceptance, real-provider acceptance and maintainer approval remain open. This entry is historical evidence, not a claim that the new documentation commit has passed CI.
