"""Local in-process administration for an audited managed gateway.
Never register these functions as tools or call from an HTTP handler.
The trusted host runs this on the security instance's owning event loop.
"""
from persistent_audit import AuditedManagedSecurity, AuditError
import hmac

class LocalAdmin:
    def __init__(self,security):
        if not isinstance(security,AuditedManagedSecurity): raise ValueError('Audited managed gateway required')
        self.security=security
    def overview(self): return self.security.local_overview()
    def _identity(self,tag):
        if type(tag) is not str or len(tag)!=32 or any(c not in '0123456789abcdef' for c in tag): raise ValueError('Exact local principal tag required')
        matches=[i for i in self.security.policies if hmac.compare_digest(self.security.journal.principal(i),tag)]
        if len(matches)!=1: raise ValueError('Unknown local principal')
        return matches[0]
    def approve(self,tag,*,confirm):
        if confirm!=f'APPROVE {tag}': raise ValueError('Explicit local confirmation required')
        self.security.approve_local(self._identity(tag))
    def revoke(self,tag,*,confirm):
        if confirm!=f'REVOKE {tag}': raise ValueError('Explicit local confirmation required')
        self.security.revoke_identity(self._identity(tag))
    def pause(self): self.security.pause()
    def resume(self,*,confirm):
        if confirm!='RESUME': raise ValueError('Explicit local confirmation required')
        self.security.resume()
