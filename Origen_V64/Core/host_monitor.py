"""Local read-only system dashboard; no listener, tool registration or telemetry upload."""
import argparse, json, os, subprocess, time
from pathlib import Path


def gpu_metrics(executable):
    if not executable: return {'status':'not_configured'}
    p=Path(executable)
    if not p.is_absolute() or not p.is_file() or p.name.lower() not in ('nvidia-smi','nvidia-smi.exe'):
        raise ValueError('Reviewed absolute nvidia-smi path required')
    try:
        result=subprocess.run([str(p),'--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu','--format=csv,noheader,nounits'],shell=False,capture_output=True,timeout=5,check=True,text=True)
        rows=[]
        for row in result.stdout.splitlines():
            fields=row.split(',')
            if len(fields)!=4 or len(rows)>=32: raise ValueError('Invalid GPU response')
            values=[int(x.strip()) for x in fields]
            if not all(v>=0 for v in values) or values[0]>100 or values[1]>values[2]: raise ValueError('Invalid GPU values')
            rows.append(dict(zip(('utilization_percent','vram_used_mib','vram_total_mib','temperature_c'),values)))
        return {'status':'available' if rows else 'unavailable','gpus':rows}
    except (OSError,subprocess.SubprocessError,ValueError): return {'status':'unavailable'}


def snapshot(gpu=None, status=None):
    r={'timestamp':time.time(),'logical_cpu_count':os.cpu_count(),'metrics_status':'psutil_not_installed','gpu':gpu_metrics(gpu)}
    try: import psutil
    except ImportError: pass
    else:
        try:
            ram=psutil.virtual_memory(); network=psutil.net_io_counters(); cpu=psutil.cpu_percent(interval=0.15)
            r.update(metrics_status='available',cpu_percent=cpu,ram_used_bytes=ram.total-ram.available,ram_total_bytes=ram.total,network_sent_bytes=network.bytes_sent,network_received_bytes=network.bytes_recv)
        except (OSError,RuntimeError,AttributeError): r['metrics_status']='unavailable'
    if status:
        try:
            with Path(status).open('rb') as f: data=json.loads(f.read(8193))
            # Only expose state/counters, never arbitrary configuration or process environment.
            if not isinstance(data,dict): raise ValueError()
            ts=data.get('timestamp'); restarts=data.get('restarts'); state=data.get('state')
            allowed={'running','clean_exit','backoff','restart_budget_exhausted','port_in_use','supervisor_interrupted'}
            if state not in allowed or type(ts) not in (float,int) or type(restarts) is not int: raise ValueError()
            r['supervisor']={'last_reported_state':state,'last_transition_timestamp':ts,'restarts':restarts,'note':'Last recorded state; not a live process identity check.'}
        except (OSError,ValueError,TypeError): r['supervisor']={'status':'unavailable'}
    return r


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--gpu'); p.add_argument('--status'); p.add_argument('--watch',type=float,default=0); a=p.parse_args()
    if not (a.watch==0 or 1<=a.watch<=3600): p.error('watch interval must be 0 or 1–3600 seconds')
    try:
        while True:
            print(json.dumps(snapshot(a.gpu,a.status),allow_nan=False),flush=True)
            if not a.watch: break
            time.sleep(a.watch)
    except KeyboardInterrupt: pass
if __name__=='__main__': main()
