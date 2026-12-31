"""Owner-controlled review queue. Only the operator can launch a preview or release pixels."""
import argparse
from contextlib import contextmanager, closing
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from bridge_access import root
from managed_enrollment import EnrollmentRegistry

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',',':'), allow_nan=False)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def validate(engine, shape, color, size_mm):
    if engine not in ('blender','unity','unreal') or shape not in ('cube','sphere'):
        raise ValueError('Unknown preview type')
    if type(size_mm) is not int or not 50 <= size_mm <= 5000 or not re.fullmatch('[0-9a-f]{6}',color):
        raise ValueError('Use lowercase RGB hex and 50–5000 mm')
    return dict(engine=engine,shape=shape,color=color,size_mm=size_mm)

@contextmanager
def transaction():
    p=root()/'studio.db'
    if p.is_symlink() or (p.exists() and (not p.is_file() or p.stat().st_nlink!=1)):
        raise PermissionError('Private state required')
    with closing(sqlite3.connect(p,timeout=2)) as db, db:
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA secure_delete=ON')
        db.execute('BEGIN IMMEDIATE')
        db.execute('''CREATE TABLE IF NOT EXISTS jobs(
          id TEXT PRIMARY KEY, owner TEXT, plan TEXT, pin TEXT, state TEXT, expires REAL,
          parent TEXT, metrics TEXT, image BLOB, digest TEXT, updated REAL)''')
        db.execute('CREATE TABLE IF NOT EXISTS controls (id INTEGER PRIMARY KEY CHECK(id=1),paused INTEGER NOT NULL CHECK(paused IN (0,1)))')
        db.execute('INSERT OR IGNORE INTO controls VALUES (1,0)')
        now=time.time()
        db.execute('DELETE FROM jobs WHERE expires<=?',(now,))
        yield db

def paused(db):
    return db.execute('SELECT paused FROM controls WHERE id=1').fetchone()[0]!=0

def local_control(action):
    if action not in ('pause','resume','status'):raise ValueError('Invalid control')
    with transaction() as db:
        count=0
        if action=='pause':
            db.execute('UPDATE controls SET paused=1 WHERE id=1')
            count=db.execute("""UPDATE jobs SET state='cancelled',updated=?,image=NULL,metrics=NULL,digest=NULL
                WHERE state NOT IN ('cancelled','collected')""",(time.time(),)).rowcount
        elif action=='resume':
            db.execute('UPDATE controls SET paused=0 WHERE id=1')
        return dict(paused=paused(db),cancelled=count,scope='studio previews only')

def inspect_image(jid,digest):
    with transaction() as db:
        row=lookup(db,jid)
        if (row['state']!='review' or row['digest']!=digest or sha(row['image'])!=digest):
            raise PermissionError('Retired or changed')
        return row['image']

def allowed(who):
    with closing(EnrollmentRegistry(root()/'registry.db')) as reg:
        if not reg.allowed(who):
            raise PermissionError('Client approval expired or revoked')

def lookup(db,jid,who=None):
    if not re.fullmatch('[0-9a-f]{32}',jid):raise ValueError('Invalid job ID')
    row=db.execute('SELECT * FROM jobs WHERE id=? AND expires>?',(jid,time.time())).fetchone()
    if row is None or (who and row['owner']!=encode(who)):raise PermissionError('Unavailable')
    allowed(tuple(json.loads(row['owner'])))
    if sha(row['plan'].encode())!=row['pin']:raise ValueError('Plan changed')
    return row

def summary(row):
    info={k:row[k] for k in ('id','pin','state','expires','parent','updated')}
    info.update(plan=json.loads(row['plan']),client_tag=sha(row['owner'].encode())[:16])
    if row['state'] in ('released','collected'):
        info.update(image_sha256=row['digest'],comparison=json.loads(row['metrics']))
    return info

def propose(check,engine,shape,color,size_mm,parent=''):
    who,exp=check()
    now=time.time()
    if exp<=now:raise PermissionError('Expired')
    plan=encode(validate(engine,shape,color,size_mm))
    with transaction() as db:
        if paused(db):raise PermissionError('Studio is paused')
        if parent and lookup(db,parent,who)['state']!='collected':
            raise PermissionError('Collect the previous review before continuing')
        if db.execute('SELECT count(*) FROM jobs').fetchone()[0]>=64:raise ValueError('Queue full')
        jid=secrets.token_hex(16)
        db.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                   (jid,encode(who),plan,sha(plan.encode()),'pending',min(now+1800,exp),parent,None,None,None,now))
        row=lookup(db,jid,who)
        check()
        return summary(row)

