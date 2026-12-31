"""Local OAuth authorization code lifecycle with S256. No public callback listener."""
import asyncio
import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode, urlsplit, parse_qsl
import httpx
import json
from assured_gateway import AssuredManagedSecurity
from result_fidelity import unique_object
from universal_router import RouteDenied
from oauth_fields60 import scope_set


class ProviderLogin:
    """One instance per trusted local login UI. Provider endpoints are operator settings."""
    def __init__(self, security, *, authorize_url, token_url, client_id, redirect_uri, scopes):
        if type(security) is not AssuredManagedSecurity:
            raise ValueError("Assured security required")
        issuer = urlsplit(security.issuer)
        for url in (authorize_url, token_url, redirect_uri):
            p = urlsplit(url)
            if (not url.isascii() or any(ord(c) <= 32 or ord(c)==127 for c in url)
                    or any(c in url for c in "@?#\\") or not p.path.startswith("/")):
                raise ValueError("Invalid endpoint")
            if url == redirect_uri:
                if p.scheme!="http" or p.hostname!="127.0.0.1" or not p.port or p.path!="/callback":
                    raise ValueError("Exact loopback callback required")
            elif p.scheme!="https" or p.netloc!=issuer.netloc:
                raise ValueError("Issuer-bound HTTPS endpoint required")
        if len({authorize_url, token_url, redirect_uri})!=3:
            raise ValueError("Distinct endpoints required")
        if not isinstance(scopes, frozenset) or not scopes or not all(
                type(s) is str and s and s.isascii() and s.isprintable() and ' ' not in s
                for s in [client_id,*scopes]) or "offline_access" in scopes:
            raise ValueError("Reviewed client and scopes required")
        scope_set(" ".join(sorted(scopes)))
        self.security, self.scopes, self.client = security, scopes, client_id
        self.authorize, self.exchange, self.redirect = authorize_url, token_url, redirect_uri
        self._attempt = None

    def begin(self):
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        self._attempt = state, verifier, time.monotonic()+180, self.security._epoch
        assurance = self.security._assurance
        return self.authorize+"?"+urlencode(dict(client_id=self.client, redirect_uri=self.redirect,
            resource=self.security.audience, scope=" ".join(sorted(self.scopes)), state=state,
            code_challenge=challenge, code_challenge_method="S256", response_type="code",
            acr_values=" ".join(sorted(assurance.accepted_acr)), max_age=assurance.max_age_seconds))

    def cancel(self):
        self._attempt=None

    async def finish(self, callback):
        attempt,self._attempt=self._attempt,None
        try:
            if not attempt or not callback.isascii() or any(ord(c)<33 or ord(c)>126 for c in callback) or len(callback)>8192 or not callback.startswith(self.redirect+"?") or "#" in callback:
                raise ValueError()
            state,verifier,deadline,epoch=attempt
            pairs=parse_qsl(callback.split("?",1)[1],strict_parsing=True,keep_blank_values=True,max_num_fields=3)
            args=dict(pairs)
            if (len(args)!=len(pairs) or set(args)!={"code","state","iss"} or
                    not secrets.compare_digest(args["state"],state) or args["iss"]!=self.security.issuer
                    or not args["code"] or time.monotonic()>=deadline or epoch!=self.security._epoch):
                raise ValueError()
            async with asyncio.timeout(15), httpx.AsyncClient(follow_redirects=False,trust_env=False) as client:
                async with client.stream("POST",self.exchange,data=dict(client_id=self.client,code=args["code"],
                        redirect_uri=self.redirect,grant_type="authorization_code", code_verifier=verifier,
                        resource=self.security.audience),headers={"Accept":"application/json","Accept-Encoding":"identity"}) as res:
                    if res.status_code!=200 or res.headers.get('content-type','').split(';')[0].strip().lower()!='application/json' or res.headers.get('content-encoding','identity')!='identity':
                        raise ValueError()
                    raw=bytearray()
                    async for part in res.aiter_bytes():
                        if len(raw)+len(part)>65536: raise ValueError()
                        raw.extend(part)
            data=json.loads(raw.decode(),object_pairs_hook=unique_object)
            if data["token_type"].lower()!="bearer": raise ValueError()
            verify=self.security.bind_token(data["access_token"])
            async with self.security.request(verify) as h:
                access=self.security._active[h].access
                if (access.client_id!=self.client or access.scopes!=self.scopes or
                        time.monotonic()>=deadline or epoch!=self.security._epoch):
                    raise ValueError()
                return self.security.bind_token(data["access_token"],expected=access)
        except Exception:
            raise RouteDenied("Login failed or expired") from None


def failover_login(coordinator, profiles, authorize_in_browser):
    """Return a guarded context manager. Browser helper must be trusted local code."""
    from failover_session import FreshSessionFailover
    if type(coordinator) is not FreshSessionFailover or not callable(authorize_in_browser):
        raise ValueError("Reviewed coordinator required")
    profiles = dict(profiles)
    if set(profiles) != set(coordinator.endpoints):
        raise ValueError("One login profile per endpoint required")
    pins={}
    def enrollment(url, fresh):
        security=profiles[url].security
        return (security._provider is coordinator.verifiers[url] and
                security._valid(fresh) and not security.audit_failed and
                pins.get(url)==(security._epoch,security._generation.get(fresh.identity),fresh.scopes,fresh.credential_id))
    async def login(endpoint):
        profile = profiles[endpoint.url]
        if (type(profile) is not ProviderLogin or
                profile.security._provider is not coordinator.verifiers[endpoint.url]):
            raise RouteDenied("Unreviewed login")
        try:
            callback = await authorize_in_browser(profile.begin())
            bound = await profile.finish(callback)
            if bound.expected.identity != coordinator.identities[endpoint.url]:
                raise RouteDenied("Endpoint identity mismatch")
            security=profile.security
            pins[endpoint.url]=(security._epoch,security._generation[bound.expected.identity],
                                bound.expected.scopes,bound.expected.credential_id)
            return bound.token
        finally:
            profile.cancel()
    return coordinator.new_session(login, guarded=True, enrollment=enrollment)
