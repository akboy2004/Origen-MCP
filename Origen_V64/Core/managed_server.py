"""V26 opt-in local process controller for a reviewed test gateway. Does not
attach to or terminate a pre-existing process. Never exposed as an MCP tool.
"""
from __future__ import annotations
import subprocess, threading, time
from pathlib import Path
from host_supervisor import load_config, local_lock, port_available

class ManagedServer:
    def __init__(self,config):
        self.config=Path(config).resolve(strict=True);self._reviewed=load_config(self.config)
        self._lock=threading.Lock();self._stop=threading.Event();self._thread=None;self._state='idle';self._child=None
    def status(self):
        with self._lock:return self._state
    def _set(self,state):
        with self._lock:self._state=state
    def start(self):
        with self._lock:
            if self._thread is not None and self._thread.is_alive():raise RuntimeError('Managed server already active')
            if load_config(self.config)!=self._reviewed:raise ValueError('Configuration changed; reopen after local review')
            self._stop.clear();self._state='starting';self._thread=threading.Thread(target=self._run,daemon=False);self._thread.start()
    def stop(self):
        self._stop.set() # worker owns the process handle; never kill a PID from a file
    def join(self,timeout=None):
        thread=self._thread
        if thread:thread.join(timeout)
        return thread is None or not thread.is_alive()
    def _run(self):
        try:
            with local_lock(self.config.with_suffix('.lock')):
                failures=[]
                while not self._stop.is_set():
                    c=load_config(self.config)
                    if c!=self._reviewed:self._set('review_required');return
                    if not port_available(c['port']):self._set('port_in_use');return
                    if self._stop.is_set():break
                    with subprocess.Popen([c['python'],c['entry']],cwd=str(Path(c['entry']).parent),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,shell=False) as child:
                        self._child=child;self._set('running')
                        while child.poll() is None and not self._stop.wait(.15):pass
                        if self._stop.is_set() and child.poll() is None:
                            child.terminate()
                            try:child.wait(timeout=10)
                            except subprocess.TimeoutExpired:
                                self._set('stop_timeout_waiting_for_owned_process');child.wait()
                        code=child.wait();self._child=None
                    if self._stop.is_set():break
                    if code==0:self._set('clean_exit');return
                    now=time.monotonic();failures=[t for t in failures if now-t<c['window']]
                    if len(failures)>=c['max_restarts']:self._set('restart_budget_exhausted');return
                    failures.append(now);self._set('backoff');self._stop.wait(min(120,c['delay']*2**(len(failures)-1)))
                self._set('stopped')
        except Exception:self._set('failed_or_locked')


def main():
    import argparse, tkinter as tk
    from tkinter import ttk, messagebox
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--supervisor-config',required=True);a=p.parse_args()
    controller=ManagedServer(a.supervisor_config)
    root=tk.Tk();root.title('Origen MCP — local test server control');root.geometry('520x280');root.minsize(470,250)
    frame=ttk.Frame(root,padding=22);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Local test gateway',font=('TkDefaultFont',19,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Only this window’s managed process. Never attaches to the existing server.',wraplength=450).pack(anchor='w',pady=10)
    state=tk.StringVar(value='Idle');ttk.Label(frame,textvariable=state).pack(anchor='w',pady=8)
    def start():
        if messagebox.askyesno('Start reviewed test gateway','Start the reviewed local test entry? Check that its port differs from the working gateway.',parent=root):
            try:controller.start()
            except Exception:messagebox.showerror('Start refused','Review local config and running process.',parent=root)
    def stop():
        if messagebox.askyesno('Stop managed gateway','Stopping may interrupt active work. Save your project and finish active requests first.',parent=root):controller.stop()
    bar=ttk.Frame(frame);bar.pack(anchor='w');ttk.Button(bar,text='Start',command=start).pack(side='left');ttk.Button(bar,text='Stop',command=stop).pack(side='left',padx=8)
    def refresh():state.set(controller.status());root.after(250,refresh)
    def close():
        if not controller.join(0):
            if not messagebox.askyesno('Close','Stop this managed gateway and close? Save active work first.',parent=root):return
            controller.stop()
            def finish():
                if controller.join(0):root.destroy()
                else:root.after(250,finish)
            finish()
        else:root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);refresh();root.mainloop()
if __name__=='__main__':main()
