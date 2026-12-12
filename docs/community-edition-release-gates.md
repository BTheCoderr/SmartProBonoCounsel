# Community Edition v0.1.0 release gates

Status: development preview; release not authorized.

## Verified independent CI

Source commit: `2997ea269cb71547e5cf06615ee82e6adc6879c3`.

- [CI run 48604291954](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48604291954): all 11 jobs successful, including security, lint, Word, migrations, backend, frontend, browser E2E, smoke, backup/restore, live backend journeys and Docker build.
- [CodeQL run 48604291829](https://github.com/BTheCoderr/SmartProBonoCounsel/actions/runs/48604291829): successful.

These results apply to the tested commit, not subsequent changes or a live deployment.

## Blocking distribution review

- [ ] Inventory actual shipped files and image packages against SBOM; verify applicable license texts, copyright notices and source/relinking obligations, including LGPL and MPL components, OS packages and base images.
- [ ] Collect applicable frontend and Word bundle notices and verify they survive packaging.
- [ ] Verify asset, font, tokenizer and data provenance and redistribution rights. Preserve upstream attribution and modification notices; do not imply upstream endorsement.
- [ ] Review remaining CaseCite user-facing metadata and retire the one-time import workflow safely.
- [ ] Repeat CI and secret scanning against final candidate; inspect artifacts.
- [ ] Verify clean installation, actual Word host, configured AI providers and legal citation accuracy using fictional data; document limitations and external provider data flows.
- [ ] Maintainer review and explicit release approval before merge/tag/publication.

No production deployment, paid service, or registry publication is authorized by this checklist.
