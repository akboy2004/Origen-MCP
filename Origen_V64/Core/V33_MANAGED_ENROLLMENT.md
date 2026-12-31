# V33 — voluntary managed enrollment and durable revocation

## Boundary
This optional central authorization module is for Origen service access only. Each participant must knowingly agree to the management arrangement, have their own account, and be able to disconnect/uninstall their local copy. There is no device agent, remote OS administration, file access, hidden persistence, remote uninstall or ability to disable another person's offline software. No network listener or new public MCP tool is included. The original V1 server and normal V32 mode are unchanged.

## Local administrator API
Keep the registry in a central server directory accessible only to the trusted service/admin account (configure and verify Windows ACLs on the host; POSIX creation uses mode 0600). Do not put it on a shared folder. Keep enrollment data minimal; the database contains identity triples and a nonsecret consent receipt ID, not access tokens. This database is not encrypted or tamper-proof; protect it with local OS access control and appropriate backups. Do not restore an older registry without reconciling all revocations. A compromised administrator, rollback, or an independent gateway bypass defeats this boundary.

1. Establish a distinct identity in the real OAuth provider for each managed person/installation requiring separate revocation. Use verified `(issuer, subject, client_id)` from trusted provider verification; these fields are not hardware attestation. A shared OAuth identity cannot distinguish PCs. Provider must actually support unique, independently authenticated identities; do not accept a device ID supplied by a remote request as proof.
2. Obtain voluntary consent independently and retain a local receipt. Record only its nonsecret reference in the registry. Recording a reference is not proof by itself. Create pending enrollment locally. Approve it explicitly. Existing gateway policies still determine tool permissions; enrollment does not create a grant.
3. Integrate the same ManagedEnrollmentSecurity instance into all public paths of the reviewed central gateway. Do not expose local registry/admin methods as remote tools. Use the existing paused-by-default security class until host acceptance succeeds. No independent V1 or alternate tunnel bypass is allowed in a managed deployment.
4. Revoke the identity locally when needed. Revocation persists in SQLite and is checked on admission and at subsequent authorization checkpoints. Old sessions and refreshed tokens using the same identity cannot regain access. Already dispatched operations may continue; cancellation and external-provider token revocation are separate. Revocation is terminal for that identity in this registry. Rejoining requires a new independently verified identity and fresh consent and approval; no silent re-enable.

Example trusted local Python (not remote inputs; values must come from reviewed local configuration):
```python
from managed_enrollment import EnrollmentRegistry, ManagedEnrollmentSecurity
from integrated_gateway import IntegratedGateway
from unified_host import UnifiedHost
import time
registry = EnrollmentRegistry(protected_db_path, create=True) # first run only
# Later use EnrollmentRegistry(protected_db_path), never recreate on failure.
registry.register_pending(verified_identity, consent_ref='receipt-001', expires_at=time.time()+86400)
registry.approve(verified_identity)
security = ManagedEnrollmentSecurity(issuer, audience, policies, registry=registry)
host = UnifiedHost(IntegratedGateway(security, routes, capabilities, pools))
# Only after real local security acceptance: security.resume()
# Local operator: security.revoke_identity(verified_identity)
# Local operator: registry.local_status(verified_identity)
```
The central server must be reachable for service use. There is no offline lease or remote control over a standalone installation. No admin web UI or automated invitation/provider integration yet. Run the local admin and service with the protected central database; synchronous SQLite checks are short but latency under load remains unmeasured. Registry unavailable/closed/query errors deny access. No guarantee against hostile local filesystem replacement or privileged DB tampering. Keep the registry and OAuth credentials out of editor workers.

## OS containment gate
V23 isolated job configuration and WINDOWS_ISOLATION.md remain included. Actual Windows worker account, effective ACLs, firewall, and isolated editor execution still require Windows host access and real verification. Do not enable publicly reachable unrestricted Python/shell. Separate project copies from personal files and run the editor worker under a non-admin identity or supported sandbox; do not assume gateway isolation isolates the editor. No OS accounts, firewall, remote service, or live PC were modified in this release.

## Evidence
Nine new enrollment tests and 37 inherited authorization/defense tests passed in this run. Tests verify pending denial, approval, revocation persistence, active authorization denial, old session rejection, separate identity unaffected, separate DB connection revocation, registry failure, existing grant enforcement, expiry and terminal denial. Not real provider or Windows tests. No new dependencies (SQLite standard library); no paid service. Public activation is not approved.
