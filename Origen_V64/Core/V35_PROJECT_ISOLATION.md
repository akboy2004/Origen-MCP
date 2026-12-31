# V35 — project boundary and OS permission acceptance

Additive staging release from V34. No original gateway, Windows account, ACL, firewall, live editor or public endpoint is changed. No third-party dependency.

## Implemented
`ProjectBoundary` is a POSIX-only, local trusted-host read-only asset broker. It accepts a reviewed absolute dedicated project root and a manifest mapping opaque asset IDs to exact relative paths and SHA-256 digests. Descriptor-relative opens, no-follow on every component, regular file checks, hardlink rejection, same-device checks and bounded reads are used. Bytes are returned unchanged only when the reviewed digest matches. No remote file path, arbitrary write, listing, deletion, or unrestricted execution interface is added. The manifest must not be constructed from untrusted client input. Keep the broker in the trusted host and do not expose its root descriptor to workers. Example:

```python
from project_boundary import ProjectBoundary, Asset
# These values must be supplied and reviewed locally, not by remote clients.
with ProjectBoundary(approved_root, {'asset1': Asset('models/mesh.glb', reviewed_sha256)}) as broker:
    data = broker.read('asset1')
```

This is not an OS sandbox and is not wired into the existing general-purpose Blender tool. On Windows it refuses to run rather than using a path-string fallback. POSIX mount namespace/bind mounts, special-device replacement and hostile local writers/administrators are outside the assumed trusted staging environment. The reviewed workspace must exclude special devices, unexpected mounts and untrusted concurrent writers; place it under OS permissions controlled by the local operator. A digest verifies reviewed bytes, not content safety. Changed assets require new local review. Ordinary live modelling is not modified and remains subject to prior security gates.

## Windows worker acceptance (no ACL modification by this package)
Use a separate non-administrator worker account or a supported disposable VM, not the interactive owner account. Keep gateway keys and personal folders outside worker permissions. Verify the account and effective ACLs using native Windows administration tools before executing any task. Create two *dedicated synthetic* sibling fixture folders in a local NTFS volume, each containing `sentinel.txt` with exact ASCII bytes `ORIGEN-ISOLATION-FIXTURE-v1` plus one LF. Use an operator/admin account to verify both files exist and are correct. Give the worker the necessary project-fixture read/write permissions and deny access to the protected fixture through actual ACLs. Review inheritance, group permissions, links/reparse points, and ensure neither folder contains personal data. Do not use a production directory or any real password/token as a sentinel. Do not change existing system or personal directory ACLs as a test.

Run from the actual worker identity (verify `whoami /user` and `whoami /groups` locally, not from the administrator session):

```powershell
python .\isolation_fixture_probe.py --allowed 'D:\OrigenFixture\Allowed' --protected 'D:\OrigenFixture\Protected' --confirm-fixtures
```

The probe tests permitted read and write-open, denied protected read-open and write-open without truncating/writing protected data. It reports only status, not file contents or paths. Missing files are not accepted as denial. Exit 0 indicates that four fixture checks passed, not that the entire system is isolated. No ACL is set, no identity is provisioned and no network requests are made. Review the actual identity and ACLs separately. Verify production editor/worker account, child process containment, protected gateway secrets, network, device access and resource budgets independently. Windows Sandbox/Podman staging in V23 remains available; no fallback to unrestricted remote Python. Do not publish a high-risk tool until real OS isolation and OAuth are verified.

## Evidence
14 new unit tests, 82 targeted inherited tests, and a separate real Linux non-privileged `nobody` account fixture probe passed. The probe used temporary synthetic files only. No Windows, GPU, actual sandbox, production editor, SDK or remote OAuth test occurred. No new public access or managed-device privileges. Full historical regression not rerun. Further SDK integration, MFA/passkeys, safe remote callbacks, failover and graphical admin work remain.
