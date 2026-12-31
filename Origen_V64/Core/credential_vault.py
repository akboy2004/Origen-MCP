"""Opt-in, password-encrypted local credential storage. Never an MCP tool.
Uses cryptography's AES-GCM and scrypt; no plaintext fallback or auto-install.
Protect the directory with the OS user's ACL, especially on Windows.
"""
from __future__ import annotations
import argparse, getpass, json, os, re, stat, sys, tempfile
from pathlib import Path
from contextlib import contextmanager
from host_supervisor import local_lock

MAGIC=b'ORIGENVAULT\x01'
MAX_FILE=1024*1024
NAME=re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,127}\Z')
SERVER=re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
DIGEST=re.compile(r'[0-9a-f]{64}\Z')
class VaultError(ValueError): pass

def _crypto():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    except ImportError:
        raise VaultError('Install a reviewed free cryptography package in a separate environment; no plaintext fallback') from None
    return AESGCM,Scrypt

def _key(password,salt):
    if not isinstance(password,str) or not 12<=len(password)<=1024:
        raise VaultError('Use a passphrase of at least 12 characters')
    _,Scrypt=_crypto()
    return Scrypt(salt=salt,length=32,n=2**16,r=8,p=1).derive(password.encode('utf-8'))

def _private(path, directory=False):
    p=Path(path)
    if p.is_symlink(): raise VaultError('Symlinks are not supported for vault storage')
    s=p.stat()
    if not (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)):
        raise VaultError('Expected ordinary private storage')
    if os.name!='nt' and (s.st_uid!=os.getuid() or s.st_mode & 0o077):
        raise VaultError('Vault storage must belong to the current user and exclude group/other access')
    return p

def _path(path):
    p=Path(path).absolute(); _private(p.parent,True)
    if p.exists() or p.is_symlink(): _private(p)
    return p

def _slot(digest,server,name):
    if not all(isinstance(s,str) for s in (digest,server,name)) or not DIGEST.fullmatch(digest) or not SERVER.fullmatch(server) or not NAME.fullmatch(name):
        raise VaultError('Invalid credential scope')
    return ':'.join((digest,server,name))

def _value(value):
    if not isinstance(value,str) or not 1<=len(value)<=8192 or any(ord(c)<32 or ord(c)==127 for c in value):
        raise VaultError('Invalid credential value')
    return value

def _validate(data):
    if not isinstance(data,dict) or len(data)>1024: raise VaultError('Invalid vault contents')
    for k,v in data.items():
        if not isinstance(k,str) or len(k.split(':'))!=3: raise VaultError('Invalid vault slot')
        _slot(*k.split(':')); _value(v)
    return data

def _read(p,password):
    with p.open('rb') as f: raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE or len(raw)<len(MAGIC)+44 or not raw.startswith(MAGIC): raise VaultError('Invalid encrypted vault')
    offset=len(MAGIC); salt=raw[offset:offset+16]; nonce=raw[offset+16:offset+28]
    AESGCM,_=_crypto()
    try:
        clear=AESGCM(_key(password,salt)).decrypt(nonce,raw[offset+28:],MAGIC+salt)
        return _validate(json.loads(clear))
    except Exception:
        raise VaultError('Vault unlock failed (wrong passphrase or damaged vault)') from None

def _write(p,password,data):
    _validate(data); raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    if len(raw)>MAX_FILE-128: raise VaultError('Vault capacity exceeded')
    AESGCM,_=_crypto(); salt=os.urandom(16); nonce=os.urandom(12)
    blob=MAGIC+salt+nonce+AESGCM(_key(password,salt)).encrypt(nonce,raw,MAGIC+salt)
    fd,tmp=tempfile.mkstemp(prefix='.vault-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(blob); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

@contextmanager
def _locked(path):
    p=_path(path); lock=p.with_name(p.name+'.lock')
    # Private directory required; no other user may write here.
    if lock.is_symlink(): raise VaultError('Invalid vault lock')
    fd=os.open(lock,os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600); os.close(fd)
    _private(lock)
    with local_lock(lock):
        yield _path(p)

def initialize(path,password):
    with _locked(path) as p:
        if p.exists(): raise VaultError('Vault already exists; not overwritten')
        _write(p,password,{})

def set_secret(path,password,digest,server,name,value):
    slot=_slot(digest,server,name); _value(value)
    with _locked(path) as p:
        data=_read(p,password); data[slot]=value; _write(p,password,data)

def remove_secret(path,password,digest,server,name):
    slot=_slot(digest,server,name)
    with _locked(path) as p:
        data=_read(p,password)
        if slot not in data: raise VaultError('Credential not found')
        del data[slot]; _write(p,password,data)

def list_slots(path,password):
    with _locked(path) as p:
        return [dict(zip(('config_sha256','server','name'),k.split(':'))) for k in sorted(_read(p,password))]

def scoped_environment(path,password,digest,server,names):
    slots={name:_slot(digest,server,name) for name in names}
    with _locked(path) as p:
        data=_read(p,password)
        if any(slot not in data for slot in slots.values()): raise VaultError('Required scoped credential missing')
        return {name:data[slot] for name,slot in slots.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--vault',required=True,type=Path)
    sub=p.add_subparsers(dest='action',required=True); sub.add_parser('init'); sub.add_parser('list')
    for action in ('set','remove'):
        s=sub.add_parser(action); s.add_argument('--config-sha256',required=True); s.add_argument('--server',required=True); s.add_argument('--name',required=True)
    a=p.parse_args()
    try:
        # Refuse insecure redirected password entry; never accept secrets as command arguments.
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            password=getpass.getpass('Vault passphrase: ')
            if a.action=='init':
                if password!=getpass.getpass('Confirm passphrase: '): raise VaultError('Passphrases differ')
                initialize(a.vault,password)
            elif a.action=='list': print(json.dumps(list_slots(a.vault,password),indent=2)); return 0
            else:
                args=(a.vault,password,a.config_sha256,a.server,a.name)
                if a.action=='set': set_secret(*args,getpass.getpass('Credential value: '))
                else: remove_secret(*args)
        print('Local vault operation completed.'); return 0
    except Exception:
        print('Vault operation failed. Check private storage, passphrase, scope and reviewed dependency.',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
