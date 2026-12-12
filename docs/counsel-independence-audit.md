# Counsel independent repository — preliminary provenance and release audit

Audit date: 2026-12-10. Status: migration preparation only; independent public release NOT cleared.

## Evidence
- Upstream: https://github.com/thomasunise/casecite
- Apache-licensed baseline: bf235d45389a30670c32a12fcdfbd32204ca814e
- Audited Counsel main: 975a6c9b761ec43c0d06f535331b905df9284044
- Baseline LICENSE: https://github.com/thomasunise/casecite/blob/bf235d45389a30670c32a12fcdfbd32204ca814e/LICENSE
- Baseline README license explanation: https://github.com/thomasunise/casecite/blob/bf235d45389a30670c32a12fcdfbd32204ca814e/README.md#license--use
- Baseline NOTICE.md: https://github.com/thomasunise/casecite/blob/bf235d45389a30670c32a12fcdfbd32204ca814e/NOTICE.md
- Comparison: https://github.com/BTheCoderr/casecite/compare/bf235d45389a30670c32a12fcdfbd32204ca814e...975a6c9b761ec43c0d06f535331b905df9284044
- Last verified CI: https://github.com/BTheCoderr/casecite/actions/runs/47674566696 (all 11 jobs successful, including NOTICE check, dependency vulnerability scans, Gitleaks and Docker SBOM). This is not a comprehensive IP or security certification.

The two recursive Git trees were complete (not truncated). Baseline: 943 blobs. Current: 1,004 blobs. 61 added, 62 modified, zero removed. The comparison reports 30 commits ahead, zero behind, and the expected merge base. The counts describe paths and Git history, not ownership or originality percentages.

## Findings and release gates
1. Apache-2.0 at both audited revisions permits modification, redistribution and commercial use subject to its terms. Preserve LICENSE, all applicable upstream notices and NOTICE.md (including Copyright 2026 Thomas Unise), identify changed files prominently under section 4(b), respect third-party license conditions, and do not imply affiliation. Section 6 does not grant upstream trademark rights. Retain existing authorship credit. Do not assign copyrights to individuals or entities without verifying ownership.
2. The original README says releases through 1.3.0 were Elastic License 2.0. Those historical releases are not automatically Apache-licensed. Do not mirror all refs or publish the entire upstream history in the new project. Preserve existing repository/history privately as appropriate; create the independent release from a reviewed Apache-licensed tree only, with explicit baseline and source commit references, a complete modification inventory and preserved credits. Verify any selected later patches were licensed appropriately.
3. The comparison contains no obvious newly added prominent modification notices in the 62 modified paths (heuristic diff review, not full file inspection). Review each path and add a clear notice in a syntactically safe location. JSON and generated files need format-valid metadata/associated notices and documented review; do not insert invalid comments or break reproducibility. Retain upstream headers. Recheck the final tree against the baseline after all changes. This inventory alone is not a substitute for section 4(b) compliance.
4. Current NOTICE generator covers backend and web production locks, not a separate Word lock inventory. Word lock lists six production packages, all MIT; they also appear in web NOTICE. Verify actual bundled versions and include applicable license texts for all distributed components, including Word, system packages, fonts, container base and services, not just license-name metadata. Review LGPL psycopg2-binary, MPL packages, and other package-specific obligations. Audit build/dev dependencies if distributed. Regenerate NOTICE through its generator and validate CI. No assertion that all dependency obligations are met.
5. The existing frontend/logo.webp, frontend/public/logo.webp, word-addin/public/icons/icon-{16,32,80}.png, and upstream screenshots require asset provenance review and removal/replacement if unclear or branded. Temporary SC favicon is not an approved final mark. Verify SmartProBono naming/trademark clearance. Use no Legora proprietary materials. Obtain original assets or document valid redistribution rights.
6. README, CONTRIBUTING, SECURITY, SUPPORT and CODEOWNERS still reference the upstream project/maintainer. Update operational identity, reporting, contribution process, issue templates, image references, registry and links. Preserve explicit origin/attribution. Distinct stable Word add-in identity and correct HTTPS manifest/support configuration are release gates. Inspect existing CI for repository-specific permissions and publication. No false upstream endorsement.
7. Existing MPEP test fixtures are documented synthetic layout fixtures. Imported local legal source content is not part of the reviewed Git tree; audit source rights and terms, revisions and provenance before distributing a corpus. Do not export local databases, documents, credentials, backups or private keys. Perform fresh secret and personal-data scans of the exact staged snapshot, and inspect full bundled license texts and asset provenance. Existing green CI is evidence only for the old commit.
8. Intel beta scripts/config may exist locally; audited main contains Oracle compose and deployment script, not scripts/prepare_imac_beta.sh. Inspect and review any local changes before transferring; never copy a working directory wholesale. Do not change production, DNS or tunnel routes in this migration.

