"""Opt-in downstream callbacks over an authenticated request's POST/SSE stream."""
import asyncio
import json
import secrets
from secure_interactions import SAMPLE, FORM, SecureInteractions
from universal_router import RouteDenied, RouteFailure


def negotiated(capabilities):
    enabled = set()
    if type(capabilities.get("sampling")) is dict:
        enabled.add(SAMPLE)
    elicitation = capabilities.get("elicitation")
    if type(elicitation) is dict and (not elicitation or type(elicitation.get("form")) is dict):
        enabled.add(FORM)
    return frozenset(enabled)


class LocalDuplex:
    def __init__(self, interactions, consent, *, timeout=45):
        if type(interactions) is not SecureInteractions or not callable(consent):
            raise ValueError("Trusted interactions and consent required")
        if type(timeout) is not int or not 1 <= timeout <= 120:
            raise ValueError("Invalid callback timeout")
        self.interactions = interactions
        self.consent = consent
        self.timeout = timeout
        self.pending = {}

    def resolve(self, session, reply):
        rid = reply.get("id")
        if type(rid) is not str or len(rid) != 36:
            return False
        future = self.pending.get((session, rid))
        if future is None or future.done():
            return False
        if set(reply) == {"jsonrpc", "id", "error"} and type(reply["error"]) is dict:
            future.set_result(None)
        elif set(reply) == {"jsonrpc", "id", "result"} and type(reply["result"]) is dict:
            future.set_result(reply["result"])
        else:
            return False
        return True

    async def call(self, session, stream, verify, sid, params, recheck):
        async def invoke(method, value):
            from mcp.types import ElicitResult, CreateMessageResult
            if len(self.pending) >= 32:
                raise RouteDenied("Callback capacity reached")
            rid = "srv-" + secrets.token_hex(16)
            key = session, rid
            future = asyncio.get_running_loop().create_future()
            self.pending[key] = future
            try:
                async with asyncio.timeout(self.timeout):
                    data = value.model_dump(mode='json', by_alias=True, exclude_none=True) if hasattr(value, 'model_dump') else value
                    raw = json.dumps(dict(jsonrpc="2.0", id=rid, method=method, params=data),
                                     allow_nan=False, separators=(',', ':')).encode()
                    if len(raw) > 1024*1024:
                        raise RouteDenied("Callback limit exceeded")
                    async with stream.lock:
                        await stream._open()
                        if not stream.accepting or stream.failed:
                            raise RouteDenied("Request closed")
                        await stream._frame(raw, final=False)
                    response = await future
                    await recheck()
                    if response is None:
                        raise RouteDenied("Client declined")
                    if method == SAMPLE:
                        if (set(response) - {"role", "model", "content", "stopReason"} or
                                response.get("role") != "assistant" or
                                type(response.get("content")) is not dict or
                                set(response["content"]) != {"type", "text"} or
                                response["content"]["type"] != "text"):
                            raise RouteDenied("Only text sampling responses allowed")
                        return CreateMessageResult.model_validate(response)
                    return ElicitResult.model_validate(response)
            except TimeoutError:
                raise RouteFailure("Client response timed out") from None
            finally:
                self.pending.pop(key, None)
                future.cancel()

        return await self.interactions.call(
            verify, sid, params['name'], params.get('arguments', {}),
            negotiated=session.negotiated,
            handlers={SAMPLE: lambda p: invoke(SAMPLE, p), FORM: lambda p: invoke(FORM, p)},
            consent=self.consent,
            progress_callback=stream.progress if stream.token is not None else None)
