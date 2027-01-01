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


## Candidate distribution review — 2026-12-20

Verified PR head `5c3b8ed314285ea696a0df10a8f540d7b111c3c5`, base `c0e292093492e9703dd12731452ebf39a9650851`, and test merge commit `aeff3584467cf8f1e4918d0649315d254bbe000e`. All 16 individual jobs passed: [main CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50635719583) (11), [local vector verification](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50635719624) (4), [workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50635719616) (1). Main CI passed production setup/iMac Compose, simulated read-only host preflight, NOTICE freshness, Docker build, blocking Trivy scan, distribution evidence and SBOM upload.

Downloaded and tested both ZIP archives; computed SHA-256 values match GitHub's artifact digests:
- [Distribution evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50635719583/artifacts/17370755798), SHA-256 `a8561682084244dc3a9d7654a7bb2f7eeffb00bcc5ae3298c2dd0a13574a39e9`, expires 2027-01-03 UTC. Embedded source commit matches the PR test merge commit above.
- [SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50635719583/artifacts/17370502024), SHA-256 `4e5e467e86d76f89b746b4d0cfbd8ffd65ba7ee6a32437402102e34788859358`, expires 2027-03-20 UTC.

SBOM: 3,972 components (297 libraries, 3,665 file entries, nine applications, one OS). Distribution inventory: 112 Python distributions, 171 Debian binary-package rows, 167 archived Debian copyright entries and 799 frontend/add-in notice files. Three SBOM library license fields are missing; some Python metadata is incomplete. This is a review of the actual artifact, not an assertion that all dependencies or image layers have been reconciled.