## Independent migration (after gates pass)
- Preserve existing public fork, PRs and all original Git history; take a verified local backup. No fork detachment, deletion, or force push.
- Create an empty **private** standalone GitHub repository BTheCoderr/SmartProBono-Counsel (not a GitHub fork); keep Actions and publishing disabled until inspected. This is a proposed destination, not a created repository.
- Export only the exact reviewed tracked tree using git archive (no .git, old branches/tags, local .env or data). Inspect archive attributes/exclusions and submodules; verify all intended files are included. Initialize a new Git repository with an initial import commit explicitly recording upstream baseline and final audited source SHA, and retain LICENSE, NOTICE, credit and contribution provenance. Keep the archived original repository available so history is not misrepresented. Use a local authenticated GitHub CLI or UI to create the repo; do not use a paid service.
- Push only the reviewed main branch; verify GitHub reports fork=false, compare tree contents, configure maintainers, private vulnerability reports and branch rules, and run all CI and license/secret checks with no paid providers or unapproved publication. Review actual build distribution notices, and obtain approval before converting the private staging repository to public. No change to existing origin remote or deployed services until a verified migration and separate approval.
- No real client data or production exposure. No costs or paid services authorized. This is technical license/provenance due diligence, not a legal opinion or complete rights clearance.

## File-level change inventory at audited source SHA
| Path | Review disposition |
|---|---|
| `.github/workflows/ci.yml` | Modified upstream file — review for prominent change notice |
| `.gitignore` | Modified upstream file — review for prominent change notice |
| `CHANGELOG.md` | Modified upstream file — review for prominent change notice |
| `NOTICE.md` | Modified upstream file — review for prominent change notice |
| `backend/app/config.py` | Modified upstream file — review for prominent change notice |
| `backend/app/main.py` | Modified upstream file — review for prominent change notice |
| `backend/app/middleware/middleware_config.py` | Modified upstream file — review for prominent change notice |
| `backend/app/models/db_models.py` | Modified upstream file — review for prominent change notice |
| `backend/app/models/legal_sources.py` | Added — review authorship, provenance and license |
| `backend/app/models/patent.py` | Added — review authorship, provenance and license |
| `backend/app/models/tracking.py` | Modified upstream file — review for prominent change notice |
| `backend/app/rls.py` | Modified upstream file — review for prominent change notice |
| `backend/app/routers/auth.py` | Modified upstream file — review for prominent change notice |
| `backend/app/routers/legal_sources.py` | Added — review authorship, provenance and license |
| `backend/app/routers/patent.py` | Added — review authorship, provenance and license |
| `backend/app/routers/users.py` | Modified upstream file — review for prominent change notice |
| `backend/app/services/branding.py` | Modified upstream file — review for prominent change notice |
| `backend/app/services/contract_analysis/redlines.py` | Modified upstream file — review for prominent change notice |
| `backend/app/services/legal_sources/__init__.py` | Added — review authorship, provenance and license |
| `backend/app/services/legal_sources/grounded.py` | Added — review authorship, provenance and license |
| `backend/app/services/legal_sources/ingest.py` | Added — review authorship, provenance and license |
| `backend/app/services/legal_sources/mpep.py` | Added — review authorship, provenance and license |
| `backend/app/services/legal_sources/search.py` | Added — review authorship, provenance and license |
| `backend/app/services/mfa.py` | Modified upstream file — review for prominent change notice |
| `backend/app/services/offboarding.py` | Modified upstream file — review for prominent change notice |
| `backend/app/services/password_policy.py` | Modified upstream file — review for prominent change notice |
| `backend/app/services/patent.py` | Added — review authorship, provenance and license |
| `backend/app/services/patent_report.py` | Added — review authorship, provenance and license |
| `backend/app/services/walls.py` | Modified upstream file — review for prominent change notice |
| `backend/migrations/versions/20261125_000001_028_patent_workspaces.py` | Added — review authorship, provenance and license |
| `backend/migrations/versions/20261126_000001_029_legal_sources.py` | Added — review authorship, provenance and license |
| `backend/requirements.lock` | Modified upstream file — review for prominent change notice |
| `backend/requirements.txt` | Modified upstream file — review for prominent change notice |
| `backend/tests/fixtures/mpep/README.md` | Added — review authorship, provenance and license |
| `backend/tests/fixtures/mpep/mpep-9900.html` | Added — review authorship, provenance and license |
| `backend/tests/fixtures/mpep/s9990.html` | Added — review authorship, provenance and license |
| `backend/tests/test_ci_sbom_ref.py` | Added — review authorship, provenance and license |
| `backend/tests/test_contract_redlines.py` | Modified upstream file — review for prominent change notice |
| `backend/tests/test_grounded_analysis.py` | Added — review authorship, provenance and license |
| `backend/tests/test_legal_sources.py` | Added — review authorship, provenance and license |
| `backend/tests/test_mfa.py` | Modified upstream file — review for prominent change notice |
| `backend/tests/test_middleware_config.py` | Modified upstream file — review for prominent change notice |
| `backend/tests/test_offboarding.py` | Modified upstream file — review for prominent change notice |
| `backend/tests/test_password_policy.py` | Modified upstream file — review for prominent change notice |
| `backend/tests/test_patent_workspaces_api.py` | Added — review authorship, provenance and license |
| `backend/tests/test_rls_postgres.py` | Modified upstream file — review for prominent change notice |
| `deploy/counsel-beta.env.example` | Added — review authorship, provenance and license |
| `docker-compose.oracle.yml` | Added — review authorship, provenance and license |
| `docs/counsel-branding.md` | Added — review authorship, provenance and license |
| `docs/counsel-foundation.md` | Added — review authorship, provenance and license |
| `docs/counsel-integrated-verification.md` | Added — review authorship, provenance and license |
| `docs/counsel-ip-research.md` | Added — review authorship, provenance and license |
| `docs/counsel-local-verification.md` | Added — review authorship, provenance and license |
| `docs/counsel-office-action-workbench.md` | Added — review authorship, provenance and license |
| `docs/counsel-patent-reports.md` | Added — review authorship, provenance and license |
| `docs/counsel-patent-studio.md` | Added — review authorship, provenance and license |
| `docs/counsel-phase2-plan.md` | Added — review authorship, provenance and license |
| `docs/counsel-prior-art-workbench.md` | Added — review authorship, provenance and license |
| `frontend/e2e/counsel-ip.spec.ts` | Added — review authorship, provenance and license |
| `frontend/e2e/helpers/auth.ts` | Modified upstream file — review for prominent change notice |
| `frontend/e2e/login-success.spec.ts` | Modified upstream file — review for prominent change notice |
| `frontend/e2e/navigation.spec.ts` | Modified upstream file — review for prominent change notice |
| `frontend/e2e/research.spec.ts` | Modified upstream file — review for prominent change notice |
| `frontend/e2e/reset-password.spec.ts` | Modified upstream file — review for prominent change notice |
| `frontend/index.html` | Modified upstream file — review for prominent change notice |
| `frontend/package-lock.json` | Modified upstream file — review for prominent change notice |
| `frontend/package.json` | Modified upstream file — review for prominent change notice |
| `frontend/public/favicon.svg` | Modified upstream file — review for prominent change notice |
| `frontend/src/api/index.ts` | Modified upstream file — review for prominent change notice |
| `frontend/src/api/legalSources.test.ts` | Added — review authorship, provenance and license |
| `frontend/src/api/legalSources.ts` | Added — review authorship, provenance and license |
| `frontend/src/api/patent.test.ts` | Added — review authorship, provenance and license |
| `frontend/src/api/patent.ts` | Added — review authorship, provenance and license |
| `frontend/src/api/types.ts` | Modified upstream file — review for prominent change notice |
| `frontend/src/components/modals/rag-settings/BrandingTab.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/components/modals/rag-settings/SecurityTab.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/components/shared/DocumentPanel.module.css` | Modified upstream file — review for prominent change notice |
| `frontend/src/constants/analysisModes.ts` | Modified upstream file — review for prominent change notice |
| `frontend/src/constants/ipSources.test.ts` | Added — review authorship, provenance and license |
| `frontend/src/constants/ipSources.ts` | Added — review authorship, provenance and license |
| `frontend/src/constants/officeAction.test.ts` | Added — review authorship, provenance and license |
| `frontend/src/constants/officeAction.ts` | Added — review authorship, provenance and license |
| `frontend/src/constants/patentStudio.test.ts` | Added — review authorship, provenance and license |
| `frontend/src/constants/patentStudio.ts` | Added — review authorship, provenance and license |
| `frontend/src/constants/priorArt.test.ts` | Added — review authorship, provenance and license |
| `frontend/src/constants/priorArt.ts` | Added — review authorship, provenance and license |
| `frontend/src/hooks/useKeyboardShortcuts.test.ts` | Modified upstream file — review for prominent change notice |
| `frontend/src/layout/AppRoutes.test.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/layout/AppRoutes.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/layout/AuthOverlay.test.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/layout/AuthOverlay.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/layout/LeftSidebar.module.css` | Modified upstream file — review for prominent change notice |
| `frontend/src/layout/LeftSidebar.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/routeConfig.ts` | Modified upstream file — review for prominent change notice |
| `frontend/src/stores/brandingStore.test.ts` | Modified upstream file — review for prominent change notice |
| `frontend/src/stores/brandingStore.ts` | Modified upstream file — review for prominent change notice |
| `frontend/src/styles/variables.css` | Modified upstream file — review for prominent change notice |
| `frontend/src/views/DeviceApprovalView.tsx` | Modified upstream file — review for prominent change notice |
| `frontend/src/views/IpResearchView.module.css` | Added — review authorship, provenance and license |
| `frontend/src/views/IpResearchView.test.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/IpResearchView.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/OfficeActionWorkbench.test.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/OfficeActionWorkbench.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/PatentStudioView.module.css` | Added — review authorship, provenance and license |
| `frontend/src/views/PatentStudioView.test.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/PatentStudioView.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/PriorArtWorkbench.module.css` | Added — review authorship, provenance and license |
| `frontend/src/views/PriorArtWorkbench.test.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/PriorArtWorkbench.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/StoredMpepSearch.test.tsx` | Added — review authorship, provenance and license |
| `frontend/src/views/StoredMpepSearch.tsx` | Added — review authorship, provenance and license |
| `scripts/deploy_oracle_beta.sh` | Added — review authorship, provenance and license |
| `scripts/ingest_mpep.py` | Added — review authorship, provenance and license |
| `scripts/smoke_counsel_local.py` | Added — review authorship, provenance and license |
| `word-addin/README.md` | Modified upstream file — review for prominent change notice |
| `word-addin/index.html` | Modified upstream file — review for prominent change notice |
| `word-addin/manifest.xml` | Modified upstream file — review for prominent change notice |
| `word-addin/src/screens/Analyze.tsx` | Modified upstream file — review for prominent change notice |
| `word-addin/src/screens/Settings.tsx` | Modified upstream file — review for prominent change notice |
| `word-addin/src/screens/Shell.tsx` | Modified upstream file — review for prominent change notice |
| `word-addin/src/screens/SignIn.tsx` | Modified upstream file — review for prominent change notice |
| `word-addin/src/store.ts` | Modified upstream file — review for prominent change notice |
| `word-addin/src/styles/pane.module.css` | Modified upstream file — review for prominent change notice |

