"""Opt-in trusted-host interactive policy. No public endpoint or browser execution.
Policy/consent/handlers must be supplied locally; never from remote tool arguments.
Original UnifiedHost remains unchanged. This is not a prompt-injection detector.
"""
from __future__ import annotations
import asyncio
import copy
import hashlib
import json
import re
from dataclasses import dataclass
from types import MappingProxyType
from jsonschema import Draft202012Validator
from apps_resource_bridge import MIME
from unified_host import UnifiedHost
from universal_router import RouteDenied

SAMPLE='sampling/createMessage'
FORM='elicitation/create'
HEX=re.compile(r'[0-9a-f]{64}\Z')

def _json(value):
    if hasattr(value,'model_dump'):
        value=value.model_dump(mode='json',by_alias=True,exclude_none=True)
    return value

def _canonical(value,limit=2*1024*1024):
    try:
        raw=json.dumps(_json(value),sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
        if len(raw)>limit:raise ValueError()
        return raw
    except (ValueError,TypeError,RecursionError,OverflowError):
        raise RouteDenied('Interactive payload invalid or over local review budget') from None

def review_digest(value):
    """Local review helper; digest is not an authorization credential."""
    return hashlib.sha256(_canonical(value)).hexdigest()

def _pin(value):return isinstance(value,str) and HEX.fullmatch(value) is not None

def _key(value):return isinstance(value,tuple) and len(value)==2 and all(isinstance(s,str) and 0<len(s)<=512 for s in value)

@dataclass(frozen=True)
class InteractionPolicy:
    sampling: bool=False
    form_pins: frozenset[str]=frozenset()
    max_callbacks: int=4
    max_sample_tokens: int=4096
    total_sample_tokens: int=8192
    def __post_init__(self):
        if type(self.sampling) is not bool or not isinstance(self.form_pins,frozenset) or not all(_pin(x) for x in self.form_pins):raise ValueError('Local reviewed callback policy required')
        for v,maximum in ((self.max_callbacks,64),(self.max_sample_tokens,131072),(self.total_sample_tokens,524288)):
            if type(v) is not int or not 1<=v<=maximum:raise ValueError('Invalid callback budget')
        if self.max_sample_tokens>self.total_sample_tokens:raise ValueError('Invalid token budget')

def _schema(form):
    """Only locally reviewed, finite-choice or scalar non-secret forms here.
    No arbitrary schema refs, free-form strings, nested objects, defaults, URLs.
    This deliberately conservative profile is not all MCP elicitation modes.
    """
    if set(form)-{'mode','message','requestedSchema','_meta'} or form.get('mode','form')!='form' or not isinstance(form.get('message'),str):raise RouteDenied('Only reviewed form elicitation supported')
    s=form.get('requestedSchema')
    if not isinstance(s,dict) or set(s)-{'type','properties','required','additionalProperties'} or s.get('type')!='object' or s.get('additionalProperties',False) is not False:raise RouteDenied('Unreviewed form schema')
    props=s.get('properties');required=s.get('required',[])
    if not isinstance(props,dict) or not 1<=len(props)<=32 or not isinstance(required,list) or any(not isinstance(k,str) or k not in props for k in required):raise RouteDenied('Invalid form schema')
    for k,v in props.items():
        if not isinstance(k,str) or not isinstance(v,dict) or set(v)-{'type','title','description','enum','minimum','maximum'}:raise RouteDenied('Unsupported form field')
        t=v.get('type')
        if t not in ('string','boolean','integer','number'):raise RouteDenied('Unsupported form field')
        if t=='string' and (not isinstance(v.get('enum'),list) or not 1<=len(v['enum'])<=64 or any(not isinstance(x,str) or len(x)>256 for x in v['enum'])):raise RouteDenied('Free text not enabled in this profile')
    strict={**s,'additionalProperties':False}
    try:Draft202012Validator.check_schema(strict)
    except Exception:raise RouteDenied('Invalid reviewed form schema') from None
    return strict

class _RequestGuard:
    def __init__(self,policy,handlers,consent):
        self.policy=policy;self.handlers=handlers;self.consent=consent;self.count=0;self.tokens=0;self.tickets={}
    async def ask(self,method,params):
        task=asyncio.current_task();self.tickets.pop(task,None)
        if method not in self.handlers or self.count>=self.policy.max_callbacks:return False
        self.count+=1
        try:
            snapshot=copy.deepcopy(params);raw=_canonical(snapshot);obj=json.loads(raw)
            if not isinstance(obj,dict):return False
            schema=None
            if method==SAMPLE and self.policy.sampling:
                tokens=obj.get('maxTokens')
                if (type(tokens) is not int or not 1<=tokens<=self.policy.max_sample_tokens or self.tokens+tokens>self.policy.total_sample_tokens or obj.get('includeContext','none')!='none' or 'tools' in obj or 'toolChoice' in obj or not isinstance(obj.get('messages'),list) or not obj['messages']):return False
                self.tokens+=tokens
            elif method==FORM and hashlib.sha256(raw).hexdigest() in self.policy.form_pins:
                schema=_schema(obj)
            else:return False
            # Consent sees exact native snapshot, not an attacker-chosen summary.
            if await self.consent(method,snapshot) is not True:return False
            if _canonical(snapshot)!=raw or _canonical(params)!=raw:return False
            self.tickets[task]=(method,raw,snapshot,schema)
            return True
        except RouteDenied:return False
    def wrap(self,method):
        async def invoke(params):
            ticket=self.tickets.pop(asyncio.current_task(),None)
            if ticket is None or ticket[0]!=method or _canonical(params)!=ticket[1]:raise RouteDenied('Callback review changed or missing')
            result=await self.handlers[method](ticket[2])
            if method==FORM:
                obj=json.loads(_canonical(result))
                if not isinstance(obj,dict) or obj.get('action') not in ('accept','decline','cancel') or set(obj)-{'action','content','_meta'}:raise RouteDenied('Invalid form response')
                if obj['action']=='accept':
                    if not Draft202012Validator(ticket[3]).is_valid(obj.get('content')):raise RouteDenied('Form response outside reviewed schema')
                elif obj.get('content') is not None:raise RouteDenied('Unexpected form response data')
                # No custom response metadata in this restricted profile.
                if obj.get('_meta'):raise RouteDenied('Unexpected form response metadata')
            return result
        return invoke

class SecureInteractions:
    """Trusted-host wrapper: existing request authorization/route checks retained.
    App checks only pin bytes and metadata; actual iframe/bridge enforcement belongs
    to the client. No render bundle is automatically executed or served here.
    """
    def __init__(self,host,*,policies,app_pins=None):
        if not isinstance(host,UnifiedHost):raise ValueError('UnifiedHost required')
        if not isinstance(policies,dict) or any(not _key(k) or not isinstance(v,InteractionPolicy) for k,v in policies.items()):raise ValueError('Local reviewed policies required')
        pins={} if app_pins is None else app_pins
        if not isinstance(pins,dict) or any(not _key(k) or not _pin(v) for k,v in pins.items()):raise ValueError('Local reviewed App digests required')
        self.host=host;self.policies=MappingProxyType(dict(policies));self.app_pins=MappingProxyType(dict(pins))
    async def call(self,verify,sid,name,args,*,negotiated,handlers,consent,progress_callback=None):
        p=self.policies.get((sid,name))
        if p is None or not isinstance(negotiated,frozenset) or not isinstance(handlers,dict) or not callable(consent):raise RouteDenied('Interactive route not reviewed')
        permitted=({SAMPLE} if p.sampling else set())|({FORM} if p.form_pins else set())
        active={m:h for m,h in handlers.items() if m in permitted and m in negotiated and callable(h)}
        if not active:raise RouteDenied('No reviewed negotiated callbacks')
        guard=_RequestGuard(p,active,consent)
        try:
            return await self.host.interactive_call(verify,sid,name,args,handlers={m:guard.wrap(m) for m in active},consent=guard.ask,progress_callback=progress_callback)
        finally:guard.tickets.clear()
    async def app(self,verify,sid,name,*,negotiated_mime_types,consent):
        pin=self.app_pins.get((sid,name))
        if pin is None or not callable(consent) or not isinstance(negotiated_mime_types,frozenset) or MIME not in negotiated_mime_types:raise RouteDenied('App not reviewed or negotiated')
        security=self.host.ordinary._security
        bound_verify=await security.pin_operation(verify)
        if self.host.ordinary._security is not security:raise RouteDenied('App authorization changed')
        result=await self.host.app(bound_verify,sid,name,negotiated_mime_types=negotiated_mime_types)
        raw=_canonical(result);obj=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=pin:raise RouteDenied('App resource changed; review again')
        if not isinstance(obj,dict) or not isinstance(obj.get('contents'),list) or len(obj['contents'])!=1:raise RouteDenied('Expected one reviewed App resource')
        item=obj['contents'][0]
        if not isinstance(item,dict) or item.get('mimeType')!=MIME or not isinstance(item.get('text'),str) or not isinstance(item.get('uri'),str) or not item['uri'].startswith('ui://'):raise RouteDenied('Invalid App resource')
        for meta in (obj.get('_meta',{}),item.get('_meta',{})):
            if not isinstance(meta,dict) or not isinstance(meta.get('ui',{}),dict):raise RouteDenied('Invalid App metadata')
            ui=meta.get('ui',{})
            if set(ui)-{'csp','permissions'}:raise RouteDenied('App requests unsupported UI metadata')
            if ui.get('permissions') not in (None,{}) or ui.get('csp') not in (None,{}):raise RouteDenied('App network/device permissions not enabled in reviewed profile')
        snapshot=copy.deepcopy(result)
        if await consent(snapshot) is not True or _canonical(snapshot)!=raw or _canonical(result)!=raw:raise RouteDenied('App not approved or changed')
        # Re-read via same existing authenticated route after consent. Never hand
        # a stale authorization result to the host, or silently swap reviewed HTML.
        if self.host.ordinary._security is not security:raise RouteDenied('App authorization changed')
        fresh=await self.host.app(bound_verify,sid,name,negotiated_mime_types=negotiated_mime_types)
        if _canonical(fresh)!=raw:raise RouteDenied('App resource changed; review again')
        if self.host.ordinary._security is not security:raise RouteDenied('App authorization changed')
        await security._verify(bound_verify)
        self.host._check()
        return fresh
