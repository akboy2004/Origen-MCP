"""Trusted local connectivity monitor. No listener, tunnel launch, DNS edits,
credential forwarding, command retries or public exposure. Provider replicas
handle same-URL transport redundancy; alternate URLs require fresh client auth.
"""
from dataclasses import dataclass
from urllib.parse import urlsplit
import http.client
import math
import re
import ssl
import time
from connectivity import hostname


def exact_endpoint(url):
    if type(url) is not str or not url.isascii() or any(c.isspace() for c in url):
        raise ValueError('Exact reviewed HTTPS URL required')
    p=urlsplit(url)
    if p.scheme!='https' or p.path!='/mcp' or p.query or p.fragment or not p.hostname:
        raise ValueError('Exact reviewed HTTPS MCP endpoint required')
    host=hostname(p.hostname)
    if url!='https://'+host+'/mcp':
        raise ValueError('Noncanonical endpoint')
    return url


@dataclass(frozen=True)
class ReviewedEndpoint:
    url: str
    provider: str
    issuer: str
    audience: str
    def __post_init__(self):
        exact_endpoint(self.url)
        if self.provider not in ('cloudflare-named','tailscale-funnel'):
            raise ValueError('Only reviewed stable public routes')
        if (type(self.issuer) is not str or not self.issuer.startswith('https://')
                or not self.issuer.isascii() or any(c.isspace() for c in self.issuer)):
            raise ValueError('Reviewed HTTPS issuer required')
        # Conservative resource-bound profile. Existing audience aliases need
        # a separately reviewed binding, not an automatic relaxation.
        if self.audience!=self.url:
            raise ValueError('Endpoint-specific audience required')


def probe(endpoint, *, timeout=4):
    """Two anonymous negative probes. TLS verification is default, no redirects,
    no actual bearer credentials, no response body consumption. A 401 is only
    evidence of negative admission, not full OAuth or application identity proof.
    """
    if type(endpoint) is not ReviewedEndpoint:
        raise ValueError('Reviewed endpoint required')
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or not 0<timeout<=15:
        raise ValueError('Invalid timeout')
    host=urlsplit(endpoint.url).hostname
    for invalid in (False,True):
        conn=http.client.HTTPSConnection(host,timeout=timeout,context=ssl.create_default_context())
        try:
            headers={'Accept':'application/json, text/event-stream','Cache-Control':'no-cache'}
            if invalid: headers['Authorization']='Bearer origen-negative-probe-not-a-token'
            conn.request('GET','/mcp',headers=headers)
            result=conn.getresponse()
            challenge=result.getheader('WWW-Authenticate','')
            if result.status in (429,502,503,504): return 'unavailable'
            if result.status!=401 or not re.match(r'^\s*Bearer(?:\s|$)',challenge,re.I):
                return 'security_fault'
        except ssl.SSLError:
            return 'security_fault'
        except (OSError,http.client.HTTPException):
            return 'unavailable'
        finally:
            conn.close()
    return 'negative_probe_passed'


class ConnectivityMonitor:
    """Automatic recommendation among already reviewed and already published
    endpoints. Never connects an MCP session or changes an external route.
    Trusted gate must independently check the live release/auth binding each poll.
    A security fault latches the whole monitor until local explicit reset.
    Ordinary outages never cause an auth downgrade or replay.
    Single local caller; poll at a conservative interval (default 30 seconds).
    """
    def __init__(self,endpoints,*,gate,check=probe,failures=2,interval=30,clock=time.monotonic):
        self.endpoints=tuple(endpoints)
        if not 1<=len(self.endpoints)<=4 or any(type(e) is not ReviewedEndpoint for e in self.endpoints):
            raise ValueError('One to four reviewed endpoints required')
        if len({e.url for e in self.endpoints})!=len(self.endpoints): raise ValueError('Duplicate endpoint')
        if not callable(gate) or not callable(check): raise ValueError('Trusted gate and probe required')
        if type(failures) is not int or not 1<=failures<=10: raise ValueError('Invalid failure threshold')
        if type(interval) not in (int,float) or not math.isfinite(interval) or not 5<=interval<=3600: raise ValueError('Invalid interval')
        self.gate=gate; self.check=check; self.threshold=failures; self.interval=interval; self.clock=clock
        self.current=None; self._last=None; self._fault=False; self._counts={e.url:0 for e in self.endpoints}
        self._state='not_checked'; self._statuses={}
    def reset(self,*,confirm):
        if confirm!='RESET CONNECTIVITY REVIEW': raise ValueError('Explicit local review required')
        self._fault=False; self._last=None; self.current=None; self._state='not_checked'; self._statuses={}
        self._counts={e.url:0 for e in self.endpoints}
    def _blocked(self):
        self._fault=True; self.current=None; self._state='security_review_required'; return self.report()
    def poll(self):
        if self._fault: return self.report()
        now=self.clock()
        # Recheck the authorization gate even if network probes are throttled.
        try:
            if any(self.gate(e) is not True for e in self.endpoints): return self._blocked()
        except Exception: return self._blocked()
        if self._last is not None and now-self._last<self.interval: return self.report()
        self._last=now; self._statuses={}
        for e in self.endpoints:
            try: status=self.check(e)
            except Exception: status='security_fault'
            if status not in ('negative_probe_passed','unavailable'):
                self._statuses[e.url]='security_fault'; return self._blocked()
            self._statuses[e.url]=status
            self._counts[e.url]=0 if status=='negative_probe_passed' else self._counts[e.url]+1
        try:
            if any(self.gate(e) is not True for e in self.endpoints): return self._blocked()
        except Exception: return self._blocked()
        healthy=[e for e in self.endpoints if self._statuses[e.url]=='negative_probe_passed']
        if self.current and self._statuses[self.current]=='negative_probe_passed':
            self._state='available'; return self.report()
        if self.current and self._counts[self.current]<self.threshold:
            self._state='degraded'; return self.report()
        old=self.current
        self.current=healthy[0].url if healthy else None
        self._state=('alternate_recommended' if old and self.current and self.current!=old else
                     'available' if self.current else 'unavailable')
        return self.report()
    def report(self):
        return {'state':self._state,'recommended_endpoint':self.current if self._state in ('available','alternate_recommended') else None,
                'statuses':dict(self._statuses),'fresh_client_authentication_required':True,
                'automatic_command_replay':False,'network_configuration_changed':False}
