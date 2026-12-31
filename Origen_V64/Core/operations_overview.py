"""Read-only local overview. No listeners, SDK imports, subprocesses, or tool calls.
Only explicit local configuration, supervisor status and saved host evidence are read.
"""
from __future__ import annotations
import argparse
import importlib.metadata as md
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from host_monitor import snapshot
from live_dashboard import display_metrics
from mcp_manager import status

GATES = {
    'gateway_source_incomplete': 'Original gateway source incomplete',
    'sdk_smoke_not_passed': 'SDK smoke check not passed',
    'dependency_audit_not_clear': 'Dependency audit not clear',
    'negative_loopback_gate_not_passed': 'Negative loopback check not passed',
    'actual_oauth_verifier_review': 'Actual OAuth verifier review',
    'token_revocation_and_session_tests': 'Revocation and session tests',
    'windows_process_isolation': 'Windows process isolation',
    'real_client_native_output_parity': 'Real client output parity',
    'live_performance_and_public_endpoint_review': 'Live performance and public endpoint review',
}
SDK_STATES = {'passed','mismatch','probe_failed','sdk_not_installed','sdk_family_not_reviewed'}
AUDIT_STATES = {'no_known_findings','findings','incomplete','not_installed','not_run'}

def evidence(path):
    if path is None:
        return {'source':'Not supplied','sdk':'Not verified','audit':'Not verified','loopback':'Not verified','gates':list(GATES.values())}
    try:
        with Path(path).open('rb') as f: raw=f.read(1024*1024+1)
        if len(raw)>1024*1024: raise ValueError()
        obj=json.loads(raw)
        if type(obj) is not dict or type(obj.get('schema_version')) is not int or obj['schema_version']!=1: raise ValueError()
        sdk=obj['sdk']['status']; audit=obj['host']['dependency_audit']['status']; neg=obj['negative_loopback']; gates=obj['remaining_blockers']
        if sdk not in SDK_STATES or audit not in AUDIT_STATES or type(neg) is not dict or type(gates) is not list or len(gates)>100: raise ValueError()
        if any(type(x) is not str for x in gates): raise ValueError()
        # Report is user-selected, unsigned historical evidence; never grants access.
        return {'source':'Saved report (not live or independently authenticated)', 'sdk':sdk,'audit':audit,'loopback':'Reported pass' if neg.get('negative_gate_passed') is True else 'Not verified','gates':[GATES[k] for k in GATES if k in gates or k in tuple(GATES)[4:] or (k=='gateway_source_incomplete' and obj['host'].get('base_source_available') is not True) or (k=='sdk_smoke_not_passed' and sdk!='passed') or (k=='dependency_audit_not_clear' and audit!='no_known_findings') or (k=='negative_loopback_gate_not_passed' and neg.get('negative_gate_passed') is not True)]+(['Additional unrecognized gates'] if any(k not in GATES for k in gates) else [])}
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        return {'source':'Report unavailable / invalid','sdk':'Not verified','audit':'Not verified','loopback':'Not verified','gates':list(GATES.values())}

def sdk_family():
    try: version=md.version('mcp')
    except md.PackageNotFoundError: return 'Not installed in this interpreter'
    if re.fullmatch(r'1\.\d+\.\d+',version): return 'SDK 1.x installed; real wire verification required'
    if re.fullmatch(r'2\.\d+\.\d+',version): return 'SDK 2.x installed; candidate wire verification required'
    return 'Unreviewed SDK version; no automatic upgrade'

def network_rates(previous,current):
    if previous is None: return 'Waiting for second sample'
    keys=('network_sent_bytes','network_received_bytes','timestamp')
    if any(type(d.get(k)) not in (int,float) or not math.isfinite(d[k]) or d[k]<0 for d in (previous,current) for k in keys): return 'Unavailable'
    dt=current['timestamp']-previous['timestamp']
    delta=[current[k]-previous[k] for k in keys[:2]]
    if dt<=0 or any(x<0 for x in delta): return 'Unavailable (counter reset or clock change)'
    return f'Sent {delta[0]/dt/1024:.1f} KiB/s · received {delta[1]/dt/1024:.1f} KiB/s'

def collect(config=None,state=None,supervisor=None,report=None,previous=None):
    # No GPU executable is launched; existing explicit GPU tool remains separate.
    try: current=snapshot(None,supervisor); metrics=display_metrics(current)
    except Exception: current={}; metrics=display_metrics({})
    metrics.pop('GPU',None); metrics['Network rate']=network_rates(previous,current)
    try:
        rows=[] if config is None else [(s['id'],s['transport'],'Approved' if s['approved'] else 'Review required','On' if s['pool'] else 'Off') for s in status(config,state)['servers']]
        config_status='Not supplied' if config is None else 'Local configuration only — connectivity not checked'
    except Exception: rows=[]; config_status='Configuration unavailable'
    return {'metrics':metrics,'routes':rows,'configuration':config_status,'sdk':sdk_family(),'evidence':evidence(report),'public_release':'Not approved'},current