| Item | Verified version / evidence | Remaining action |
| --- | --- | --- |
| annotated-types | [0.7.0, MIT](https://pypi.org/project/annotated-types/0.7.0/); metadata lists LICENSE | Verify actual installed copyright/license text |
| pdfplumber | [0.11.10, MIT](https://pypi.org/project/pdfplumber/0.11.10/); metadata lists LICENSE.txt | Verify actual installed copyright/license text |
| aiosqlite | [0.20.0, MIT](https://pypi.org/project/aiosqlite/0.20.0/); SBOM MIT; Python license-file fields empty | Verify actual notice inclusion; supply exact upstream notice if missing |
| gosu | Debian binary 1.17-3+b4; source 1.17-3; archived copyright identifies Apache-2.0 and refers to /usr/share/common-licenses/Apache-2.0 | Inspect common license text and linked Go module notices; reconcile exact component sources |
| psycopg2-binary | 2.9.9, LGPL with exceptions; [upstream license](https://www.psycopg.org/docs/license.html) | Identify bundled native libraries, verify their notices/versions and source/relinking obligations |
| certifi | 2026.10.23, MPL-2.0; metadata lists LICENSE | Verify notice and covered-source availability under MPL |
| cl100k_base | Cached SHA-256 `223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7` matches [upstream encoding declaration](https://github.com/openai/tiktoken/blob/main/tiktoken_ext/openai_public.py); [maintainer clarification](https://github.com/openai/tiktoken/issues/92) confirms encoding files are under the repository's [MIT license](https://github.com/openai/tiktoken/blob/main/LICENSE) | Rights evidence identified for this encoding; verify actual MIT notice inclusion; no clearance for other model/data files |

The reviewed evidence bundle does not contain actual Python notice files, the complete Debian common-license texts or exact Debian source-package mapping columns. The CI evidence collector is extended to export those files from the tested image: `python-license-notices.tar.gz` contains actual installed notice contents, hashes and a manifest of recorded native library paths and unresolved notices; `debian-source-packages.tsv` records binary package, binary version, architecture, source package and source version; `debian-common-licenses.tar.gz` captures system common-license files. The collector is read-only, does not import installed packages, and does not establish external distribution compliance. Unit tests cover actual notice contents and hashes, absent RECORD/notice entries and path traversal/symlink exclusion. The existing security gates remain unchanged. Fresh CI and review of the extended artifact are required.

Still open before prebuilt-image distribution: reconcile native libraries and exact corresponding-source delivery for LGPL/GPL/MPL-covered components, base-image layers, required notices and other assets, including optional model/data provenance. Do not distribute prebuilt images solely on the basis of green CI or an artifact containing notices. Actual iMac host acceptance, real-provider acceptance and maintainer approval remain open. No deployment or publication authorized by this record.


## Extended distribution artifact review — 2026-12-20

Tested PR head `93b5e408a1d90d920616bb4f73da142f67ea1081`, base `c0e292093492e9703dd12731452ebf39a9650851`, test merge `eeaf80e5482b8470835caa4fdbf19103f7e21055` (verified Git commit parents and artifact source-commit.txt). All 16 individual PR jobs succeeded: [main CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50654717464) (11), [local vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50654717362) (4), [workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50654717359) (1). Main backend and candidate regression each reported 2,512 passed, 18 skipped, nine subtests passed, 74.54% coverage (main gate 74%, candidate gate 50%). Docker and blocking scanner passed. The later iMac deployment guide commit `ad72996398f85def16bf53188b871d7865f289ba` is a documentation change, not a physical-host acceptance result.

Downloaded and integrity-tested both ZIPs; computed SHA-256 exactly matched the GitHub artifact digests:

- [Distribution evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50654717464/artifacts/17378316093): `50cfd76e0e69d5bd1eb5b39e38d6d9045de54a94f00c128785bf57d4be7ec6e7`.
- [SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50654717464/artifacts/17378435921): `b6e0dd8f0d81edf235a07d9bfb31d6a029294241d809a45c741c288cc85c5c69`. 3,972 components: 297 libraries, 3,665 files, nine applications and one OS. Three library license fields remain empty in the generated SBOM (annotated-types, pdfplumber, Go gosu); reviewed notice/source evidence below addresses identification, not complete distribution clearance.

Actual archive review:

- Python: 112 installed distributions; all 171 collected notice-file hashes match their bytes, 110 distributions have collected notices and two have none. All 112 had RECORD data. No recorded notice was flagged uncollected. Native paths are listed for 23 distributions (99 entries); native file names do not establish exact corresponding source versions.
- `annotated-types 0.7.0`, `pdfplumber 0.11.10`, and `aiosqlite 0.20.0`: actual installed MIT notices and copyright statements are present, regardless of incomplete license metadata/SBOM fields. `tiktoken 0.14.0`: actual MIT notice present, and cached cl100k_base SHA-256 matches the previously verified upstream encoding. These close the previously identified notice-file verification gaps for these components.
- `opentelemetry-util-http 0.66b2`: no standalone installed notice; [exact PyPI release](https://pypi.org/project/opentelemetry-util-http/0.66b2/) declares Apache-2.0. [Tagged source](https://github.com/open-telemetry/opentelemetry-python-contrib/tree/v0.66b2/util/opentelemetry-util-http) includes version 0.66b2 and source copyright headers attributing The OpenTelemetry Authors; the root LICENSE is available. `pinecone-plugin-interface 0.0.7`: no standalone installed notice; [exact PyPI release](https://pypi.org/project/pinecone-plugin-interface/0.0.7/) identifies Apache-2.0 and author Pinecone Systems, Inc. The linked upstream repository was unavailable to this review. Supplemental, pin-specific attribution is added to the generated NOTICE; actual upstream source NOTICE completeness for Pinecone still needs verification. The shipped project LICENSE contains Apache-2.0 terms; this does not establish every required attribution.
- `psycopg2-binary 2.9.9`: installed LGPL license with exception is present; manifest identifies its own extension and 14 bundled native libraries including libpq, libssl/libcrypto, Kerberos, LDAP, SASL and other components. Exact bundled component source versions, license texts and corresponding-source/relinking obligations remain open.
- `certifi 2026.10.23`: actual notice identifies MPL-2.0 and links Mozilla certificate data source; exact covered-source delivery remains open.
- Debian: 171 complete binary/version/architecture/source/version rows map to 121 unique source-package/version pairs. Gosu `1.17-3+b4` maps exactly to source `1.17-3`; its Debian copyright and common Apache-2.0 license text are included. Exact linked Go module notices and sources remain open. Five binary-package-specific copyright archive paths were absent (libatomic1, libgcc-s1, libgomp1, libstdc++6 and libncursesw6); corresponding gcc-14 and ncurses source-package documentation exists via other package paths, but alias resolution inside the tested container needs confirmation. Common GPL/LGPL/MPL license texts were captured. The source mapping is not a corresponding-source archive or recipient delivery mechanism.

This review is for the app image generated from the tested PR merge, not a blanket claim about all image layers, other Compose service images, optional assets, or any later build. Do not externally distribute prebuilt images until the outstanding source delivery, native-code, attribution, and other rights checks are resolved. Private iMac acceptance remains a separate gate: obtain actual read-only host preflight results and explicit approval before starting a dedicated local stack with synthetic data. Real-provider calls, public access, maintenance approval and release/publication remain unverified or unauthorized. Fresh CI must verify the supplemental NOTICE change.


## Installer candidate and distribution gate — 2026-12-20

Reviewed PR head `0638e43451a32a7860db2ed124132ab3f1b1bd33`, base `c0e292093492e9703dd12731452ebf39a9650851`, test merge `41254e3ddc488f7e60146454f7504a9992fd8476`. Verified the test merge parents and identical Git tree `8d7cf0de055de6f1c481cdc76036de023ed75623` for head and tested merge. All 16 individual PR jobs succeeded: [main CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50664149338) (11), [local vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50664149327) (4), [workflow security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50664149325) (1). All three corresponding push workflows also reported success (50664144596, 50664144639, 50664144557). Results apply to that candidate, not this later documentation commit.

Downloaded both artifacts and verified ZIP integrity and exact GitHub SHA-256 digests:
- [Distribution evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50664149338/artifacts/17382061598): `d213f0dd0a366b755810c1521bdfe4efd4b3b49e6215ec9e7d2835aeeba472b7`; expires 2027-01-03 UTC.
- [SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50664149338/artifacts/17381817555): `2a5a4b1ff9727e9bd5168685c777f3c28230045132de5c8638b94cd2ce61ae6f`; expires 2027-03-20 UTC.

Embedded artifact commit and SBOM image version match the tested merge. SBOM lists 3,972 components (297 libraries, 3,665 files, nine applications, one OS). Evidence ZIP has 809 entries, including 438 frontend and 361 add-in notice files. All 112 installed Python distributions have RECORD data; verified all 171 actual collected notice hashes; 110 distributions have notices, two lack standalone notices. The supplemental pin-specific Apache attributions appear in the generated NOTICE, alongside the project's Apache license. Previously identified actual MIT notices for annotated-types, pdfplumber, aiosqlite and tiktoken are present. Three SBOM library fields still lack a license (annotated-types, pdfplumber, gosu); this is not equivalent to an absent license text. The cl100k_base cached encoding digest remains `223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7`, matching the previously reviewed upstream evidence.

Preserved commit-specific inventories before artifact expiration: [Debian binary/source version mapping](release-evidence/0638e434/debian-source-packages.tsv) (171 rows, 121 distinct source/version pairs), and [Python native path inventory](release-evidence/0638e434/python-native-inventory.json) (23 distributions, 99 recorded native paths). These are inventory records, not corresponding-source packages or a substitute for retaining original artifacts.

### Distribution decision

| Gate | Status and closure criterion |
| --- | --- |
| Python notices | Actual notices verified as above. OpenTelemetry pin-specific attribution was previously confirmed against tagged upstream source. Pinecone plugin interface 0.0.7 declares Apache-2.0 on [PyPI](https://pypi.org/project/pinecone-plugin-interface/0.0.7/); linked original upstream source/NOTICE not retrieved. Retrieve the exact distribution/source and verify its notices, recording any additional required text. PyPI records sdist SHA-256 `b8e6675e41847333aa13923cc44daa3f85676d7157324682dc1640588a982846` and wheel SHA-256 `875857ad9c9fc8bbc074dbe780d187a2afd21f5bfe0f3b08601924a61ef1bba8`; hashes are metadata, not independently verified downloaded files. |
| Debian sources | Exact source-version mapping retained; the 167 copyright entries and 27 common-license entries are not complete corresponding-source archives. Resolve package-specific documentation aliases for libatomic1, libgcc-s1, libgomp1, libstdc++6 and libncursesw6 against the exact image. Retain required corresponding source (including exact .dsc, archives, patches, modifications and applicable build/install scripts), verify archive hashes and provide an appropriate recipient source-delivery method tied to the image revision. Reconcile gosu linked Go components. See [Debian redistribution guidance](https://www.debian.org/CD/vendors/legal). |
| Native wheel libraries | psycopg2-binary 2.9.9 has its LGPL-with-exception notice and 14 bundled libraries plus the extension. Recorded names include libpq, libssl/libcrypto with 1.1 SONAME, Kerberos, LDAP, SASL and others; SONAME is not an exact patch version. Identify exact bundled component versions, provenance, all license texts and applicable source/relinking obligations; alternatively evaluate a source-built psycopg dependency with tracked system libraries in a separate tested change. See [upstream installation guidance](https://www.psycopg.org/docs/install.html) and [license](https://www.psycopg.org/docs/license.html). No dependency changes are authorized by this evidence entry. Other native-bearing wheels also require reconciliation. |
| MPL covered source | Actual certifi 2026.10.23 MPL notice and tqdm 4.68.4 dual MIT/MPL notice present. Determine applicable license terms and deliver the exact required covered source/notices for any distributed covered binaries. See [Mozilla MPL guidance](https://www.mozilla.org/en-US/MPL/2.0/FAQ/). |
| Other distributed material | Verify scope and provenance of base layers, all separately redistributed Compose images, frontend/add-in assets and any optional datasets/models; cl100k_base evidence does not clear other assets. Establish the actual release payload and retain its notice/source evidence. |
| Private host acceptance | User-supplied iMac session demonstrated installer on this candidate, loopback HTTPS on 8443 with exported CA trust, four healthy services and publisher exit 0; synthetic registration (201), login and /me (200), matter/patent workflow, two disclosure versions and a claim row passed. After two stop/start cycles readiness returned true and the active account/hash remained, but first post-restart login returned 401. Cause not established; persistence of patent data after restart and cross-account isolation not verified. Live MFA test deferred by maintainer; feature and security controls remain intact. Real-provider and Word/add-in acceptance not established. These are user-reported session results, not independent access to the host. |
| Approval | Draft only. No merge, release tag, production deployment, public access or prebuilt-image redistribution approved. |

**Recommendation:** pursue a source-only community preview first, subject to a source-payload/attribution review, successful host acceptance and maintainer approval. Users would build the software from reviewed source locally, not download a Counsel-published prebuilt image or optional unreviewed data. Do not assume an Apache license on application code clears bundled third-party components or that a source-only preview is automatically distribution-cleared. Prebuilt distribution remains blocked pending closure above. CI success establishes tested behavior, not comprehensive licensing compliance. This is technical release evidence, not a legal clearance opinion.


## Verification of evidence-only candidate — 2026-12-20

PR head `7fc9bd63d4ac68d538edf8cc58346a12f00b71f5`, test merge `55557a1693a06c8e0558bd3269ecda4524d86246`. All 32 jobs across six workflows succeeded: [PR CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682111284), [push CI](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682107984), [PR vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682111311), [push vector](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682107957), [PR security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682111328), [push security](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682107959). Both main lint jobs explicitly passed iMac Compose configuration and simulated read-only preflight. No failed jobs were returned.

Current artifact metadata (not a fresh byte-level inspection in this entry): [SBOM](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682111284/artifacts/17389286939), SHA-256 `b72604b6b8d1d7924c2256e3774c37cc9dce268adbaa015c3be9133c8e8bdcba`; [distribution evidence](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/50682111284/artifacts/17389461042), SHA-256 `86e3946c1f62e94ade5da6950664d5cb34eb4aa728da9fa905d8cae1360f7cde`. Both were listed as unexpired. The preceding candidate's byte-level inventory review remains historical evidence, not proof of identical artifacts.

Binary distribution remains blocked. Debian's [GPLv2 text](https://www.debian.org/legal/licenses/gpl2) and [redistribution guidance](https://www.debian.org/CD/vendors/legal) require an applicable corresponding-source delivery mechanism, not merely an SBOM or generic upstream link. Retain exact source packages and build/patch provenance and reconcile native wheels before clearing that gate. Source-only preview is a proposed scope, not an approved release. Host authentication after restart, account isolation, real-provider acceptance and maintainer approval remain open. This documentation-only update requires fresh CI; no release or host action is authorized.
