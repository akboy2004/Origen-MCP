# V14 compatibility-first release candidate

## Preserve the working installation
The owner reports that the original version works well on their Windows PC. Treat that installation as the known-good baseline. `rollback/Origen_Personal_Server_Free.zip` is an exact copy of the original V1 deliverable, not a backup of the live machine. Do not replace existing gateway files, credentials, environment, endpoint, installed packages, Blender add-on or scenes. Extract V14 to a separate directory. V14 is opt-in and does not launch or migrate anything automatically. Keep the existing server running; do not bind a second process to its port. Save the scene before any modelling smoke test. Only promote after comparing real tool discovery, native screenshots, JSON and actual modelling in a disposable scene with the current working baseline. If a regression occurs, close only the new process and continue using the original unchanged setup. The original ZIP is for reference/recovery; do not overwrite a newer working live installation with it blindly.

## Native direct STDIO mode (local trusted client only)
`native_local_stdio.py` is an optional local process launcher, not an OAuth gateway or network proxy. It starts a reviewed STDIO executable without a shell and gives it the original client's standard input and output handles. No MCP decoder, translation, version negotiation shim, summarization, truncation or retry is interposed. Client and upstream negotiate directly; this can preserve sampling, elicitation, resource subscriptions, progress, cancellation, and extension messages when both endpoints actually implement them. It does not implement those features itself, and cannot make a client support a missing feature.

Use only when the OS user, client and upstream are fully trusted and all capabilities are intended to be available. All four local approval flags (`all_tools`, `all_resources`, `all_templates`, `all_prompts`) must be true, and `--full-local-trust` must be explicitly provided. Individual tool authorization, gateway workload controls, live revocation, session isolation, logging and output limits do **not** apply inside this mode. Never tunnel it, publish it, or put it behind an unauthenticated HTTP bridge. Restricted and remote access must use the existing policy-enforcing route. The approved config and state directory require OS ACL protection. Stop the process to revoke this local mode. This is not a sandbox; descendants are not guaranteed to terminate. Configure any required child environment explicitly; unrelated parent credentials are not inherited by default. An executable digest is optional and does not cover all dependent code. No installation or package update is performed.

Example client process arguments (replace paths and server ID with locally reviewed values):

```powershell
python .\native_local_stdio.py --config C:\reviewed\mcp.json --state C:\reviewed\state --server blender --full-local-trust
```

The previous `local_gateway.py` and authenticated integrated dispatch are unchanged. The V13 security release blockers remain. Actual Windows, real MCP SDK/client, remote OAuth and live Blender compatibility are not verified by these local fixtures.

## Verification
`V14_TARGETED_TESTS.txt` records the new tests. The subprocess byte-parity fixture uses synthetic messages, not a real MCP server. `V14_BASELINE_INTEGRITY.txt` records archive comparison and V13 Python file hashes. V13 historical test results are retained; they are not represented as fresh V14 regression runs. `V14_V1_TESTS.txt` records a fresh isolated run of V1 tests.

No additional paid software or service is required; existing hardware, internet and power are excluded. No public release approval.
