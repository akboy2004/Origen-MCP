"""Local-only alert monitor for the actual V34 audited security instance.
Poll on the owning event loop. No email, telemetry, remote administrator API,
user tracking or automatic account lockout from mere denied requests.
"""
import math
import time
from persistent_audit import AuditedManagedSecurity
from secure_connectivity import ConnectivityMonitor


class LocalSecurityAlerts:
    def __init__(self,security,connectivity=None,*,reminder=300,clock=time.monotonic):
        if not isinstance(security,AuditedManagedSecurity): raise ValueError('Audited managed gateway required')
        if connectivity is not None and not isinstance(connectivity,ConnectivityMonitor): raise ValueError('Reviewed connectivity monitor required')
        if type(reminder) not in (int,float) or not math.isfinite(reminder) or not 10<=reminder<=86400: raise ValueError('Invalid reminder interval')
        self.security=security; self.connectivity=connectivity; self.reminder=reminder; self.clock=clock; self._seen={}
    def poll(self):
        now=self.clock(); conditions={}
        try:
            report=self.security.local_report()
            if report['recent_denial_threshold_reached']: conditions['request_denial_burst']='warning'
            if report['paused']: conditions['gateway_paused']='info'
            if self.security.audit_failed or self.security.journal.broken: conditions['audit_unavailable']='critical'
        except Exception: conditions['security_monitor_unavailable']='critical'
        if self.connectivity is not None:
            state=self.connectivity.report()['state']
            if state=='security_review_required': conditions['connectivity_security_fault']='critical'
            elif state in ('degraded','unavailable'): conditions['connectivity_unavailable']='warning'
            elif state=='alternate_recommended': conditions['alternate_endpoint_requires_auth']='warning'
        # Never auto-pause for anonymous traffic bursts or transient outages.
        # Critical local audit/monitor or endpoint security failures pause the
        # shared authorization boundary; do not automatically resume.
        if any(v=='critical' for v in conditions.values()):
            try:
                if not self.security.local_report()['paused']: self.security.pause()
            except Exception: conditions['emergency_pause_unconfirmed']='critical'
        self._seen={k:v for k,v in self._seen.items() if k in conditions}
        new=[]
        for code,severity in conditions.items():
            if code not in self._seen or now-self._seen[code]>=self.reminder:
                self._seen[code]=now; new.append({'code':code,'severity':severity})
        return {'active':[{'code':k,'severity':v} for k,v in conditions.items()], 'new':new}
