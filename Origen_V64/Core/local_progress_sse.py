"""Request-local progress streaming for the synthetic loopback transport only."""
import asyncio
import json
import math
from universal_router import RouteDenied, RouteFailure


def progress_token(meta):
    if type(meta) is not dict or set(meta) != {'progressToken'}:
        raise ValueError('Only progressToken metadata supported')
    token = meta['progressToken']
    if not ((type(token) is str and 0 < len(token) <= 256) or
            (type(token) is int and abs(token) <= 2**53-1)):
        raise ValueError('Invalid progress token')
    return token


def number(value):
    return type(value) in (int, float) and 0 <= value <= 2**53-1 and math.isfinite(value)


class ProgressStream:
    def __init__(self, token, send, recheck):
        self.token = token
        self.send = send
        self.recheck = recheck
        self.lock = asyncio.Lock()
        self.started = self.failed = self.finished = False
        self.accepting = True
        self.last = -1
        self.count = 0

    async def _send(self, event):
        try:
            await self.send(event)
        except BaseException:
            self.failed = True
            raise

    async def _open(self):
        await self.recheck()
        if not self.started:
            self.started = True
            await self._send({'type':'http.response.start','status':200,'headers':[
                (b'cache-control',b'no-store'),(b'x-content-type-options',b'nosniff'),
                (b'content-type',b'text/event-stream; charset=utf-8')]})
        await self.recheck()

    async def _frame(self, encoded, *, final):
        if b'\n' in encoded or b'\r' in encoded:
            raise RouteFailure('Invalid SSE payload')
        await self._send({'type':'http.response.body','body':b'event: message\ndata: '+encoded+b'\n\n','more_body':not final})

    async def progress(self, progress, total=None, message=None):
        async with self.lock:
            if not self.accepting or self.finished: return
            if self.failed: raise RouteFailure('Stream failed')
            # No fabricated progress; ignore invalid or excessive optional notifications.
            if (not number(progress) or progress <= self.last or self.count >= 256 or
                (total is not None and (not number(total) or total < progress)) or
                (message is not None and (type(message) is not str or len(message)>4096))):
                return
            params={'progressToken':self.token,'progress':progress}
            if total is not None: params['total']=total
            if message is not None: params['message']=message
            try:
                encoded=json.dumps({'jsonrpc':'2.0','method':'notifications/progress','params':params},ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
            except (ValueError,UnicodeError): return
            await self._open()
            if not self.accepting: return
            await self._frame(encoded,final=False)
            self.last=progress; self.count+=1

    async def finish(self, encoded):
        self.accepting=False
        async with self.lock:
            if self.finished or self.failed: return
            try: await self._open()
            except RouteDenied:
                if self.started and not self.failed:
                    self.finished=True
                    await self._send({'type':'http.response.body','body':b'','more_body':False})
                    return
                raise
            self.finished=True
            await self._frame(encoded,final=True)

    async def abort(self):
        self.accepting=False
        async with self.lock:
            if self.started and not self.finished and not self.failed:
                self.finished=True
                await self._send({'type':'http.response.body','body':b'','more_body':False})
