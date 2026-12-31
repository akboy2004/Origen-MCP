# V9 — Capability routing and scoped session reuse (local staging)

## Implemented
- All 24 Python files from V8 are byte-identical. V9 is opt-in and does not replace the live gateway or Blender adapter.
- `CapabilityRouter` adds paginated resource, resource-template and prompt discovery, native resource reads and prompt retrieval. It filters listings and separately checks exact grants and trusted host authorization for use. Explicit all-resource/template/prompt grants are available for reviewed servers; template discovery never implies permission to read every expanded URI. The host must authorize requested expanded URIs explicitly or by its reviewed policy.
- `workflow()` reuses one initialized upstream connection across multiple sequential authorized operations in the same task, with route timeout and semaphore covering the whole scope. No session object is returned to untrusted callers. The workflow cannot be used by another task or after context exit. This is scoped reuse, not cross-request pooling, indefinite sessions, cross-user session management, or remote cancellation enforcement. Local cancellation unwinds the scope.
- The workflow exposes original tool, resource, prompt and reported capability results (or None if not available); it does not manufacture unsupported capabilities, rewrite images, summarize or silently truncate. It rechecks permissions during listing and before use/results. The trusted host must still apply its own disclosure policy, including embedded links, metadata, prompts and resource content. It must treat upstream output as untrusted data.
- Progress callback forwarding within a tool call, with authorization and call-lifetime checks. Actual progress delivery and cancellation of upstream work remain SDK/host dependent. No automatic retries of tool calls.
- `capability_sdk.py` provides an explicit adapter for V8's reviewed v1 SDK transport factories, using Pydantic AnyUrl for resource reads, requiring canonical resource URI spelling rather than silently normalizing an authorization target. No SDK or dependencies automatically installed. SDK v2 uses different interfaces, and is not certified by this adapter. See https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/migration.md.

## Integration (illustrative, authenticated host only)
```python
from universal_router import ServerRoute
from capability_router import CapabilityRouter, CapabilityGrants
from capability_sdk import v1_capability_connector
from sdk_transports import HttpConnector

router = CapabilityRouter([
    ServerRoute('engine', v1_capability_connector(HttpConnector('http://127.0.0.1:9000/mcp')),
                tools=frozenset({'get_scene_info','look'}), timeout=240),
], authorize_request, grants={  # real request-scoped verifier supplied by host
    'engine': CapabilityGrants(resources=frozenset({'scene://a'}),
                               prompts=frozenset({'review'})),
})
# In an authenticated host request, with identity derived from verified auth:
async with router.workflow(principal, 'engine') as w:
    caps = await w.capabilities()
    tools = await w.list_tools()
    resources = await w.list_resources()
    # Use actual approved identifiers and args discovered at runtime.
    result = await w.call_tool('get_scene_info', {})
# Host must enforce final disclosure/authorization before sending results to client.
```
Host authorization must explicitly handle connect, capabilities, discover, call, list_resources, read_resource, list_templates, discover_template, list_prompts, and get_prompt actions. Missing policy must deny. Do not expose local connector registration or workflow handles to remote tool callers. The original V8 API remains unchanged. The new workflow holds the route slot until scope exit; avoid keeping it open while waiting for unrelated user input. Do not use it as a public session registry. Per-operation resource/prompt convenience methods also use the workflow. A route may establish a session before an individual operation's grants are checked; connect itself requires separate authorization. No direct URI fetching occurs in the router, but upstream tools/resources can access external systems and require OS/network isolation. The route timeout is cooperative. Limits apply after parsing; not a hard memory sandbox.

## Test evidence
23 new targeted tests, 106 inherited tests rerun in three groups, all pass (129 total). The new tests use simulated MCP sessions and actual local Pydantic URL conversion; no live SDK or OAuth gateway execution occurred. Source files from V8 compared byte-for-byte. No performance benchmark against live Blender/Unity or network latency was performed. The test count is not a security certification.

## Release blockers / not implemented
- Full SDK v1 transport integration and SDK v2/2026 protocol negotiation including MRTR.
- Sampling, elicitation, roots, MCP Apps, subscriptions, task extensions, server-initiated notifications, and native dynamic host registration (do not advertise unsupported capabilities).
- True cross-request persistent connection pooling, recovery, session isolation and actual remote cancellation.
- Actual OAuth verifier and revocation, full original gateway source, dependency audit of actual host, process sandboxing, Windows/Cloudflare/public endpoint tests, and end-to-end ChatGPT native fidelity.
- Host's final disclosure checks remain required; no public deployment approval. No existing server files changed and no paid service enabled.
