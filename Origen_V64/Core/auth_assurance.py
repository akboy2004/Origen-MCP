"""Opt-in provider-asserted authentication assurance for verified ACCESS tokens.
Not a WebAuthn relying party, OAuth server or proof of device possession. Configure
exact ACR meanings with the actual identity provider before using this policy.
"""
from dataclasses import dataclass, replace
import math
import time
from gateway_security import VerifiedAccess
from universal_router import RouteDenied


def _valid_string(value):
    return type(value) is str and 0 < len(value) <= 512 and all(32 < ord(c) < 127 for c in value)


@dataclass(frozen=True)
class AssurancePolicy:
    issuer: str
    audience: str
    accepted_acr: frozenset[str]
    max_age_seconds: int
    required_amr: frozenset[str] = frozenset()
    provider_mapping_reviewed: bool = False

    def __post_init__(self):
        if (not _valid_string(self.issuer) or not self.issuer.startswith('https://')
                or not _valid_string(self.audience)
                or type(self.accepted_acr) is not frozenset or not self.accepted_acr
                or not all(_valid_string(x) for x in self.accepted_acr)
                or type(self.required_amr) is not frozenset
                or not all(_valid_string(x) for x in self.required_amr)
                or type(self.max_age_seconds) is not int
                or not 1 <= self.max_age_seconds <= 86400
                or self.provider_mapping_reviewed is not True):
            raise ValueError('Explicit reviewed provider assurance mapping required')

    def restrict(self, access, verified_claims):
        """Call only INSIDE the reviewed verifier, never on user-supplied claims.
        Cap admission expiry so the existing gateway also fails closed at the
        authentication age limit, including at subsequent permission checks.
        """
        try:
            if (type(access) is not VerifiedAccess or access.issuer != self.issuer
                    or self.audience not in access.audiences
                    or verified_claims['iss'] != access.issuer
                    or verified_claims['sub'] != access.subject
                    or verified_claims['client_id'] != access.client_id):
                raise ValueError
            acr = verified_claims['acr']
            if not _valid_string(acr) or acr not in self.accepted_acr:
                raise ValueError
            amr = verified_claims.get('amr', [])
            if type(amr) is not list or len(amr) > 32 or not all(_valid_string(x) for x in amr):
                raise ValueError
            if not self.required_amr.issubset(amr):
                raise ValueError
            auth_time = verified_claims['auth_time']
            iat = verified_claims['iat']
            now = time.time()
            if any(type(x) not in (int, float) or not math.isfinite(x) for x in (auth_time, iat)):
                raise ValueError
            if not 0 < auth_time <= iat <= now:
                raise ValueError
            deadline = min(access.expires_at, auth_time + self.max_age_seconds)
            if deadline <= now:
                raise ValueError
            return replace(access, expires_at=deadline)
        except Exception:
            raise RouteDenied('Required authentication assurance unavailable') from None


def reviewed_policy(policy, issuer, audience):
    if policy is None:
        return None
    if type(policy) is not AssurancePolicy or (policy.issuer, policy.audience) != (issuer, audience):
        raise ValueError('Assurance policy must match reviewed issuer and audience')
    return policy
