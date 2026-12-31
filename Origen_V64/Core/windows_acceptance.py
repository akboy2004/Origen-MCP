"""Local operator staging for a fixed Windows Sandbox acceptance fixture.
No arbitrary script, no launch, no feature enablement or ACL changes.
"""
import argparse
import json
from pathlib import Path
from isolated_python import stage_windows, verify_stage, digest_file, runtime_manifest

FIXTURE=Path(__file__).resolve().with_name('windows_guest_fixture.py')


def stage_probe(runtime,destination,runtime_sha256,*,confirm):
    if confirm!='STAGE SYNTHETIC WINDOWS FIXTURE':raise ValueError('Explicit local staging review required')
    receipt=stage_windows(runtime,FIXTURE,destination,runtime_sha256=runtime_sha256,script_sha256=digest_file(FIXTURE))
    verify_probe(destination)
    return {**receipt,'scope':'synthetic guest mapping fixture; manually start reviewed .wsb','guest_fixture_executed':False,'editor_isolation_verified':False,'network_isolation_verified':False}


def verify_probe(destination):
    result=verify_stage(destination)
    if digest_file(Path(destination)/'input'/'job.py')!=digest_file(FIXTURE):raise ValueError('Not the fixed reviewed fixture')
    return {**result,'fixed_fixture_verified':True,'guest_fixture_executed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='mode',required=True)
    a=s.add_parser('inspect-runtime');a.add_argument('runtime')
    a=s.add_parser('stage');a.add_argument('--runtime',required=True);a.add_argument('--destination',required=True);a.add_argument('--runtime-sha256',required=True);a.add_argument('--confirm',required=True)
    a=s.add_parser('verify');a.add_argument('destination')
    x=p.parse_args()
    if x.mode=='stage':r=stage_probe(x.runtime,x.destination,x.runtime_sha256,confirm=x.confirm)
    elif x.mode=='verify':r=verify_probe(x.destination)
    else:r=runtime_manifest(x.runtime)
    print(json.dumps(r,indent=2))

if __name__=='__main__':main()
