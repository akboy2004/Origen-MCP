"""Linux per-process measurements for disposable V64 registrations and local probes."""
from pathlib import Path
import tempfile, json, time, os, statistics, subprocess, resource, sys
ROOT = Path(__file__).resolve().parent
if sys.platform != 'linux':
    raise SystemExit('These measurements use Linux process accounting.')
def measure(argv,env):
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    t0=time.perf_counter()
    subprocess.run(argv,env=env,cwd=env['HOME'],check=True,stdout=subprocess.DEVNULL,timeout=180)
    elapsed=time.perf_counter()-t0
    end=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=end.ru_utime+end.ru_stime-before.ru_utime-before.ru_stime
    return dict(wall_ms=round(1000*elapsed,2),cpu_ms=round(1000*cpu,2))
if __name__=='__main__':
    rows=[]
    for i in range(3):
        with tempfile.TemporaryDirectory(prefix='V64 synthetic ') as d:
            env=dict(PATH=os.environ['PATH'],HOME=d,CODEX_HOME=str(Path(d)/'client'),TMPDIR=d)
            launch=['node',str(ROOT/'Core/launch61.mjs')]
            install=measure(launch+['install'],env)
            assert 'origen-v64' in (Path(d)/'client/config.toml').read_text()
            check=measure(launch+['check'],env)
            repeat=measure(launch+['install'],env)
            rows.append(dict(fresh=install,check=check,repeat=repeat))
    print(json.dumps(dict(linux_disposable_homes=True,runs=rows,median_wall_ms={
        k:statistics.median(x[k]['wall_ms'] for x in rows) for k in rows[0]})))
