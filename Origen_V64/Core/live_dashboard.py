"""Local graphical monitoring and reviewed MCP configuration dashboard.
No HTTP listener, remote management API, secret display or automatic probe.
"""
from __future__ import annotations
import argparse, asyncio, math, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from host_monitor import snapshot
from mcp_manager import status, probe


def number(v):
    return type(v) in (int,float) and math.isfinite(v) and v>=0

def display_metrics(data):
    cpu=data.get('cpu_percent'); used=data.get('ram_used_bytes'); total=data.get('ram_total_bytes')
    ram=f'{used/2**30:.1f} / {total/2**30:.1f} GiB' if number(used) and number(total) and total>=used and total>0 else 'Unavailable'
    network=[data.get('network_sent_bytes'),data.get('network_received_bytes')]
    gpu=data.get('gpu',{}); cards=gpu.get('gpus',[]) if gpu.get('status')=='available' else []
    gpu_text='; '.join(f'{g["utilization_percent"]}% · {g["vram_used_mib"]}/{g["vram_total_mib"]} MiB · {g["temperature_c"]} °C' for g in cards) or 'Unavailable / not configured'
    sup=data.get('supervisor',{}); state=sup.get('last_reported_state','Unavailable / not configured')
    stamp=sup.get('last_transition_timestamp'); when=datetime.fromtimestamp(stamp).strftime('%Y-%m-%d %H:%M:%S') if number(stamp) and stamp<253402300799 else 'unknown'
    return {'CPU':f'{cpu:.1f}%' if number(cpu) and cpu<=100 else 'Unavailable','RAM':ram,
            'Network totals':f'Sent {network[0]/2**20:.1f} MiB / received {network[1]/2**20:.1f} MiB' if all(number(x) for x in network) else 'Unavailable',
            'GPU':gpu_text,'Supervisor':f'{state} (last transition: {when}; not a live identity check)' if number(stamp) else state}

def collect(args):
    try: metrics=display_metrics(snapshot(args.gpu,args.status))
    except Exception: metrics={k:'Unavailable' for k in ('CPU','RAM','Network totals','GPU','Supervisor')}
    try: cfg=status(args.config,args.state) if args.config else None
    except Exception: cfg=None
    # Return only intentionally displayable fields, never raw configuration.
    return metrics, None if cfg is None else [(s['id'],s['transport'],'Approved' if s['approved'] else 'Review required','On' if s['pool'] else 'Off') for s in cfg['servers']]

