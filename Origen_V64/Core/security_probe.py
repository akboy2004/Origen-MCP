"""Local-only negative HTTP checks. No valid tokens, real tool calls or redirects."""
import argparse
import json
import urllib.request
import urllib.error
from personal_host import NoRedirect, URL, validate_loopback_url
import re


def run(url=URL):
    validate_loopback_url(url)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    checks = []
    calls = [('initialize', {'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'origen-security-probe','version':'2'}}),
             ('tools/list', {}), ('resources/list', {}), ('prompts/list', {}),
             ('tools/call', {'name':'__origen_nonexistent_security_probe__','arguments':{}})]
    for method, params in calls:
        for mode in ('anonymous','invalid_token'):
            headers = {'Content-Type':'application/json','Accept':'application/json, text/event-stream'}
            if mode == 'invalid_token':
                headers['Authorization'] = 'Bearer invalid-origen-probe-not-a-real-token'
            request = urllib.request.Request(url, data=json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode(), headers=headers, method='POST')
            status, challenge = None, False
            try:
                with opener.open(request, timeout=3) as response:
                    status = response.status
            except urllib.error.HTTPError as exc:
                status = exc.code
                challenge = any(re.match(r'^[ \t]*Bearer(?:[ \t]+|$)', value, re.I) for value in exc.headers.get_all('WWW-Authenticate', []))
                exc.close()
            except OSError:
                pass
            checks.append({'method':method,'mode':mode,'status':status,'bearer_challenge':challenge,
                           'denied':status == 401 and challenge})
    return {'checks':checks,'negative_gate_passed':all(c['denied'] for c in checks),
            'public_release_approved':False,'note':'Negative tests alone cannot verify OAuth audience, scope, session binding or owner authorization.'}

if __name__ == '__main__':
    result = run()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['negative_gate_passed'] else 2)
