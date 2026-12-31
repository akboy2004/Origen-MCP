"""Synthetic local security-layer latency, not actual MCP or V1 performance.
Creates disposable temporary databases; no network, credentials or real projects.
"""
import argparse, asyncio, json, platform, statistics, tempfile, time, sys
from pathlib import Path
from gateway_security import GatewaySecurity, VerifiedAccess, Grant
from persistent_audit import AuditJournal, AuditedManagedSecurity
from managed_enrollment import EnrollmentRegistry
import secrets

async def measure(s,verify,n):
    samples=[]
    for i in range(n):
        start=time.perf_counter_ns()
        async with s.request(verify) as h:
            if not await s.authorize(h,'fixture','discover'):raise RuntimeError('Synthetic authorization denied')
        samples.append((time.perf_counter_ns()-start)/1e6)
    ordered=sorted(samples)
    return {'operations':n,'median_ms':round(statistics.median(samples),4),'p95_ms':round(ordered[(95*n+99)//100-1],4),'max_ms':round(max(samples),4),'total_ms':round(sum(samples),3)}

async def benchmark(n=200):
    if type(n) is not int or not 10<=n<=2000:raise ValueError('10–2000 operations required')
    issuer='https://synthetic.invalid'; audience='https://fixture.invalid/mcp'; who=(issuer,'fixture','fixture-client')
    policies={who:(Grant('fixture','discover'),)}
    access=VerifiedAccess(issuer,who[1],who[2],frozenset({audience}),frozenset(),time.time()+3600,'synthetic')
    async def verify():return access
    base=GatewaySecurity(issuer,audience,policies)
    with tempfile.TemporaryDirectory(prefix='origen-benchmark-') as d:
        p=Path(d);r=EnrollmentRegistry(p/'registry',create=True)
        try:
            j=AuditJournal(p/'audit',secrets.token_bytes(32),create=True,capacity=8*n+100)
            try:
                s=AuditedManagedSecurity(issuer,audience,policies,registry=r,journal=j,global_burst=n+10,owner_burst=n+10)
                s.register_local(who,consent_ref='synthetic',expires_at=time.time()+3600);s.approve_local(who);s.resume()
                baseline=await measure(base,verify,n);audited=await measure(s,verify,n)
                t=time.perf_counter_ns();verified=j.verify();ms=(time.perf_counter_ns()-t)/1e6
                assert verified==j.checkpoint()
                return {'environment':{'os':platform.system(),'python':platform.python_version()},'scope':'Synthetic authorization only; no network, MCP SDK, editor, V1 or real user', 'baseline':baseline,'audited_managed':audited,'audit_records':verified[0],'audit_verify_ms':round(ms,3),'audit_bytes':(p/'audit').stat().st_size,'public_release_approved':False}
            finally:j.close()
        finally:r.close()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--operations',type=int,default=200);a=p.parse_args();print(json.dumps(asyncio.run(benchmark(a.operations)),indent=2))
if __name__=='__main__':main()