class Dashboard:
    def __init__(self,root,args):
        import tkinter as tk
        from tkinter import ttk,messagebox
        self.root=root; self.args=args; self.tk=tk; self.messagebox=messagebox; self.closed=False
        self.executor=ThreadPoolExecutor(max_workers=2,thread_name_prefix='origen-local-ui'); self.refresh_job=None; self.probe_job=None
        root.title('Origen MCP · Local Operations'); root.geometry('1000x640'); root.minsize(760,520)
        frame=ttk.Frame(root,padding=22); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Origen MCP',font=('TkDefaultFont',23,'bold')).pack(anchor='w')
        ttk.Label(frame,text='LOCAL OPERATIONS  /  No network listener  /  Read-only monitoring').pack(anchor='w',pady=(3,16))
        metrics=ttk.LabelFrame(frame,text='System telemetry',padding=12); metrics.pack(fill='x'); metrics.columnconfigure(1,weight=1)
        self.values={}
        for i,key in enumerate(('CPU','RAM','Network totals','GPU','Supervisor')):
            ttk.Label(metrics,text=key).grid(row=i,column=0,sticky='nw',padx=(0,16),pady=5)
            value=tk.StringVar(value='Waiting for local sample…'); self.values[key]=value
            ttk.Label(metrics,textvariable=value,wraplength=670).grid(row=i,column=1,sticky='w',pady=5)
        table=ttk.LabelFrame(frame,text='Reviewed MCP configuration',padding=12); table.pack(fill='both',expand=True,pady=12)
        self.tree=ttk.Treeview(table,columns=('id','transport','approval','pool'),show='headings',selectmode='browse',height=6)
        for key,label,width in [('id','Server',240),('transport','Transport',170),('approval','Approval',180),('pool','Pooling',90)]:
            self.tree.heading(key,text=label); self.tree.column(key,width=width,stretch=True)
        scroll=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview); self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y'); self.tree.pack(side='left',fill='both',expand=True)
        bar=ttk.Frame(frame); bar.pack(fill='x')
        ttk.Button(bar,text='Refresh',command=self.refresh).pack(side='left')
        self.probe_button=ttk.Button(bar,text='Probe selected approved MCP',command=self.probe_selected,state='disabled'); self.probe_button.pack(side='left',padx=8)
        self.note=tk.StringVar(value='Approval is not proof of connectivity. No tools are automatically executed.')
        ttk.Label(frame,textvariable=self.note,wraplength=900).pack(anchor='w',pady=(8,0))
        self.tree.bind('<<TreeviewSelect>>',lambda _:self.update_probe_button()); root.protocol('WM_DELETE_WINDOW',self.close)
        self.refresh(); self.tick()
    def refresh(self):
        if not self.closed and self.refresh_job is None:
            self.refresh_job=self.executor.submit(collect,self.args)
    def tick(self):
        if self.closed: return
        if self.refresh_job is not None and self.refresh_job.done():
            try:
                metrics,rows=self.refresh_job.result()
                for k,v in metrics.items(): self.values[k].set(v)
                selected=self.tree.selection(); selected_id=selected[0] if selected else None
                for item in self.tree.get_children(): self.tree.delete(item)
                for row in rows or []: self.tree.insert('', 'end',iid=row[0],values=row)
                if selected_id and self.tree.exists(selected_id): self.tree.selection_set(selected_id)
                self.update_probe_button()
                if not self.probe_job: self.note.set('Last sample: '+time.strftime('%H:%M:%S')+(' · Config unavailable / not supplied' if rows is None else ' · Approval is not connectivity'))
            except Exception: self.note.set('Local refresh unavailable')
            self.refresh_job=None; self.root.after(int(self.args.interval*1000),self.refresh)
        if self.probe_job is not None and self.probe_job.done():
            try:
                r=self.probe_job.result(); self.note.set(f"Probe initialized; {r['first_page_tools']} tools on first page; more pages: {r['more_pages']}. No tool calls made.")
            except Exception: self.note.set('Probe failed; inspect local configuration, environment and SDK. No diagnostic secrets displayed.')
            self.probe_job=None; self.update_probe_button()
        self.root.after(100,self.tick)
    def update_probe_button(self):
        selected=self.tree.selection(); allowed=bool(selected and self.tree.item(selected[0],'values')[2]=='Approved' and self.probe_job is None)
        self.probe_button.configure(state='normal' if allowed else 'disabled')
    def probe_selected(self):
        selected=self.tree.selection()
        if not selected or self.probe_job is not None or self.tree.item(selected[0],'values')[2]!='Approved': return
        sid=selected[0]
        if not self.messagebox.askyesno('Local probe','Connect to the selected approved server and list tools? A STDIO executable may have startup side effects. No tool calls will be made.',parent=self.root): return
        self.probe_job=self.executor.submit(lambda:asyncio.run(probe(self.args.config,self.args.state,sid)))
        self.note.set('Explicit local probe in progress…'); self.update_probe_button()
    def close(self):
        self.closed=True; self.executor.shutdown(wait=False,cancel_futures=True); self.root.destroy()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--config'); p.add_argument('--state'); p.add_argument('--status'); p.add_argument('--gpu'); p.add_argument('--interval',type=float,default=3)
    a=p.parse_args()
    if bool(a.config)!=bool(a.state) or not 1<=a.interval<=60: p.error('Provide both config and state, and an interval of 1–60 seconds')
    import tkinter as tk
    root=tk.Tk(); Dashboard(root,a); root.mainloop()
if __name__=='__main__': main()
