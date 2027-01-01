# Community Edition release audit

This is an evidence ledger, not a certification or release authorization. The release candidate remains in PR #5. The public frontend preview does not have a production backend.

## How to run the audit

1. Inspect the exact candidate SHA, not just the branch name. Review the diff and upstream attribution.
2. Run CI, vector-storage verification and workflow-security checks. Inspect every job, skipped test and vulnerability exception. Never waive a blocking check merely to release.
3. From the successful CI run, download the SBOM and distribution-license-evidence artifacts for the same build. Compare image component versions and licenses against NOTICE.md, installed OS copyright files, Python package metadata and collected frontend/Word notices. Verify actual required license texts and any source/relinking obligations (including LGPL and MPL), not just license names. Record unresolved items before distribution.
4. Verify fonts, provisional icons, tokenizer table provenance and downloaded model/data terms separately. The tokenizer hash identifies the file, not its redistribution license. Do not bundle unreviewed data or weights.
5. Inspect counsel-browser-screenshots from the real browser/backend journey. It uses isolated synthetic data and a mock AI provider. Approve images visually before adding them to the public README; do not imply real customer results.
6. Install from a fresh checkout on a clean Linux host using the documented Docker configuration. Confirm minimum resource usage, HTTPS, migrations, admin bootstrap, account isolation, document persistence after restart, backup/restore, and failed/unauthorized access.
7. Exercise real configured AI providers with fictional documents; verify citations against original sources, data flows and spending limits. Verify Word on a supported host. Keep public self-registration closed until the required email verification and abuse controls are accepted.
8. Document every blocker, its fix, exact retest evidence and maintainer approval. Do not publish container images, tag a stable release or enable public production access until the release gates are satisfied.

## Initial audit ledger

| Area | Current evidence | Status |
| --- | --- | --- |
| Source licensing | Public LICENSE and NOTICE; upstream Apache-2.0 baseline documented | Source license present; distribution review open |
| Build/automated tests | CI, vector, workflow-security runs and release evidence | Reverify latest commit |
| Frontend/Word licenses | Docker collects dependency license files; CI now exports review evidence | Artifact review pending |
| OS/Python inventory | CI exports installed OS copyright archive and Python package license metadata | Review pending; metadata is not complete license text |
| Tokenizer | Build downloads cl100k_base; CI records file digest | Redistribution terms review open |
| Branding | Provisional icons documented; inherited screenshots excluded | Final visual approval open |
| Browser | Existing real-backend screenshot test; CI exports captures | Inspect generated artifact |
| Hosted operation | Docker smoke and backup/restore checks exist | Clean Linux host and real-provider acceptance open |
| Public beta | Hosted policy and usage controls exist | Email verification, provider cost safeguards and hosting acceptance open |

See [release gates](community-edition-release-gates.md), [release evidence](community-release-evidence.md), [asset provenance](counsel-asset-provenance.md), [deployment](deployment.md), and [hosted beta policy](hosted-beta-policy.md).

No new paid service, deployment or release is authorized by this document.
