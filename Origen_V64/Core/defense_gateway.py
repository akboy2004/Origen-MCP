"""Opt-in trusted-host defense layer for the existing GatewaySecurity boundary.
No HTTP listener, no new tool permissions, no implicit authentication. All methods
including pause/resume and audit export are for the trusted local host only.
Single event loop; no cross-process/global limiter or persistent kill switch.
"""
from collections import deque, Counter
from contextlib import asynccontextmanager
import hashlib
import hmac
import json
import math
import secrets
import time
from gateway_security import GatewaySecurity, _Handle
from universal_router import RouteDenied


class _Bucket:
    def __init__(self, capacity, period):
        self.capacity = capacity
        self.rate = capacity / period
        self.tokens = float(capacity)
        self.last = time.monotonic()

    def take(self):
        now = time.monotonic()
        self.tokens = min(self.capacity, self.tokens + max(0, now-self.last)*self.rate)
        self.last = now
        if self.tokens < 1:
            return False
        self.tokens -= 1
        return True


class DefenseGatewaySecurity(GatewaySecurity):
    """Rate limit request admission, not payload size or internal tool checks.

    Instantiate once per reviewed deployment and pass the same instance to all
    existing adapters. Rates are local operator settings, never remote fields.
    Pre-auth budget is shared, so a flood may temporarily deny legitimate users.
    """
    def __init__(self, issuer, audience, policies, *, global_burst=240,
                 owner_burst=120, period=60, owner_active=16,
                 event_capacity=2048, alert_threshold=10, alert_window=60,
                 start_paused=True, **kwargs):
        for n, cap in ((global_burst, 100000), (owner_burst, 100000),
                       (owner_active,4096), (event_capacity,100000),
                       (alert_threshold,100000)):
            if type(n) is not int or not 1<=n<=cap:
                raise ValueError('Invalid local defense setting')
        for n in (period, alert_window):
            if type(n) not in (int,float) or not math.isfinite(n) or not 0<n<=86400:
                raise ValueError('Invalid local defense time')
        if type(start_paused) is not bool or alert_threshold>event_capacity:
            raise ValueError('Invalid local defense setting')
        super().__init__(issuer, audience, policies, **kwargs)
        self._paused = start_paused
        self._epoch = 0
        self._global_bucket = _Bucket(global_burst, period)
        self._owner_buckets = {i:_Bucket(owner_burst, period) for i in self.policies}
        self._owner_active = owner_active
        self._events = deque(maxlen=event_capacity)
        self._counts = Counter()
        self._seq = 0
        self._log_key = secrets.token_bytes(32)
        self._alert_threshold = alert_threshold
        self._alert_window = alert_window
        self._failures = deque(maxlen=alert_threshold)
        self._record('startup_paused' if start_paused else 'startup_enabled')

    def _record(self, event, identity=None):
        # Fixed event vocabulary only. Never log raw token, username, client ID,
        # arguments, tool result, path, exception, resource URI or session ID.
        self._seq += 1
        self._counts[event] += 1
        item = {'sequence':self._seq, 'unix_time':time.time(), 'event':event}
        if identity in self.policies:
            item['principal_tag'] = hmac.new(self._log_key,
                json.dumps(identity,ensure_ascii=True,separators=(',',':')).encode(),
                hashlib.sha256).hexdigest()[:32]
        self._events.append(item)
        if event in {'request_denied','global_rate_limited','owner_rate_limited',
                     'owner_capacity','authorization_denied'}:
            self._failures.append(time.monotonic())

    def _valid(self, access):
        return not self._paused and super()._valid(access)

    @asynccontextmanager
    async def request(self, verify):
        if self._paused:
            self._record('paused_request')
            raise RouteDenied('Gateway paused')
        if not self._global_bucket.take():
            self._record('global_rate_limited')
            raise RouteDenied('Request admission unavailable')
        epoch = self._epoch
        entered = False
        classified = False
        try:
            async with super().request(verify) as handle:
                identity = self._active[handle].access.identity
                if self._paused or epoch != self._epoch:
                    raise RouteDenied('Gateway paused or changed')
                if sum(e.access.identity == identity for e in self._active.values()) > self._owner_active:
                    self._record('owner_capacity', identity)
                    classified = True
                    raise RouteDenied('Request admission unavailable')
                if not self._owner_buckets[identity].take():
                    self._record('owner_rate_limited', identity)
                    classified = True
                    raise RouteDenied('Request admission unavailable')
                self._record('request_admitted', identity)
                entered = True
                try:
                    yield handle
                finally:
                    self._record('request_closed', identity)
        except RouteDenied:
            if not entered and not classified:
                self._record('request_denied')
            raise

    async def authorize(self, principal, server_id, action, key=None):
        allowed = await super().authorize(principal, server_id, action, key)
        entry = self._active.get(principal) if type(principal) is _Handle else None
        self._record('authorization_allowed' if allowed else 'authorization_denied',
                     entry.access.identity if entry else None)
        return allowed

    def pause(self):
        """Local emergency admission stop; cannot undo already dispatched work."""
        self._paused = True
        self._epoch += 1
        for identity in self.policies:
            self._generation[identity] += 1
        self._record('local_pause')

    def resume(self):
        """Explicit local action only. Does not restore old request handles."""
        self._epoch += 1
        self._paused = False
        self._record('local_resume')

    def revoke_identity(self, identity):
        super().revoke_identity(identity)
        self._record('local_identity_revoked', identity)

    def enable_identity(self, identity):
        super().enable_identity(identity)
        self._record('local_identity_enabled', identity)

    def local_report(self):
        """Bounded in-memory evidence, not a tamper-proof or persistent audit log."""
        now = time.monotonic()
        while self._failures and now-self._failures[0] > self._alert_window:
            self._failures.popleft()
        return {'paused':self._paused, 'active_requests':len(self._active),
                'opening_requests':self._opening, 'counts':dict(self._counts),
                'recent_denial_threshold_reached':len(self._failures)>=self._alert_threshold,
                'events_dropped':self._seq-len(self._events),
                'events':[dict(e) for e in self._events]}
