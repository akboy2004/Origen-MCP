"""Local operator control of owner-only GitHub OAuth clients. No admin MCP tools."""
import argparse
import asyncio
import contextvars
import functools
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
from managed_enrollment import EnrollmentRegistry
from persistent_audit import AuditJournal

ISSUER = "https://github.com"
_current = contextvars.ContextVar("origen_operation", default=None)


def identity(subject, client):
    if (not isinstance(subject,str) or not re.fullmatch('[1-9][0-9]{0,19}',subject) or
            not isinstance(client,str) or not re.fullmatch(r'[!-~]{1,512}',client)):
        raise ValueError("GitHub numeric subject and exact OAuth client ID required")
    return ISSUER,subject,client


def root():
    from private_state import ensure_private
    return ensure_private(Path(os.environ["ORIGEN_STATE_DIR"]))


def key():
    raw=os.environ['ORIGEN_AUDIT_KEY']
    if not re.fullmatch('[a-fA-F0-9]{64}',raw):
        raise ValueError("Use an independent 32-byte audit key in hex")
    return bytes.fromhex(raw)


class Owner:
    def __init__(self, registry, audit, token, login, subject):
        identity(subject,"check")
        if not re.fullmatch("[A-Za-z0-9-]{1,39}",login):
            raise ValueError("GitHub login required")
        self.registry,self.audit,self.token=registry,audit,token
        self.login,self.subject=login.lower(),subject
        self.active=0
        self.calls=[]

    def check(self):
        try:
            t=self.token()
            user=t.claims['login'].lower()
            who=identity(str(t.claims['sub']),t.client_id)
            expires=t.expires_at
            if (self.audit.broken or user!=self.login or who[1]!=self.subject or
                    type(expires) not in (int,float) or not time.time()<expires<float('inf')
                    or not self.registry.allowed(who)):
                raise ValueError()
            # Bound approval to the shorter local enrollment as well as the
            # authenticated grant. Re-read status to detect a racing revocation.
            status = self.registry.local_status(who)
            if not status or status['state'] != 'approved' or status['expires_at'] <= time.time():
                raise ValueError()
            expires = min(expires, status['expires_at'])
            if _current.get() not in (None, (who, expires)):
                raise ValueError()
            return who,expires
        except Exception:
            raise PermissionError("Owner approval required") from None

    def wrap(self,fn):
        @functools.wraps(fn)
        async def invoke(*args,**kwargs):
            now=time.monotonic()
            self.calls=[t for t in self.calls if t>now-60]
            if self.active>=6 or len(self.calls)>=90:
                raise PermissionError("Local request capacity reached")
            self.calls.append(now)
            try: who,expires=self.check()
            except PermissionError:
                self.audit.append('bridge_denied')
                raise
            self.audit.append("bridge_start",who)
            handle=_current.set((who,expires))
            self.active+=1
            event="bridge_failure"
            try:
                async with asyncio.timeout(180):
                    result=await fn(*args,**kwargs)
                    self.check()
                    event="bridge_finish"
                    return result
            except asyncio.CancelledError:
                event="bridge_cancel"
                raise
            except Exception:
                raise RuntimeError("Request denied or unavailable. Check local diagnostics.") from None
            finally:
                self.active-=1
                _current.reset(handle)
                self.audit.append(event,who)
        return invoke


class GuardedTools:
    def __init__(self,app,owner):
        self.app,self.owner=app,owner

    def tool(self,fn=None,**settings):
        def register(f):
            return self.app.tool(**settings)(self.owner.wrap(f))
        return register if fn is None else register(fn)


def public_host(url):
    p=urlsplit(url)
    if (p.scheme!='https' or not p.hostname or not re.fullmatch('[a-z0-9.-]+',p.hostname)
            or url!='https://'+p.hostname or '..' in p.hostname):
        raise ValueError("Use only the reviewed HTTPS origin")
    return p.hostname


class OriginGuard:
    def __init__(self,app,url):
        self.app=app
        self.origin=url.encode()
        self.hosts={public_host(url).encode(),b'127.0.0.1:8767',b'localhost:8767'}
    async def __call__(self,scope,receive,send):
        if scope['type']=='lifespan':
            return await self.app(scope,receive,send)
        if scope['type']=='websocket':
            return await send({'type':'websocket.close','code':1008})
        def headers(k):return [v for name,v in scope['headers'] if name.lower()==k]
        hosts=headers(b'host')
        origins=headers(b'origin')
        consent_origin=(scope.get('path')=='/consent' and origins==[self.origin]
                        and hosts==[self.origin[8:]])
        if (scope['type']!='http' or (scope.get('client') or [None])[0]!='127.0.0.1'
                or len(hosts)!=1 or hosts[0] not in self.hosts
                or (not consent_origin and origins not in ([],[b'https://chatgpt.com']))
                or any(len(headers(k))>1 for k in (b'authorization',b'mcp-session-id',b'mcp-protocol-version'))):
            await send(dict(type='http.response.start',status=403,headers=[(b'cache-control',b'no-store')]))
            return await send(dict(type='http.response.body',body=b''))
        scope=dict(scope,headers=[(k,v) for k,v in scope['headers']
                                 if not k.lower().startswith(b'x-forwarded-') and k.lower() not in (b'forwarded',b'x-real-ip')])
        return await self.app(scope,receive,send)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['init','enroll','approve','revoke','status','checkpoint'])
    p.add_argument('--client')
    p.add_argument('--days',type=int,default=7)
    p.add_argument('--receipt')
    a=p.parse_args()
    base=root()
    if a.action in ('init','checkpoint'):
        secret=key()
        if a.action=='init':
            EnrollmentRegistry(base/'registry.db',create=True).close()
        journal=AuditJournal(base/'audit.db',secret,create=a.action=='init')
        try:print(json.dumps({'checkpoint':journal.verify()}))
        finally:journal.close()
        return
    who=identity(os.environ['ORIGEN_ALLOWED_USER_ID'],a.client)
    r=EnrollmentRegistry(base/'registry.db')
    try:
        if a.action=='enroll':
            if not 1<=a.days<=90: raise ValueError("Choose 1 to 90 days")
            r.register_pending(who,consent_ref=a.receipt,expires_at=time.time()+86400*a.days)
        if a.action=='approve':r.approve(who)
        if a.action=='revoke':
            # Commit the terminal denial first. A stopped or unconfigured Studio
            # helper must never prevent registry revocation.
            r.revoke(who)
            from gateway_v61 import withdraw
            try:
                cleanup = asyncio.run(withdraw(who))
            except Exception:
                cleanup = {'verified': False, 'action': 'Pause Studio and inspect remote jobs locally.'}
            print(json.dumps(dict(**r.local_status(who),studio=cleanup)))
            if not cleanup.get('verified'):
                raise SystemExit(2)
        else:
            print(json.dumps(r.local_status(who)))
    finally:r.close()


if __name__=='__main__':main()
