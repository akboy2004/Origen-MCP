"""Opt-in recovery of a single locally owned, already provisioned named tunnel.
No DNS provisioning, credential creation, Quick Tunnel or alternate URL launch.
All calls are local and require independently verified deployment prerequisites.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time
import uuid
from connectivity import executable, file_path, hostname, origin


def _digest(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def _private_dir(p):
    if p.resolve(strict=True)!=p or not p.is_dir(): raise ValueError('Canonical private directory required')
    if os.name!='nt' and (p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077):
        raise ValueError('Owner-only config directory required')


def _read_config(p):
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result: raise ValueError('Duplicate configuration field')
            result[k]=v
        return result
    with p.open('rb') as f: raw=f.read(32769)
    if len(raw)>32768: raise ValueError('Configuration too large')
    return json.loads(raw,object_pairs_hook=unique)


class NamedConnectorRecovery:
    """Single trusted local caller, tick periodically (e.g. every 2s).
    Explicit start only; a security failure stops the owned connector and latches.
    A fresh object and explicit review are needed after failure. Never attach to
    existing cloudflared processes. Provider replica routing is outside this API.
    """
    def __init__(self,binary,config,*,host,tunnel_id,port,gate,max_restarts=3,delay=5,window=300,clock=time.monotonic,spawn=subprocess.Popen):
        self.host=hostname(host); self.tunnel_id=str(uuid.UUID(tunnel_id)); self.origin=origin(port)
        if self.tunnel_id!=tunnel_id: raise ValueError('Canonical UUID required')
        if not callable(gate): raise ValueError('Independent trusted gate required')
        if any(type(n) is not int or not lo<=n<=hi for n,lo,hi in ((max_restarts,0,10),(delay,1,120),(window,60,86400))): raise ValueError('Invalid recovery budget')
        self.binary,self.binary_hash=executable(binary,'cloudflared'); self.config=file_path(config,private=True)
        _private_dir(self.config.parent)
        c=_read_config(self.config)
        if type(c) is not dict or set(c)!={'tunnel','credentials-file','ingress'}: raise ValueError('Exact named tunnel config required')
        self.cred=file_path(c['credentials-file'],private=True)
        if c!={'tunnel':self.tunnel_id,'credentials-file':str(self.cred),'ingress':[{'hostname':self.host,'service':self.origin},{'service':'http_status:404'}]}: raise ValueError('Unexpected tunnel route')
        self.config_hash=_digest(self.config); self.cred_hash=_digest(self.cred)
        self.gate=gate; self.clock=clock; self.spawn=spawn; self.max_restarts=max_restarts; self.delay=delay; self.window=window
        self.state='idle'; self._child=None; self._failures=[]; self._next=None
    def _valid(self):
        try:
            _private_dir(self.config.parent)
            return (self.gate('https://'+self.host+'/mcp') is True and
                    executable(self.binary,'cloudflared')==(self.binary,self.binary_hash) and
                    file_path(self.config,private=True)==self.config and _digest(self.config)==self.config_hash and
                    file_path(self.cred,private=True)==self.cred and _digest(self.cred)==self.cred_hash)
        except Exception:return False
    def _stop_owned(self):
        child=self._child
        if child is None:return True
        try:
            if child.poll() is None:
                child.terminate()
                try:child.wait(timeout=3)
                except subprocess.TimeoutExpired:child.kill();child.wait(timeout=3)
            else:child.wait(timeout=1)
            self._child=None; return True
        except Exception:return False
    def _fault(self):
        self.state='security_review_required' if self._stop_owned() else 'stop_unconfirmed'
        self._next=None
    def _launch(self):
        if not self._valid(): self._fault(); return
        # No inherited OAuth secrets, token env flags, or proxy credentials.
        env={k:os.environ[k] for k in ('SystemRoot','WINDIR','SYSTEMROOT','TEMP','TMP','TMPDIR','LANG','LC_ALL') if k in os.environ}
        try:
            self._child=self.spawn([self.binary,'tunnel','--config',str(self.config),'run',self.tunnel_id],cwd=str(self.config.parent),env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,shell=False)
            self.state='process_running'; self._next=None
        except OSError:self.state='launch_failed';self._next=None
    def start(self,*,confirm):
        if confirm!='START REVIEWED EXISTING TUNNEL' or self.state!='idle':raise ValueError('Explicit first start required')
        self._launch();return self.report()
    def tick(self):
        if self.state=='stop_unconfirmed': self._fault(); return self.report()
        if self.state not in ('process_running','backoff'): return self.report()
        if not self._valid():self._fault();return self.report()
        now=self.clock()
        if self.state=='process_running':
            code=self._child.poll()
            if code is None:return self.report()
            self._child.wait();self._child=None
            if code==0:self.state='clean_exit';return self.report()
            self._failures=[t for t in self._failures if now-t<self.window]
            if len(self._failures)>=self.max_restarts:self.state='restart_budget_exhausted';return self.report()
            self._failures.append(now);self._next=now+min(120,self.delay*2**(len(self._failures)-1));self.state='backoff'
        elif now>=self._next:self._launch()
        return self.report()
    def stop(self):
        self.state='stopped' if self._stop_owned() else 'stop_unconfirmed';self._next=None;return self.report()
    def report(self):
        return {'state':self.state,'endpoint':'https://'+self.host+'/mcp','restart_attempts_scheduled':len(self._failures),'actual_remote_health_verified':False,'automatic_command_replay':False}
