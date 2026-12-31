from studio import *
from studio_visual import render
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from bridge_access import identity
import sys
if __name__!='__main__' or len(sys.argv)!=3:
 raise SystemExit("Use studio_smoke.py ABSOLUTE_BLENDER_PATH REVIEWED_SHA256")
exe=Path(sys.argv[1])
with TemporaryDirectory() as tmp:
 os.environ['ORIGEN_STATE_DIR']=tmp
 who=identity('22','fixture')
 reg=EnrollmentRegistry(root()/'registry.db',create=True)
 reg.register_pending(who,consent_ref='fixture',expires_at=time.time()+3000)
 reg.approve(who)
 check=lambda:(who,time.time()+900)
 def run(color,ref=None):
    info=propose(check,'blender','cube',color,1000)
    a=SimpleNamespace(blender=exe,binary_sha256=sys.argv[2],job=info['id'],digest=info['pin'],correct=ref is not None,reference=ref)
    try:res=render(a)
    except:
        for p in Path(tmp).rglob('render.log'):print(p.read_text()[-1200:])
        raise
    print(res['comparison'])
    operator('release',a.job,res['image_sha256'])
    assert remote(check,'collect',a.job)[1]
    return root()/(a.job+'-review')/'share.png',res['comparison']
 ref,_=run('db5b32')
 image,m=run('695f85',ref)
 assert m['after']['mean_absolute_rgb_error']<m['before']['mean_absolute_rgb_error']

 reg.close()
 print('PASS real Blender render, correction, approval and PNG delivery')