def update(db,row,state,*,image=None,digest=None,metrics=None):
    now=time.time()
    if db.execute('''UPDATE jobs SET state=?,updated=?,image=?,digest=?,metrics=?
        WHERE id=? AND state=? AND expires>?''',
        (state,now,image,digest,metrics,row['id'],row['state'],now)).rowcount!=1:
        raise PermissionError('Request retired')
    return summary(lookup(db,row['id']))

def remote(check,action,jid=''):
    who,_=check()
    with transaction() as db:
        if action=='list':
            infos=[summary(r) for r in db.execute('SELECT id,owner,plan,pin,state,expires,parent,metrics,digest,updated FROM jobs WHERE owner=? ORDER BY updated DESC',(encode(who),))]
            check()
            return {'jobs':infos}
        row=lookup(db,jid,who)
        if action=='get':return summary(row)
        if action=='cancel' and row['state'] not in ('cancelled','collected'):
            result=update(db,row,'cancelled')
        elif action=='collect' and row['state']=='released' and sha(row['image'])==row['digest']:
            result=update(db,row,'collected',digest=row['digest'],metrics=row['metrics']),row['image']
        else:raise PermissionError('No such transition')
        check()
        return result

def operator(action,jid,pin,*,data=None,metrics=None):
    with transaction() as db:
        row=lookup(db,jid)
        if action=='claim' and row['state']=='pending' and row['pin']==pin:
            return update(db,row,'claimed')
        if action=='prepare' and row['state']=='claimed' and row['pin']==pin:
            if not data or len(data)>950000:raise ValueError('Image exceeds limit')
            update(db,row,'review',image=data,digest=sha(data),metrics=encode(metrics))
            return {'id':jid,'image_sha256':sha(data),'comparison':metrics,'state':'review'}
        if action=='release' and row['state']=='review' and row['digest']==pin and pin==sha(row['image']):
            return update(db,row,'released',image=row['image'],digest=pin,metrics=row['metrics'])
        if action=='deny' and row['state'] not in ('collected','cancelled') and pin==row['pin']:
            return update(db,row,'cancelled')
        raise PermissionError('Invalid approval, digest or state')

def local_list():
    with transaction() as db:
        result=[]
        with closing(EnrollmentRegistry(root()/'registry.db')) as registry:
            for row in db.execute('SELECT id,owner,plan,pin,state,expires,parent,metrics,digest,updated FROM jobs ORDER BY updated DESC'):
                item=summary(row)
                if not registry.allowed(tuple(json.loads(row['owner']))):item['state']='access_blocked'
                if row['state']=='review':
                    item.update(image_sha256=row['digest'],comparison=json.loads(row['metrics']))
                result.append(item)
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    for name in ('list','pause','resume','status'):sub.add_parser(name)
    for name in ('export','prepare','render','release','deny'):
        q=sub.add_parser(name)
        q.add_argument('job')
        q.add_argument('digest')
        if name in ('render','prepare'):
            q.add_argument('--reference',type=Path)
        if name=='render':
            q.add_argument('--blender',type=Path,required=True)
            q.add_argument('--binary-sha256',required=True)
            q.add_argument('--correct',action='store_true')
        if name=='prepare':q.add_argument('--png',type=Path,required=True)
    a=p.parse_args()
    if a.action in ('pause','resume','status'):return local_control(a.action)
    if a.action=='list':return local_list()
    if a.action in ('deny','release'):return operator(a.action,a.job,a.digest)
    if a.action=='export':
        job=operator('claim',a.job,a.digest)
        with (root()/(a.job+'.json')).open('x',encoding='ascii') as f:f.write(encode(job['plan']))
        return job
    from studio_visual import prepare,render
    if a.action=='render':return render(a)
    return prepare(a.job,a.digest,a.png,a.reference)

if __name__=='__main__':print(json.dumps(main(),indent=2))
