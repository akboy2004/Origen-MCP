"""Local, script-free MCP Apps viewer. No server, tool RPC or browser storage."""
from html import escape
from html.parser import HTMLParser
from secure_interactions import SecureInteractions, MIME, _json
from universal_router import RouteDenied

TAGS = frozenset("details summary h1 h2 h3 h4 h5 h6 p strong b em i code pre ol ul li table thead tbody tr td th blockquote article section main header footer span div small sub sup br hr".split())


class _Static(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.stack = []
        self.hidden = []
        self.nodes = 0

    def handle_starttag(self, tag, attrs):
        self.nodes += 1
        if self.nodes > 5000 or len(self.stack) + len(self.hidden) >= 64:
            raise RouteDenied("App layout too complex")
        if tag in ("script", "style", "iframe", "template", "object", "svg", "math", "head"):
            self.hidden.append(tag)
        elif not self.hidden and tag in TAGS:
            self.parts.append("<" + tag + ">")
            if tag not in ("br", "hr"):
                self.stack.append(tag)

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
        elif self.stack and self.stack[-1] == tag:
            self.parts.append("</" + self.stack.pop() + ">")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(escape(data))


def _page(source):
    if len(source.encode()) > 256*1024:
        raise RouteDenied("App exceeds viewer limit")
    parser = _Static()
    parser.feed(source)
    parser.close()
    body = ''.join(parser.parts) + ''.join('</'+t+'>' for t in reversed(parser.stack))
    policy = "default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; style-src 'unsafe-inline'"
    def start(csp):
        return ('<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="'
                + csp + '"><meta name="referrer" content="no-referrer">')
    doc = start(policy) + ('<style>body{font:16px/1.55 system-ui;margin:2rem;overflow-wrap:anywhere}'
                          'pre{white-space:pre-wrap}td,th{padding:.5rem;border:1px solid #bbb}</style>') + body
    return (start(policy+"; frame-src 'self'") +
            '<title>Origen • reviewed preview</title><style>body{font:16px system-ui;background:#132431;color:white}'
            'iframe{border:0;width:100%;height:89vh;background:white}</style>'
            '<p>Origen · Untrusted app content · Read only</p>'
            '<details open><summary>Show or hide reviewed content</summary>'
            '<iframe sandbox="" referrerpolicy="no-referrer" title="Reviewed app" srcdoc="' + escape(doc, quote=True) + '"></iframe></details>')


async def preview(interactions, verify, sid, name, consent):
    if type(interactions) is not SecureInteractions:
        raise RouteDenied("Reviewed host required")
    native = await interactions.app(verify, sid, name, negotiated_mime_types=frozenset({MIME}), consent=consent)
    return _page(_json(native)["contents"][0]["text"])


async def reviewed_action(interactions, verify, sid, name, arguments, *, action_pin, confirm):
    """Trusted local UI action. Only the exact tool owning the pinned App can be invoked.
    The local policy supplies arguments and pin. Never bind confirm to an iframe message.
    """
    import asyncio
    import json
    from secure_interactions import _canonical, review_digest
    if type(interactions) is not SecureInteractions or type(arguments) is not dict or not callable(confirm):
        raise RouteDenied('Local action review required')
    host=interactions.host
    security=host.ordinary._security
    encoded=_canonical(arguments,64*1024)
    params=dict(server_id=sid,name=name,arguments=json.loads(encoded))
    policy=dict(app=interactions.app_pins.get((sid,name)),method='tools/call',params=params)
    if not policy['app'] or review_digest(policy)!=action_pin:
        raise RouteDenied('Action is outside local policy')
    bound=await security.pin_operation(verify)

    async def consent(snapshot):
        document=_page(_json(snapshot)['contents'][0]['text'])
        ticket=json.loads(_canonical(policy))
        decision=await confirm(document,ticket)
        return (decision is True and review_digest(ticket)==action_pin
                and _canonical(arguments,64*1024)==encoded)

    async with asyncio.timeout(90):
        await interactions.app(bound,sid,name,negotiated_mime_types=frozenset({MIME}),consent=consent)
    if (interactions.host is not host or host.ordinary._security is not security
        or _canonical(arguments,64*1024)!=encoded or review_digest(policy)!=action_pin):
        raise RouteDenied('Review changed')
    return await host.dispatch(bound,'tools/call',params)
