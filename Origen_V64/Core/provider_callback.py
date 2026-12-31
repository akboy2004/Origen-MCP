"""Optional one-shot loopback code receiver for reviewed ProviderLogin profiles."""
import asyncio
import secrets
from urllib.parse import parse_qsl,urlsplit
from universal_router import RouteDenied

def fields(query):
    pairs=parse_qsl(query,keep_blank_values=True,strict_parsing=True,max_num_fields=20,errors='strict')
    if len(dict(pairs))!=len(pairs):raise ValueError()
    return dict(pairs)

async def authorize(url,profile,open_reviewed,timeout=120):
    from provider_login import ProviderLogin
    if type(profile) is not ProviderLogin or type(timeout) is not int or not 1<=timeout<=150:
        raise RouteDenied('Invalid login profile')
    redirect=urlsplit(profile.redirect)
    args=fields(urlsplit(url).query)
    if (not url.startswith(profile.authorize+'?') or args.get('redirect_uri')!=profile.redirect
        or not profile._attempt or args.get('state')!=profile._attempt[0]
        or redirect.netloc!='127.0.0.1:'+str(redirect.port) or redirect.port<1024):
        raise RouteDenied('Unreviewed callback')
    result=asyncio.get_running_loop().create_future()
    active=set()

    async def respond(reader,writer):
        accepted=False
        try:
            async with asyncio.timeout(3):
                raw=await reader.readuntil(b'\r\n\r\n')
                head,*lines=raw.decode('ascii').split('\r\n')[:-2]
                method,path,proto=head.split(' ')
                if (len(raw)>12288 or len(path)>8100 or method!='GET' or proto!='HTTP/1.1'
                    or not path.startswith('/callback?') or '#' in path
                    or any(ord(c)<33 or ord(c)>126 for c in path)):raise ValueError()
                hosts=[]
                for line in lines:
                    key,sep,value=line.partition(':')
                    if not sep or key.strip()!=key or key.lower() in ('transfer-encoding','content-length','forwarded','origin') or key.lower().startswith('x-forwarded-'):
                        raise ValueError()
                    if key.lower()=='host':hosts.append(value.strip())
                params=fields(path.split('?',1)[1])
                if (hosts!=[redirect.netloc] or set(params)!={'code','state','iss'} or
                    not params['code'] or params['iss']!=profile.security.issuer or
                    not secrets.compare_digest(params['state'],args['state']) or result.done()):
                    raise ValueError()
                accepted=True
                result.set_result(profile.redirect+'?'+path.split('?',1)[1])
        except (ValueError,TypeError,TimeoutError,asyncio.IncompleteReadError,asyncio.LimitOverrunError,OSError):
            pass
        finally:
            code=b'200 OK' if accepted else b'400 Bad Request'
            body=b'Callback received. Return to the local app.' if accepted else b'Invalid callback.'
            try:
                writer.write(b'HTTP/1.1 '+code+b"\r\nCache-Control: no-store\r\nContent-Type: text/plain\r\nReferrer-Policy: no-referrer\r\nContent-Security-Policy: default-src 'none'\r\nConnection: close\r\n\r\n"+body)
            except OSError:pass
            writer.close()

    def receive(reader,writer):
        if len(active)>=6 or result.done():writer.close();return
        task=asyncio.create_task(respond(reader,writer))
        active.add(task)
        task.add_done_callback(active.discard)

    try:
        async with asyncio.timeout(timeout):
            listener=await asyncio.start_server(receive,'127.0.0.1',redirect.port,limit=12288,reuse_address=False)
            async with listener:
                if await open_reviewed(url) is not True:raise RouteDenied('Local login declined')
                return await result
    finally:
        if not result.done():result.cancel()
        pending=tuple(active)
        for task in pending:task.cancel()
        if pending:await asyncio.gather(*pending,return_exceptions=True)

def local_failover(coordinator,profiles,open_reviewed):
    """Bind a trusted local async browser opener. It must get explicit user consent."""
    from provider_login import failover_login
    profiles=dict(profiles)
    async def browser(url):
        q=fields(urlsplit(url).query)
        selected=[p for p in profiles.values() if p._attempt and p._attempt[0]==q['state']]
        if len(selected)!=1:raise RouteDenied('No unique reviewed login')
        return await authorize(url,selected[0],open_reviewed)
    return failover_login(coordinator,profiles,browser)
