"""Opt-in LOCAL supervisor for an already reviewed HTTP gateway. Not an MCP tool.
Never launches a tunnel, replays tool calls, installs software or changes the old server.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def checked_path(value):
    p = Path(value)
    if not p.is_absolute():
        raise ValueError('Absolute path required')
    p = Path(os.path.abspath(p))  # keep venv launcher path, not its resolved base interpreter
    if not p.is_file():
        raise ValueError('Ordinary file required')
    return p


def port_available(port):
    # Advisory only: the actual HTTP server must bind its own loopback socket.
    with socket.socket() as s:
        if os.name == 'nt' and hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def bounded_int(v, low, high):
    if type(v) is not int or not low <= v <= high:
        raise ValueError('Invalid numeric supervisor setting')
    return v


def make_config(entry, python, port=8767, max_restarts=3, delay=5, window=300):
    entry, python = checked_path(entry), checked_path(python)
    if entry.suffix.lower() != '.py' or (os.name == 'nt' and python.suffix.lower() != '.exe'):
        raise ValueError('Reviewed Python interpreter and .py entry required')
    return {'version':1, 'entry':str(entry), 'python':str(python),
            'entry_sha256':digest(entry), 'python_sha256':digest(python),
            'port':bounded_int(port,1,65535), 'max_restarts':bounded_int(max_restarts,0,10),
            'delay':bounded_int(delay,1,120), 'window':bounded_int(window,60,86400)}


def strict_object(pairs):
    result = {}
    for k,v in pairs:
        if k in result: raise ValueError('Duplicate configuration key')
        result[k] = v
    return result


def load_config(path):
    with Path(path).open('rb') as f:
        data=f.read(32769)
    if len(data)>32768: raise ValueError('Config too large')
    obj=json.loads(data,object_pairs_hook=strict_object)
    if not isinstance(obj,dict) or set(obj) != {'version','entry','python','entry_sha256','python_sha256','port','max_restarts','delay','window'} or type(obj['version']) is not int or obj['version']!=1:
        raise ValueError('Invalid config')
    expected=make_config(obj['entry'],obj['python'],obj['port'],obj['max_restarts'],obj['delay'],obj['window'])
    if obj != expected:
        raise ValueError('Reviewed entry/interpreter changed; re-review locally')
    return expected


@contextlib.contextmanager
def local_lock(path):
    # OS advisory lock releases on crash. Local directory must be owner-controlled.
    with Path(path).open('a+b') as f:
        f.seek(0,2)
        if f.tell()==0: f.write(b'0'); f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        try: yield
        finally:
            f.seek(0)
            if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f.fileno(),fcntl.LOCK_UN)


def write_status(path, state, **fields):
    path=Path(path)
    fd,tmp=tempfile.mkstemp(prefix='.status-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump({'state':state,'timestamp':time.time(),'supervisor_pid':os.getpid(),**fields},f,allow_nan=False)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def supervise(config_path, *, spawn=subprocess.Popen, sleep=time.sleep, clock=time.monotonic, check_port=port_available):
    path=Path(config_path).resolve(strict=True)
    status=path.with_suffix('.status.json')
    with local_lock(path.with_suffix('.lock')):
        reviewed=load_config(path)
        failures=[]; total=0
        while True:
            # Stop if local approved configuration or its entry point changes between restarts.
            if load_config(path)!=reviewed: raise ValueError('Configuration changed; restart requires local review')
            if not check_port(reviewed['port']):
                write_status(status,'port_in_use',restarts=total); return 2
            entry=Path(reviewed['entry'])
            child=spawn([reviewed['python'],str(entry)],cwd=str(entry.parent),stdin=subprocess.DEVNULL,shell=False)
            try:
                write_status(status,'running',child_pid=child.pid,restarts=total)
                code=child.wait()
            except BaseException:
                # Only the process we created; never kill a pre-existing server or process tree.
                if child.poll() is None:
                    child.terminate()
                    try: child.wait(timeout=10)
                    except subprocess.TimeoutExpired: pass
                write_status(status,'supervisor_interrupted',restarts=total,child_still_running=child.poll() is None)
                raise
            if code==0:
                write_status(status,'clean_exit',exit_code=code,restarts=total); return 0
            now=clock()
            failures=[t for t in failures if now-t < reviewed['window']]
            if len(failures)>=reviewed['max_restarts']:
                write_status(status,'restart_budget_exhausted',exit_code=code,restarts=total); return 2
            failures.append(now); total+=1
            wait=min(120,reviewed['delay']*2**(len(failures)-1))
            write_status(status,'backoff',exit_code=code,restarts=total,retry_in_seconds=wait)
            sleep(wait)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    init=sub.add_parser('init'); init.add_argument('--config',type=Path,required=True); init.add_argument('--entry',required=True); init.add_argument('--python',default=sys.executable); init.add_argument('--port',type=int,default=8767); init.add_argument('--max-restarts',type=int,default=3)
    run=sub.add_parser('run'); run.add_argument('--config',type=Path,required=True)
    args=p.parse_args(argv)
    try:
        if args.command=='init':
            config=make_config(args.entry,args.python,args.port,args.max_restarts)
            with args.config.open('x',encoding='utf-8') as f: json.dump(config,f,indent=2)
            print('Created local configuration. Review entry, port, authentication and working directory before running.'); return 0
        return supervise(args.config)
    except KeyboardInterrupt: return 130
    except (OSError,ValueError,TypeError,KeyError):
        print('Supervisor refused or failed; check local config, entry integrity, port and lock. No existing server was intentionally stopped.',file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())
