# Transfer recovery journal (H-03, incomplete)

Migration 031 adds durable operation IDs, source and destination owner/matter
IDs, revision numbers and explicit progress states. PostgreSQL forces an
operator-bypass-only RLS policy on the journal. Ordinary application users
cannot access the journal API; no HTTP endpoints are introduced.

One active operation per document is enforced by a database unique constraint.
Progress uses compare-and-swap on the current revision and state. Completed
operations remain available in the database for operator inspection.

The journal does not perform side effects, establish document authorization,
or prevent legacy mutation paths from bypassing an active operation. Do not
call it as an online transfer service. A recovery-required record can only
be marked terminal after external state has been independently verified;
that verification and the worker/reconciliation protocol are not implemented.

Online database-backed transfers remain blocked. Before restoring them,
integrate the journal with authorization, document and search visibility
fences, encrypted file movement, registry commits and crash recovery. Test
failure at every boundary with real PostgreSQL and SQLite vector storage.

## Startup containment

After database initialization, startup checks the journal under an explicit
logged bypass, before registry import, file encryption or index reconciliation.
An active operation or an unreadable journal stops startup. Completed or
rolled-back operations do not block startup. The database registry is loaded
before maintenance is scheduled.

The gate does not lock documents against operations initiated after startup.
Until online recovery exists, operators must stop every worker before
creating or resolving journal entries; online transfers remain disabled.
The gate does not independently verify that terminal journal entries correspond
to correct files or vector tags. Full PostgreSQL startup integration remains
a release requirement.
