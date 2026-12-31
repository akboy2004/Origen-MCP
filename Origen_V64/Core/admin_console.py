"""Trusted LOCAL desktop admin. No listener, remote tool or independent login.
Create on the audited gateway's owning main thread/event loop, with a trusted
local gate. Tk must not be shared with another thread. No network probes in UI.
"""
import asyncio
import threading
from local_admin import LocalAdmin
from local_security_alerts import LocalSecurityAlerts

class AdminConsole:
    def __init__(self, admin, alerts, gate):
        if not isinstance(admin,LocalAdmin) or not isinstance(alerts,LocalSecurityAlerts) or alerts.security is not admin.security or not callable(gate):
            raise ValueError('One audited host and local deployment gate required')
        self.admin=admin; self.alerts=alerts; self.gate=gate
        self.thread=threading.get_ident(); self.loop=asyncio.get_running_loop()
        if threading.current_thread() is not threading.main_thread(): raise RuntimeError('Main thread required')
    def _check(self):
        if threading.get_ident()!=self.thread or asyncio.get_running_loop() is not self.loop: raise RuntimeError('Owning loop required')
    def snapshot(self):
        self._check()
        alerts=self.alerts.poll(); info=self.admin.overview()
        return {'paused':info['paused'],'audit_failed':info['audit_failed'], 'audit_records':info['checkpoint'][0], 'enrollments':info['enrollments'],'alerts':alerts['active']}
    def _ready(self):
        self._check()
        # Gate is trusted, synchronous, nonblocking and independent of this UI.
        # A saved report or an operator clicking a button is not sufficient.
        if self.gate() is not True: raise PermissionError('Deployment gate not satisfied')
        if any(x['severity']=='critical' for x in self.alerts.poll()['active']): raise PermissionError('Critical security fault')
    def approve(self,tag,confirm):
        self._ready(); self.admin.approve(tag,confirm=confirm)
    def revoke(self,tag,confirm):
        self._check()
        try: self.admin.revoke(tag,confirm=confirm)
        except Exception:
            # If a confirmed registry revocation fails, close admission rather than
            # claiming the access was revoked. Mistyped confirmation has no effect.
            if confirm=='REVOKE '+tag:
                self.admin.pause()
            raise
    def pause(self): self._check(); self.admin.pause()
    def resume(self,confirm): self._ready(); self.admin.resume(confirm=confirm)

class DesktopAdmin:
    def __init__(self,root,controller):
        import tkinter as tk
        from tkinter import ttk
        if not isinstance(controller,AdminConsole): raise ValueError('Trusted admin controller required')
        controller._check(); self.root=root;self.c=controller;self.closed=False
        root.title('Origen — Local administration'); root.geometry('860x500')
        f=ttk.Frame(root,padding=12);f.pack(fill='both',expand=True)
        ttk.Label(f,text='Managed Origen access — local owner only',font=('TkDefaultFont',15,'bold')).pack(anchor='w')
        self.status=tk.StringVar();self.alert=tk.StringVar();self.message=tk.StringVar();self.confirm=tk.StringVar()
        for v in (self.status,self.alert,self.message): ttk.Label(f,textvariable=v,wraplength=800).pack(anchor='w',pady=4)
        self.tree=ttk.Treeview(f,columns=('state','expiry'),show='tree headings',selectmode='browse',height=9)
        self.tree.heading('#0',text='Verified principal tag (not hardware ID)');self.tree.column('#0',width=340)
        self.tree.heading('state',text='State');self.tree.heading('expiry',text='Expiry (UTC)');self.tree.pack(fill='both',expand=True)
        ttk.Label(f,text='Type APPROVE or REVOKE plus full selected tag, or RESUME.').pack(anchor='w')
        ttk.Entry(f,textvariable=self.confirm).pack(fill='x')
        b=ttk.Frame(f);b.pack(fill='x',pady=8)
        for label,op in [('Approve','approve'),('Revoke','revoke'),('Emergency pause','pause'),('Resume','resume')]:
            ttk.Button(b,text=label,command=lambda op=op:self.action(op)).pack(side='left',padx=3)
        root.protocol('WM_DELETE_WINDOW',self.close);self.refresh()
    def refresh(self):
        from datetime import datetime,timezone
        try:
            s=self.c.snapshot();self.status.set(('PAUSED' if s['paused'] else 'Enabled')+' | audit records: '+str(s['audit_records'])+(' | AUDIT FAILURE' if s['audit_failed'] else ''))
            self.alert.set('Alerts: '+(', '.join(x['severity']+': '+x['code'] for x in s['alerts']) or 'None currently reported'))
            keep=self.tree.selection(); existing=set(self.tree.get_children()); seen=set()
            for row in s['enrollments']:
                tag=row['principal_tag'];status=row['status'] or {}; state=status.get('state','not enrolled');expiry=status.get('expires_at');seen.add(tag)
                try: date=datetime.fromtimestamp(expiry,timezone.utc).isoformat(timespec='seconds') if expiry else '—'
                except (ValueError,OverflowError,OSError): date='Unavailable'
                values=(state,date)
                if tag in existing:self.tree.item(tag,values=values)
                else:self.tree.insert('', 'end',iid=tag,text=tag,values=values)
            for tag in existing-seen:self.tree.delete(tag)
            if keep and keep[0] in seen:self.tree.selection_set(keep[0])
        except Exception:self.status.set('Status unavailable — review local host');self.alert.set('No verified status available')
    def action(self,op):
        selected=self.tree.selection(); confirmation=self.confirm.get(); self.confirm.set('')
        try:
            if op in ('approve','revoke'):
                if len(selected)!=1:raise ValueError('Select one principal')
                getattr(self.c,op)(selected[0],confirmation)
            elif op=='pause':self.c.pause()
            elif op=='resume':self.c.resume(confirmation)
            else:raise ValueError('Unknown action')
            self.message.set('Local action completed; check current status.')
        except Exception:self.message.set('Action failed or denied; verify status. No success assumed.')
        self.refresh()
    def close(self):
        self.closed=True; self.root.destroy()
    async def run(self):
        """Host owns lifecycle. Never call Tk.mainloop alongside asyncio."""
        import time
        self.c._check();next_refresh=0
        try:
            while not self.closed:
                self.root.update()
                if self.closed:break
                if time.monotonic()>=next_refresh:
                    self.refresh();next_refresh=time.monotonic()+2
                await asyncio.sleep(.1)
        finally:
            if not self.closed:self.close()
