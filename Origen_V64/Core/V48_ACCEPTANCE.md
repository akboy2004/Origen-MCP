# V48 — bounded regression and Windows-safe archive validation

Based on the exact V47 archive (SHA-256 `4f8717b3c4eb369453c95ec760b079fcd77590fa85013e2810cdf5f82c12a083`). Staging only. No changes to the live server or to authentication, routing, failover or execution privileges.

## Changes

- `regression_acceptance.py`: run an explicit list of bundled synthetic unittest modules in separate subprocesses, with a per-module deadline. Reports pass, fail, skip/expected-failure (incomplete), timeout and runner error separately. Selected suites cannot certify the full suite. It excludes most inherited environment variables, but is not a sandbox or protection against malicious test code. POSIX timeout cleanup targets the spawned process group. Windows cleanup only terminates the test process; child-process isolation remains unverified. Do not run on a production host or against live services.
- `verify_distribution.py`: rejects Windows reserved device names, trailing dots/spaces, invalid characters, Unicode-normalized/case-insensitive collisions, conflicting directory spellings and file/directory collisions. Limits manifest size before reading it. This is an archive validation improvement, not a complete secure extractor or signature verification.
- `test_regression_acceptance.py`: 12 new test cases for the runner and archive safety. Together with 8 prior archive/benchmark tests, 20 targeted test executions passed.

## Evidence

`V48_SELECTED_REGRESSION.json`: 7 selected modules, 65 successful executions (including the 20 targeted executions). `V48_MODULE_RESULTS.jsonl`: separately attempted broader suite, 19 module results recorded, 16 passed with 201 executions, three timed out at the deliberately short 5-second per-module budget (`test_adapter_contract`, `test_adversarial`, `test_host_supervisor`). The outer tool time budget ended before the remaining modules could run. A timeout is not evidence of a functional defect or a pass. The two runs and targeted counts must not be added together as unique tests. Full regression is not certified. SDK/FastMCP/pip-audit unavailable in the current environment.

## Reproduce on a separate reviewed test installation

Verify archive with a separately trusted SHA256 before extracting into a fresh staging directory. Use the actual intended Python environment with reviewed dependencies. From the extracted staging directory:

```powershell
python .\regression_acceptance.py --timeout 60
python .\host_sdk_smoke.py
python .\host_acceptance_all.py --root 'D:\OrigenMCP\oauth-test'
```

The host acceptance tool is read-only and intentionally never approves a public release. The last command assumes the previously reported gateway path is still correct; verify before running. To collect negative endpoint and metadata evidence, use only an independently reviewed local staging endpoint, never the live public URL. Existing docs describe those explicit probes. Do not upload any credentials or `.env` files. No automated command starts or modifies the original gateway.

## Remaining blockers

Actual Windows worker/editor isolation, real identity provider MFA/passkey enrollment and login, MCP Apps sandboxed rendering, live remote callback/session parity, approved cross-provider failover and target SDK integration still require the actual host and provider. V46's real SDK 1.29.0 evidence is historical and test-only. No security gate waived. No new public endpoint or paid service. The original V1 rollback is unchanged.
