# Independent audit remediation register

Scope: Claude audited fb53570; Gemini used a mixed older local checkout and runtime logs. Treat every finding as a lead until reproduced against the release candidate. Neither report is an exhaustive security certification. All new patches require green CI and acceptance testing before release.

| Finding | Disposition |
| --- | --- |
| Claude H-01 / Gemini ARCH-01/02 | SQLite default removed Chroma dependency; indexed tenant candidate filtering implemented. Benchmark pending; pgvector migration and production load testing remain open. |
| H-02 / M-07 | Offloaded SQLite adapter calls; reject multi-worker SQLite. Verify concurrency and registry behavior; other synchronous paths remain. |
| H-03 | Corrected security claim. Document registry database isolation and vector RLS remain open. |
| H-04 / A-01/02/03/06 | Attorney-reviewed answer, authority and citation benchmarks remain open. |
| M-01 / SEC-03 / L-02 | Public registration stays disabled until email ownership verified and invitation behavior tested. |
| M-02 / SEC-01 | Added throttling to expensive endpoints. Atomic provider spending limits, embedding metering and shared-key policy remain open. |
| M-03 / A-05 | Redline and contract analyzer untrusted text boundaries implemented. Audit remaining interpolations and adversarial model behavior. |
| M-04 / M-06 / SEC-07 | TLS SMTP transport and fail-closed single-use password reset storage implemented; delivery and regression verification pending. Account lockout abuse remains open. |
| M-05 / LIC-01/02/03/05 | Preserve attribution, verify modification notices, image and asset distribution rights. Word NOTICE generator already includes production lock. |
| LIC-4 | Earlier CI generated and uploaded image SBOM; latest evidence pending. |
| L-01/03/04/05/06/07/08 | Image reproducibility, scope helpers, obsolete import workflow, TRACE, backup authentication, extraction caching and remaining branding require review. |
| SEC-02 | Older Word npm audit reported critical advisory; obtain exact advisory and current full audit. Earlier production-only scan passed; do not claim all dependencies clean. |
| SEC-04 | Explicit 404 for disabled API docs in Caddy and nginx; production smoke assertion added. |
| SEC-05 | Production token/user revocation and refresh claim fail closed on Redis outage. Tests pending. |
| SEC-06 | Custom LLM endpoint metadata access, DNS and redirect handling require dedicated security review. |
| SEC-08 | Judge cache deletion uses privileged permission and logs deletion. |
| SEC-09 | Reindex limited to 2 per 5 min per IP; workflow resume/retry throttled. |
| SEC-10 | Workflow duplicate and restore revalidate named approvers. |
| FUNC-01 | Patent Studio is manual; keep synthetic export restrictions until real-data export requirements, confidentiality and labeling reviewed. |
| FUNC-02 | Verify provider compatibility feature by feature; unified adapters and tests required. |
| FUNC-03 | Contract PDF report/draft export open; tracked-change DOCX remains distinct. |
| FUNC-04 | Legal corpus ingestion rights, availability and BYOK support open. |
| AI-01/02 / A-04 | Truthful reranker status, model selection and cost/latency improvements open; retain citation safety. |
| INFRA-01 | Older local compose discrepancy; verify actual local checkout and configuration, not blindly change MFA. |
| UI / acceptance | Desktop/mobile evidence, accessibility, real-provider and clean Linux acceptance pending. |

Do not infer that a configured test has passed. Do not enable public registration, use paid API keys, distribute a container or merge/tag/deploy solely on the basis of these patches. 
