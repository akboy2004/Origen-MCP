"""Owner-side queue for single-use, digest-bound local material imports."""
from contextlib import closing
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
from bridge_access import root
from managed_enrollment import EnrollmentRegistry
from polyhaven_assets import verify


def database():
    path = root()/'materials.db'
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink!=1)):
        raise ValueError("Private database required")
    db=sqlite3.connect(path,timeout=.5)
    db.execute("""CREATE TABLE IF NOT EXISTS requests (
        id TEXT PRIMARY KEY, principal TEXT NOT NULL, pack TEXT NOT NULL,
        pin TEXT NOT NULL, expires REAL NOT NULL)""")
    return db


def request(info, check):
    who, expiry = check()
    now = time.time()
    expiry = min(expiry, now+600)
    rid = secrets.token_hex(16)
    with closing(database()) as db, db:
        db.execute('DELETE FROM requests WHERE expires<=?',(now,))
        if db.execute('SELECT COUNT(*) FROM requests').fetchone()[0]>=32:
            raise ValueError("Local review queue full")
        db.execute('INSERT INTO requests VALUES (?,?,?,?,?)',
                   (rid,json.dumps(who),info['pack'],info['sha256'],expiry))
        check()
    return dict(request_id=rid,expires=expiry,state='awaiting_local_review')


def consume(rid,pin):
    if not re.fullmatch('[0-9a-f]{32}',rid) or not re.fullmatch('[0-9a-f]{64}',pin):
        raise ValueError("Review ID and SHA256 required")
    with closing(database()) as db, db:
        row=db.execute('SELECT principal,pack FROM requests WHERE id=? AND pin=? AND expires>?',
                       (rid,pin,time.time())).fetchone()
        if not row or not re.fullmatch('[a-z0-9_]{1,96}-texture-[1248]k-[0-9a-f]{20}',row[1]):
            raise PermissionError("Review unavailable")
        folder=root()/'cache'/row[1]
        pack=verify(folder,pin)
        if pack['kind']!='texture':raise ValueError("Texture required")
        with closing(EnrollmentRegistry(root()/'registry.db')) as registry:
            if not registry.allowed(tuple(json.loads(row[0]))):
                raise PermissionError("Approval withdrawn")
            if db.execute('DELETE FROM requests WHERE id=? AND pin=? AND expires>?',
                          (rid,pin,time.time())).rowcount!=1:
                raise PermissionError("Review retired")
    return pack,folder


if __name__=='__main__':
    with closing(database()) as db:
        for row in db.execute('SELECT id,pack,pin,expires FROM requests WHERE expires>? ORDER BY expires',(time.time(),)):
            print(json.dumps(dict(zip(('request_id','pack','sha256','expires'),row))))