## Remediation progress (draft PR #20, 2026-12-10)

Subsequent commits add explicit change notices to the baseline-modified source, tests, workflow and configuration; the generated npm lock is accompanied by `frontend/package-lock.json.NOTICE` rather than invalid JSON comments. The package manifest carries format-valid metadata. NOTICE and its generator retain original attribution and enumerate six Word production dependencies. README, roadmap, contribution, code owner, security and support documents now identify Counsel and its current repository. The migration script stages an exact reviewed tree in a private independent repository, excludes old history and local data, checks Gitleaks, and leaves Actions off. Its dry run and apply must be verified on an authenticated local machine. Full bundled license-text review, asset rights/branding, add-in identity, DCO review, public-release approval and new CI remain outstanding; adjacent generated-file notice treatment requires review. No public release or independent repository has been created by this branch.

## Destination decision and CI checkpoint

The repository owner created https://github.com/BTheCoderr/SmartProBonoCounsel as a public, empty, independent repository (fork=false), and elected to keep it public. This supersedes the earlier proposed name and private staging preference; the existing fork remains preserved. The migration script now supports an explicit `--apply-public` option only after the outstanding release checks are cleared. The candidate `59bc3b9448f2f01bd11f884326ac856a2cbd1cf2` passed all 11 CI jobs at https://github.com/BTheCoderr/casecite/actions/runs/48578951254, including Trivy and SBOM. That result applies to that candidate, not subsequent commits. The source transfer has not occurred. Remaining bundled-license and asset verification, add-in identity, final snapshot secret scan and authenticated migration execution remain release gates. No visibility change, deployment or spending is authorized by this update.

## Independent repository initialization

The owner-approved public destination now has a project landing page, initial commit `3927a300d7bb34c6068ad917261a5895ef3ec42c`. GitHub rejected cross-repository Git tree reuse (422, invalid base tree); the destination is unrelated to the fork as intended. The migration utility now verifies that the only destination branch is main at that exact bootstrap commit, fetches it as the parent of the reviewed snapshot, and uses a non-force push. No other history is imported. The original fork remains unchanged on main. The Word manifest now uses a distinct Counsel GUID and destination support URL; actual Word-host validation remains pending. The four generated placeholder image formats/dimensions were decoded successfully from the prior commit's recorded base64; verify actual Git blobs and final visuals before release. The preceding candidate `10ddce65a1e590e2894373d7de750d710737800c` passed all 11 CI jobs (run 48582107319). This follow-up changes the migration utility and manifest; validate the exact new head before transfer. Full bundled-license compliance and local snapshot scan remain required.
