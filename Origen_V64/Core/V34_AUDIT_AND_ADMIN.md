# V34 — persistent security evidence and local administration

Staged additive release, based on V33. No network listener, remote admin API, agent on another person's PC, OS permissions change, or live deployment. Existing Python files are preserved. The V1 backup remains intact.

## Implemented
- `persistent_audit.AuditJournal`: SQLite append-only-by-API event journal with HMAC-SHA256 chain, startup verification, stable keyed principal pseudonyms, optional independently retained checkpoint validation, and a bounded record count (default 250,000). The journal stores only fixed event names, timestamp, sequence, pseudonym and chain fields; no credentials, arguments, paths, or raw identities. Explicit first-time creation; refuses overwrite. Keep the randomly generated 32-byte key outside the database and source tree, with appropriate OS ACLs and backups. Never use a hardcoded example key.
- `AuditedManagedSecurity`: integrates V33 managed enrollment and V32 request controls with the audit journal. Starts paused. Audit failure pauses admission, invalidates existing handles and blocks subsequent authorization checkpoints. Revocation is still possible if the audit fails but the registry remains writable. Existing dispatched editor commands are not undone. A failed registry write is not successful revocation; operator must pause and investigate. Approve/enroll attempts are recorded before mutation, not proof of successful mutation. Enrollment registry and audit are separate transactions.
- `local_admin.LocalAdmin`: trusted in-process admin controller for listing pseudonymous enrollments, approving/revoking exact principal tags with explicit local confirmation, and pausing/resuming. Not a graphical panel, authentication provider, remote admin service, or a device-control tool. Do not expose these functions as MCP tools or public endpoints. Confirmation strings protect against mistakes, not unauthorized code in the host.

## Trusted host integration
Use a separate protected local directory for each registry/journal. On Windows verify ACLs (service/admin only); use a dedicated low-privilege service account, not the editor account. Supply a securely provisioned 32-byte key from an owner-only local secret store. No auto-generated keys are included. Illustrative trusted local code, not a standalone remote server:

```python
from persistent_audit import AuditJournal, AuditedManagedSecurity
from local_admin import LocalAdmin
from integrated_gateway import IntegratedGateway
from unified_host import UnifiedHost
# key, registry, issuer, audience, policies, routes, caps, pools are reviewed local values.
# First initialization only: AuditJournal(path, key, create=True)
journal = AuditJournal(path, key, checkpoint=independent_checkpoint)
security = AuditedManagedSecurity(issuer, audience, policies, registry=registry, journal=journal)
admin = LocalAdmin(security)
host = UnifiedHost(IntegratedGateway(security, routes, caps, pools))
# Register with independently obtained consent using security.register_local(...).
# Display admin.overview() locally, then select exact tag from reviewed local policy.
# admin.approve(tag, confirm='APPROVE '+tag)
# After all host acceptance gates: admin.resume(confirm='RESUME')
# Emergency: admin.pause(); admin.revoke(tag, confirm='REVOKE '+tag)
# Retain journal.checkpoint() independently in protected offline storage.
```
All gateway paths must use the same security instance. Use only on its owning thread/event loop, one writer per journal. No public activation until real OAuth, SDK and containment tests pass. Distinct verified provider identities, informed consent, local uninstall and no hidden PC control remain mandatory. Revocation affects managed service only.

## Limits and failure policy
HMAC detects changes without the key on verification; it is not immutable storage, encryption, nonrepudiation, or protection against a compromised administrator. A complete rollback or suffix deletion cannot be detected without an independently retained checkpoint. Verification scans the chain at startup or explicit check; runtime append checks the current tail, not every historical row. A local attacker with write access can disrupt service. The key must not be accessible to editor workers. SQLite synchronous writes incur latency; throughput, disk budget, alert threshold, and retention need actual load testing. Flooding can fill the journal and trigger fail-closed denial of service. Do not automatically delete events or resume on storage failure. Archive and independently preserve the last verified checkpoint and chain before controlled rotation; rotation automation is not implemented. No external intrusion alerts or automatic penetration test claims. The earlier memory-based denial threshold is still heuristic.

## Evidence
13 new tests and 124 targeted inherited tests passed. Local SQLite fixtures verify chain tampering detection, key mismatch, reopen/checkpoint, suffix removal with checkpoint, second writer detection, pseudonymous records, admission/authorization failure, revocation, approval failure and local confirmation. No live Windows, real identity provider, actual SDK, public tunnel or actual editor isolation test performed. No full historical regression rerun. No additional package dependency or paid service.

## Remaining gates
Actual Windows user/ACL and editor containment; MFA/passkeys and OAuth provider lifecycle; real SDK and client capabilities; full local graphical admin dashboard; secure MCP Apps and remote callback/task/subscription binding; verified public tunnel/failover; host dependency audit, performance and penetration testing. Existing V23 sandbox configuration remains a staging feature, not OS enforcement. No production release approval.