class Overview:
    def __init__(self,root,args):
        import tkinter as tk
        from tkinter import ttk
        self.root=root; self.args=args; self.previous=None; self.job=None; self.closed=False
        self.worker=ThreadPoolExecutor(max_workers=1,thread_name_prefix='origen-overview')
        root.title('Origen MCP — Local overview'); root.geometry('940x720'); root.minsize(660,520)
        f=ttk.Frame(root,padding=16); f.pack(fill='both',expand=True)
        ttk.Label(f,text='Origen MCP · Operations overview',font=('TkDefaultFont',18,'bold')).pack(anchor='w')
        ttk.Label(f,text='Read-only · no network listener · public release not approved').pack(anchor='w',pady=(2,10))
        notebook=ttk.Notebook(f); notebook.pack(fill='both',expand=True)
        m=ttk.Frame(notebook,padding=14); r=ttk.Frame(notebook,padding=14); e=ttk.Frame(notebook,padding=14)
        for page,label in [(m,'Live metrics'),(r,'Reviewed routes'),(e,'Release evidence')]: notebook.add(page,text=label)
        self.metrics=tk.StringVar(value='Collecting local sample…'); ttk.Label(m,textvariable=self.metrics,justify='left',wraplength=770).pack(anchor='w')
        ttk.Label(m,text='GPU and process controls remain in the existing local tools; this view never launches them.',wraplength=700).pack(anchor='w',pady=12)
        self.route_note=tk.StringVar(); ttk.Label(r,textvariable=self.route_note,wraplength=750).pack(anchor='w')
        self.tree=ttk.Treeview(r,columns=('server','transport','approval','pool'),show='headings'); self.tree.pack(fill='both',expand=True,pady=8)
        for col,label in [('server','Server'),('transport','Transport'),('approval','Review'),('pool','Pooling')]: self.tree.heading(col,text=label); self.tree.column(col,width=130)
        self.evidence=tk.StringVar(); ttk.Label(e,textvariable=self.evidence,justify='left',wraplength=760).pack(anchor='w')
        self.note=tk.StringVar(value='Waiting for local sample'); ttk.Label(f,textvariable=self.note).pack(anchor='w',pady=(8,0))
        root.protocol('WM_DELETE_WINDOW',self.close); self.refresh(); self.tick()
    def refresh(self):
        if not self.closed and self.job is None:
            self.job=self.worker.submit(collect,self.args.config,self.args.state,self.args.supervisor,self.args.report,self.previous)
    def tick(self):
        if self.closed: return
        if self.job is not None and self.job.done():
            try:
                data,self.previous=self.job.result(); self.metrics.set('\n\n'.join(f'{k}: {v}' for k,v in data['metrics'].items()))
                self.route_note.set(data['configuration'])
                for item in self.tree.get_children(): self.tree.delete(item)
                for row in data['routes']: self.tree.insert('','end',values=row)
                ev=data['evidence']; self.evidence.set('\n'.join([data['sdk'],ev['source'],'SDK smoke: '+ev['sdk'],'Dependency audit: '+ev['audit'],'Loopback: '+ev['loopback'],'','Open gates:']+['• '+x for x in ev['gates']]))
                self.note.set('Local sample '+time.strftime('%H:%M:%S')+' · no release approval')
            except Exception: self.note.set('Local sample unavailable')
            self.job=None; self.root.after(int(self.args.interval*1000),self.refresh)
        self.root.after(100,self.tick)
    def close(self):
        self.closed=True; self.worker.shutdown(wait=False,cancel_futures=True); self.root.destroy()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--config'); p.add_argument('--state'); p.add_argument('--supervisor'); p.add_argument('--report'); p.add_argument('--interval',type=float,default=3); p.add_argument('--json',action='store_true'); a=p.parse_args()
    if bool(a.config)!=bool(a.state) or not 1<=a.interval<=60: p.error('Provide config/state together and interval 1–60 seconds')
    if a.json: print(json.dumps(collect(a.config,a.state,a.supervisor,a.report)[0],indent=2,allow_nan=False)); return
    import tkinter as tk
    root=tk.Tk(); Overview(root,a); root.mainloop()
if __name__=='__main__':main()
