"""Bind two independently verified identities at the FastMCP resource boundary."""
import logging
import time

from bridge_access import identity, public_host
from oauth_fields60 import scope_set

_LOG = logging.getLogger("origen.owner")


def provider_for(github, origin):
    """FastMCP 4.2.9 GitHubProvider returns an upstream token after token swap.

    Only adapt the resource middleware's verify_token. OAuth refresh and revocation
    keep their original token objects and provider-specific ownership checks.
    """
    public_host(origin)

    class BoundGitHubProvider(github):
        async def verify_token(self, token):
            # Preserve upstream outages as failures, never use cached local approval
            # instead of a valid grant. This verifies the mapping and provider.
            verified = await super().verify_token(token)
            if verified is None:
                return None
            try:
                # Read the downstream client only from the verified access JWT.
                grant = self.jwt_issuer.verify_token(token, expected_token_use="access")
                if (grant["iss"] != origin + "/" or grant["aud"] != origin + "/mcp"
                        or grant.get("fastmcp_grant") is not None
                        or type(grant["exp"]) is not int or not grant["exp"] > time.time()
                        or not isinstance(grant["jti"], str) or not grant["jti"]
                        or scope_set(grant["scope"]) != {"read:user"}
                        or "read:user" not in verified.scopes):
                    raise ValueError()
                sub = verified.claims["sub"]
                _, _, client = identity(sub, grant["client_id"])
                if verified.subject != sub or verified.client_id != sub:
                    raise ValueError()
                expiry = grant["exp"]
                if verified.expires_at is not None:
                    if type(verified.expires_at) is not int or verified.expires_at <= time.time():
                        raise ValueError()
                    expiry = min(expiry, verified.expires_at)
                # Do not mutate the verifier's cached user object across clients.
                # Never propagate GitHub credentials, profile details or broader
                # scopes into the MCP request context.
                return verified.model_copy(update=dict(
                    token=token, client_id=client, expires_at=expiry, scopes=["read:user"],
                    claims=dict(sub=sub, login=verified.claims["login"])))
            except Exception:
                _LOG.warning("owner_grant_binding_denied")
                return None

    return BoundGitHubProvider
