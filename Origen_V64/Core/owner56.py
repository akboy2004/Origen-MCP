"""Read-only checks for an existing private owner bridge. Never starts services or sends a token."""
import os,sys,json,re,argparse
from pathlib import Path
from v52_check import report
from bridge_access import public_host,identity
from oauth_metadata_check import run as _metadata
from personal_host import URL,check_anonymous

def metadata(resource, origin, url):
    # FastMCP 4.2.9 uses AnyHttpUrl for the root issuer. Its canonical
    # serialization includes the trailing slash, unlike the origin.
    return _metadata(resource, origin + '/', url)

def evaluate(preflight,settings,*,probe=False,anonymous=check_anonymous,discovery=metadata):
    required = ('python_3_11_or_newer','package_contents','mcp_2_4_1',
                'fastmcp_matches_original','packages_present','private_state_files',
                'audit_key_format','owner_oauth_settings_present','pyjwt_supported','starlette_minimum')
    checks={key: value is True for key,value in preflight.get('checks',{}).items()}
    for key in required:
        checks.setdefault(key,False)
    for key in ('node_hash_matches','node_config_hash_matches','uvx_hash_matches'):
        checks[key]=preflight.get('optional',{}).get(key) is True
    if settings.get('ORIGEN_STUDIO') == 'reviewed':
        checks.setdefault('studio_pillow_present',False)
    origin=settings.get('ORIGEN_PUBLIC_URL','')
    try:
        host=public_host(origin)
        checks['expected_origin']=bool('.' in host and all(re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',part) for part in host.split('.')))
    except Exception:checks['expected_origin']=False
    try:
        identity(settings['ORIGEN_ALLOWED_USER_ID'],'local-check')
        checks['owner_identity_format']=bool(re.fullmatch('[a-zA-Z0-9-]{1,39}',settings['ORIGEN_ALLOWED_USER']))
    except Exception:checks['owner_identity_format']=False
    reasons=[]
    for key,passed in checks.items():
        if not passed:reasons.append(key)
    diagnostics={'loopback_checked':False,'anonymous_denied':None,'discovery_match':None}
    if probe:
        diagnostics['loopback_checked']=True
        state=anonymous(URL,timeout=3)
        diagnostics['anonymous_denied']=state.get('anonymous_denied') is True
        if not diagnostics['anonymous_denied']:
            reasons.append('no_local_listener' if state.get('status') is None else 'anonymous_access_not_confirmed_blocked')
        elif checks['expected_origin']:
            result=discovery(origin+'/mcp',origin,URL)
            diagnostics['discovery_match']=result.get('metadata_gate_passed') is True
            if not diagnostics['discovery_match']:reasons.append('oauth_metadata_mismatch_or_missing')
    guidance=[
        (('python_3_11_or_newer','mcp_2_4_1','fastmcp_matches_original','packages_present','pyjwt_supported','starlette_minimum','studio_pillow_present'),
         'Review the Python environment and run dependency60.py with the same interpreter.'),
        (('package_contents',),'Use a complete unmodified extraction. Keep local state outside Core.'),
        (('private_state_files','audit_key_format'),'Verify the original private state and its independent audit key. Never replace an existing key to clear a warning.'),
        (('node_hash_matches','node_config_hash_matches','uvx_hash_matches'),'Check the reviewed executable and configuration fingerprints on the owner PC.'),
        (('expected_origin','owner_identity_format','owner_oauth_settings_present'),'Check the exact owner identity, OAuth settings and HTTPS origin privately.'),
        (('no_local_listener',),'The known local listener did not answer. Check whether the reviewed bridge is running.'),
        (('anonymous_access_not_confirmed_blocked','oauth_metadata_mismatch_or_missing'),'Keep the bridge private and inspect access restrictions and discovery metadata before connecting.')]
    actions=[text for keys,text in guidance if set(keys).intersection(reasons)]
    return dict(checks=checks,diagnostics=diagnostics,missing=reasons,next_steps=actions,preflight_ok=not reasons,
        provider_login_verified=False,mfa_verified=False,public_release_approved=False,
        action='Review missing checks on this PC. No credential, user identifier, host URL or project path is included.')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local',action='store_true',help='Contact only the previously configured Origen owner port 127.0.0.1:8767')
    args=parser.parse_args()
    result=evaluate(report(),os.environ,probe=args.local)
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['preflight_ok'] else 2)
