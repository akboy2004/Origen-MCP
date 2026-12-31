"""Trusted host integration for one explicitly approved MCP server's encrypted credentials.
No new public listener, no global environment mutations and no credentials in outputs.
"""
from pathlib import Path
from credential_vault import scoped_environment
from integrated_gateway import IntegratedGateway
from mcp_manager import preview, receipt, validate_receipt, ENV, HEADER_REF, ConfigError, read_json

def open_gateway(security,config,state,server,vault,password):
    config,state=Path(config),Path(state)
    p=preview(config); approved_path=state/'approved.json'
    before=read_json(approved_path)[1]; chosen=validate_receipt(p,receipt(approved_path))
    if server not in chosen: raise ConfigError('Server not approved')
    spec=p.servers[server]; names=set()
    for value in spec.get('env',{}).values():
        m=ENV.fullmatch(value)
        if m: names.add(m.group(1))
    for value in spec.get('headers',{}).values():
        m=HEADER_REF.fullmatch(value)
        if m: names.add(m.group(2))
    env=scoped_environment(vault,password,p.digest,server,names) if names else {}
    # Reject changed configuration before constructing connectors. IntegratedGateway
    # independently binds config and approval hashes for the request lifecycle.
    if preview(config).digest!=p.digest or read_json(approved_path)[1]!=before:
        raise ConfigError('Configuration changed; re-review')
    runtime=IntegratedGateway.from_reviewed_config(security,config,state,only=server,env=env)
    if preview(config).digest!=p.digest or read_json(approved_path)[1]!=before:
        raise ConfigError('Configuration changed; re-review')
    return runtime
