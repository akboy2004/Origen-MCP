# V23 — optional isolated Python staging

## Scope
This is a local-owner, additive configuration/staging utility. It generates an actual Windows Sandbox `.wsb` job with a reviewed portable Python distribution and script, and a non-executing rootless Podman command preview for Linux. It does not execute arbitrary Python on the gateway host, advertise a remote code tool, auto-install dependencies, enable Windows features, or change existing MCP paths. The existing live Blender editor and arbitrary Python modelling tool are unchanged and are **not** contained by this module. Do not publicly expose high-risk code execution until actual OS containment and OAuth are verified.

## Windows procedure (no new license purchase)
Windows Sandbox is available on supported Windows editions (not Home), with virtualization enabled and sufficient resources. Use it only if already available at no additional cost. A clean portable Windows Python distribution from a trusted source is required. Do not use a home directory, virtualenv with links, existing project folder, or a distribution containing credentials. Inspect source and runtime contents locally; no download is automatic. The runtime digest verifies identity, not vendor provenance or absence of secrets. Windows local ACLs must protect the staging parent; no untrusted process should modify source/staged files. The copy checks are not designed to defeat a hostile local administrator or concurrent local file replacement.

From the separately extracted V23 folder in PowerShell (example paths):

```powershell
python .\isolated_python.py inspect-runtime 'D:\OrigenIsolated\PortablePython'
(Get-FileHash 'D:\OrigenIsolated\example.py' -Algorithm SHA256).Hash.ToLower()
```

Review the script and distribution, then use their reviewed hashes (replace placeholders):

```powershell
python .\isolated_python.py stage-windows --runtime 'D:\OrigenIsolated\PortablePython' --script 'D:\OrigenIsolated\example.py' --destination 'D:\OrigenIsolated\job-001' --runtime-sha256 '<runtime SHA256>' --script-sha256 '<script SHA256>' --memory 3072
python .\isolated_python.py verify-stage 'D:\OrigenIsolated\job-001'
```

After verifying the receipt and independently reviewing the generated file, manually open `D:\OrigenIsolated\job-001\isolated_job.wsb` on a supported Windows host. Do not double-click if verification fails. The stage contains copies only, fixed guest paths and a fixed command. There are exactly two read-only mappings: staged portable runtime and staged input script. Network, clipboard, vGPU, microphone, camera and printer redirection are requested disabled; ProtectedClient is enabled. Sandbox RAM is configurable 2048–8192 MiB (default 3072); this is VM memory, not a strict per-process resource cap. The guest opens a console showing stdout/stderr. No writable host folder or clipboard export is enabled. Close the sandbox to discard its contents. No automatic timeout, guest result export, host IPC, GPU acceleration or live editor attachment is included. These are deliberate boundaries for isolated untrusted jobs, **not** changes to normal trusted MCP communications.

### Required runtime acceptance
Use only disposable non-sensitive fixtures. Confirm the guest starts with the expected supported settings and that a Python fixture executes. Confirm the mapped input/runtime cannot be modified; try writing a harmless new sentinel only in the staged input mapping. Verify network disconnection, absence of unrelated host folders/credentials, no clipboard exchange, and discard-on-close. Inspect Windows policy and sandbox version; verify the effective behavior, not just XML. Do not substitute bare host subprocess execution if sandbox startup fails. Separate guest copies of Blender or Unity require their own application setup, OS permissions and tested IPC; this utility does not isolate a live host editor. Windows Sandbox is not an absolute guarantee against all hypervisor/OS vulnerabilities.

## Linux alternative: Podman preview
Use a locally installed, reviewed rootless Podman engine and a trusted already-local Python image, identified by exact `sha256:<64 lowercase hex>` image ID (not a mutable tag). Use only an input directory containing a reviewed `job.py`. No automatic image pull. The tool outputs an argv array with read-only host input/root filesystem, no network, dropped capabilities, no-new-privileges, private default namespaces, bounded memory/CPU/PIDs, no proxy environment and ignored image-declared volumes. The image and engine must still be reviewed; container isolation shares the kernel. Do not run as root. Verify the actual engine is rootless (`podman info`), default seccomp/MAC and cgroup settings are effective, and no site-specific engine configuration adds host mounts or devices. Never mount Docker/Podman sockets, host homes, credentials or live editors. Use the argv only after local review; do not execute untrusted command strings through a shell.

```sh
python isolated_python.py podman-preview --binary /usr/bin/podman --image-id sha256:<reviewed-local-image-id> --input-dir /absolute/dedicated/input
```

Preview only: actual engine/image unavailable here. stdout/stderr can be collected from the reviewed foreground command; no automatic durable task integration. Verify cancellation and resource controls on the target host before using with untrusted inputs. No remote exposure approved.

## Compatibility and evidence
V22 Python files unchanged; V1 archive preserved. 17 new unit tests and 81 targeted inherited tests passed. Tests cover staged copies, read-only mapping config, disabled device/network settings, digest mismatch, unsafe configuration mutation, links, extra input files, no overwrite, memory bounds and Podman argument generation. They do not demonstrate that Windows Sandbox or Podman has run or enforced isolation. No real Windows/GPU/OAuth/remote SDK test was performed. Actual runtime sandbox validation, remote code execution containment, client integration, and release approval remain open. Existing software and service fee requirement remains zero; hardware, electricity, OS edition and existing internet constraints apply.

Official documentation:
- https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file
- https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-install/
- https://docs.podman.io/en/latest/markdown/podman-run.1.html
