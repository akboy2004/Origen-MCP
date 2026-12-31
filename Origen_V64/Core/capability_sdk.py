"""Opt-in adapter for reviewed v1 SDK connector; not SDK v2."""
from contextlib import asynccontextmanager
from sdk_transports import _sdk_version

class V1CapabilitySession:
    def __init__(self,session): self._session=session
    def __getattr__(self,name): return getattr(self._session,name)
    async def read_resource(self,uri):
        from pydantic import AnyUrl
        parsed=AnyUrl(uri)
        if str(parsed)!=uri: raise ValueError('Use the canonical resource URI reported by the server')
        return await self._session.read_resource(parsed)

def v1_capability_connector(connect):
    if not callable(connect): raise ValueError('Trusted connector required')
    @asynccontextmanager
    async def open_session():
        _sdk_version()
        async with connect() as session:
            yield V1CapabilitySession(session)
    return open_session
