"""Non-mutating host readiness and native result comparison. No public release approval.
Run from separate V15 folder with the EXISTING gateway interpreter. Never starts servers.
"""
import argparse, base64, hashlib, json, sys, time
from pathlib import Path
from release_check import report
from personal_host import validate_loopback_url
from security_probe import run as negative_probe


def strict_pairs(items):
    out={}
    for k,v in items:
        if k in out: raise ValueError('Duplicate JSON key')
        out[k]=v
    return out


def load_result(path):
    # Offline, user-selected exported tools/call result only; never read secrets or logs automatically.
    with Path(path).open('rb') as f:
        raw=f.read(128*1024*1024+1)
    if len(raw)>128*1024*1024: raise ValueError('Capture exceeds comparison budget')
    obj=json.loads(raw,object_pairs_hook=strict_pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Invalid JSON number')))
    if not isinstance(obj,dict): raise ValueError('Expected result object')
    if obj.get('jsonrpc')=='2.0':
        if 'error' in obj or 'result' not in obj: raise ValueError('Expected successful JSON-RPC envelope')
        obj=obj['result']
    if not isinstance(obj,dict) or not isinstance(obj.get('content'),list): raise ValueError('Expected native MCP tools/call result')
    return obj


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def compare(a,b):
    """Preserve content order; ignore JSON object key ordering only. Never print payloads."""
    ca,cb=a['content'],b['content']; diffs=[]
    for i,(x,y) in enumerate(zip(ca,cb)):
        if digest(x)!=digest(y): diffs.append(i)
    images=[]
    for label,blocks in [('baseline',ca),('candidate',cb)]:
        for i,block in enumerate(blocks):
            if isinstance(block,dict) and block.get('type') in ('image','audio'):
                raw=base64.b64decode(block['data'],validate=True)
                images.append({'capture':label,'index':i,'type':block['type'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    exact=digest(a)==digest(b)
    return {'identical_native_result':exact,'content_order_and_values_match':len(ca)==len(cb) and not diffs,'content_counts':[len(ca),len(cb)],'different_block_indices':diffs,'structured_content_match':('structuredContent' in a)==('structuredContent' in b) and digest(a.get('structuredContent'))==digest(b.get('structuredContent')),'error_flag_match':a.get('isError',False)==b.get('isError',False),'other_fields_match':digest({k:v for k,v in a.items() if k not in ('content','structuredContent','isError')})==digest({k:v for k,v in b.items() if k not in ('content','structuredContent','isError')}),'binary_blocks':images,'note':'Use identical deterministic upstream fixtures. Different live scene state or render timing can legitimately change output. No public release approval.'}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True)
    h=sub.add_parser('host'); h.add_argument('--root',type=Path,required=True); h.add_argument('--audit-dependencies',action='store_true'); h.add_argument('--probe-loopback',help='Explicit approved staging endpoint, e.g. http://127.0.0.1:8768/mcp')
    c=sub.add_parser('compare'); c.add_argument('baseline',type=Path); c.add_argument('candidate',type=Path)
    a=p.parse_args(argv)
    try:
        if a.action=='compare':
            r=compare(load_result(a.baseline),load_result(a.candidate)); code=0 if r['identical_native_result'] else 2
        else:
            if a.probe_loopback: validate_loopback_url(a.probe_loopback)
            r=report(a.root,a.audit_dependencies); r['negative_probe']=negative_probe(a.probe_loopback) if a.probe_loopback else {'status':'not_run'}; r['public_release_approved']=False; code=2
        print(json.dumps(r,indent=2)); return code
    except (ValueError,TypeError,KeyError,OSError,RecursionError):
        print('Input could not be safely validated; no payloads disclosed.',file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())
