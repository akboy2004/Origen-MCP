"""Standalone local previews. Private, isolated workspace, no server and no remote collection."""
import argparse
import json
import os
from pathlib import Path
import tempfile
import time
from contextlib import closing
from bridge_access import identity,root
from managed_enrollment import EnrollmentRegistry
from studio import propose,validate,operator
from studio_visual import render

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--blender',type=Path,required=True)
    parser.add_argument('--binary-sha256',required=True)
    parser.add_argument('--shape',choices=['cube','sphere'],required=True)
    parser.add_argument('--color',required=True)
    parser.add_argument('--size-mm',type=int,default=1000)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--correct',action='store_true')
    a=parser.parse_args()
    validate('blender',a.shape,a.color,a.size_mm)
    if a.correct and not a.reference:parser.error('A reference is required for correction')
    dest=a.output
    if (not dest.is_absolute() or dest.resolve()!=dest or (os.name=='nt' and len(dest.drive)!=2)
         or dest.is_relative_to(Path(__file__).resolve().parent)):
        parser.error('Choose a new local folder outside the installation under a trusted parent')
    dest.mkdir(mode=0o700)
    # Reuse the same validation and bounded renderer with its own temporary registry.
    # Never connect to an operator database or pass the output through the bridge.
    from private_state import ensure_private
    ensure_private(dest)
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        os.environ['ORIGEN_STATE_DIR']=scratch
        who=identity('1','offline-preview')
        deadline=time.time()+900
        with closing(EnrollmentRegistry(root()/'registry.db',create=True)) as registry:
            registry.register_pending(who,consent_ref='offline-only',expires_at=deadline)
            registry.approve(who)
            record=propose(lambda:(who,deadline),'blender',a.shape,a.color,a.size_mm)
            a.job,a.digest=record['id'],record['pin']
            result=render(a)
            operator('deny',a.job,a.digest)
            preview=root()/(a.job+'-render')/result['selected_attempt']
            images=root()/(a.job+'-review')
            for src in (preview/'preview.blend',preview/'preview.png',images/'review.html',images/'share.png'):
                src.rename(dest/src.name)
            receipt=dict(plan=record['plan'],comparison=result['comparison'],
                         share_png_sha256=result['image_sha256'],sent=False)
            with (dest/'result.json').open('x',encoding='utf8') as f:
                json.dump(receipt,f,indent=2)
            print(json.dumps(receipt,indent=2))

if __name__=='__main__':main()
