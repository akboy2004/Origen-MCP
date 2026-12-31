"""Local-only visual comparison. PNG pixels cross the bridge only after separate release."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from PIL import Image, ImageChops, ImageStat
from studio import transaction, lookup, operator, sha, root, encode, validate

def clean(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>16*1024**2:
        raise ValueError('Use one local PNG under 16 MiB')
    with Image.open(path,formats=['PNG']) as src:
        if src.width*src.height>16777216 or src.width>4096 or src.height>4096 or getattr(src,'n_frames',1)!=1:
            raise ValueError('Single frame up to 4096 per side required')
        rgba=src.convert('RGBA')
        view=Image.new('RGB',src.size,(255,255,255))
        view.paste(rgba,mask=rgba.getchannel('A'))
    view.thumbnail((1024,1024))
    return view

def pack(im):
    im=im.copy()
    while True:
        data=io.BytesIO()
        im.save(data,format='PNG')
        if data.tell()<=950000:return data.getvalue()
        im.thumbnail((max(1,im.width*3//4),max(1,im.height*3//4)))

def compare(ref,im):
    if abs(ref.width*im.height-ref.height*im.width)>max(ref.width,im.width):
        raise ValueError('Match the aspect ratio first')
    target=ref.resize(im.size,Image.Resampling.LANCZOS)
    delta=ImageChops.difference(target,im)
    w,h=im.size
    zones=[]
    for y in range(4):
        for x in range(4):
            tile=delta.crop((x*w//4,y*h//4,(x+1)*w//4,(y+1)*h//4))
            if tile.width and tile.height:zones.append([round(sum(ImageStat.Stat(tile).mean)/3,2),x,y])
    score=round(sum(ImageStat.Stat(delta).mean)/3,3)
    return dict(mean_absolute_rgb_error=score,worst_tile_xy=max(zones)[1:],grid=4),delta

def report(folder,images):
    # Image labels are fixed strings and all images are fresh RGB encodings.
    page="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Origen • Local review</title><style>body{background:#111821;color:#e8f2ff;font:16px system-ui;margin:4vw}
h1{margin-bottom:.3em}small{color:#75e4cf}main{display:flex;flex-wrap:wrap;gap:16px;margin-top:24px}
details{flex:1 0 240px;background:#1b2939;padding:16px;border-radius:10px}summary{cursor:pointer}
img{display:block;width:100%;margin-top:12px;border-radius:6px}input:checked~main{display:block}p{max-width:58em}</style>
<small>ORIGEN / V52</small><h1>Local image review</h1><p>Check the final preview for private content before sharing. The reference and difference stay local.</p>
<input type=checkbox id=full><label for=full> Full width</label><main>"""
    for title,im in images:
        data=base64.b64encode(pack(im)).decode('ascii')
        page+=f'<details open><summary>{title}</summary><img alt="{title}" src="data:image/png;base64,{data}"></details>'
    with (folder/'review.html').open('x',encoding='utf-8') as f:f.write(page+'</main>')

def prepare(jid,pin,path,reference=None,initial=None,applied=None):
    with transaction() as db:
        row=lookup(db,jid)
        if row['state']!='claimed' or row['pin']!=pin:raise PermissionError('Claim required')
    data=pack(clean(path))
    image=Image.open(io.BytesIO(data))
    images=[]
    metrics={'width':image.width,'height':image.height}
    if reference:
        ref=clean(reference)
        current,diff=compare(ref,image)
        images.append(('Reference',ref))
        if initial:
            first=clean(initial)
            metrics['before']=compare(ref,first)[0]
            images.append(('Before',first))
        metrics['after']=current
        images.append(('Absolute difference',diff))
    if applied:metrics['applied_rgb']=applied
    images.append(('Final preview',image))
    folder=root()/(jid+'-review')
    folder.mkdir(mode=0o700)
    with (folder/'share.png').open('xb') as f:f.write(data)
    report(folder,images)
    return operator('prepare',jid,pin,data=data,metrics=metrics)

def adjust(color,ref,actual):
    def region(im):
        w,h=im.size
        return ImageStat.Stat(im.crop((w//3,h//3,2*w//3,2*h//3))).mean
    return bytes(max(0,min(255,round(v+max(-64,min(64,a-b)))))
                 for v,a,b in zip(bytes.fromhex(color),region(ref),region(actual))).hex()

def render(a):
    exe=a.blender
    if not exe.is_absolute() or not exe.is_file() or exe.is_symlink() or exe.name.lower() not in ('blender','blender.exe'):
        raise ValueError('Use a reviewed absolute Blender executable')
    if os.name=='nt' and len(exe.drive)!=2:raise ValueError('Local drive required')
    script=Path(__file__).resolve().parent/'editors'/'blender_preview.py'
    def binary_check():
        with exe.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=a.binary_sha256:
                raise PermissionError('Blender executable changed')
    binary_check()
    if a.correct and not a.reference:raise ValueError('Supply a matching reference first')
    with transaction() as db:
        if json.loads(lookup(db,a.job)['plan'])['engine']!='blender':raise ValueError('Wrong engine')
    plan=operator('claim',a.job,a.digest)['plan']
    folder=root()/(a.job+'-render')
    folder.mkdir(mode=0o700)
    env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP','HOME','USERPROFILE','LOCALAPPDATA','APPDATA','LANG') if k in os.environ}
    def shot(plan,n):
        with transaction() as db:
            if lookup(db,a.job)['state']!='claimed':raise PermissionError('Retired')
        binary_check()
        preview=folder/str(n)
        preview.mkdir(mode=0o700)
        cmd=[str(exe),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1',
            '--python',str(script),'--',encode(validate(**plan))]
        with (preview/'render.log').open('xb') as out:
            result=subprocess.run(cmd,cwd=preview,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=out,timeout=120)
        if result.returncode:raise RuntimeError('Local preview failed. Inspect local render.log')
        return preview/'preview.png'
    first=best=shot(plan,0)
    if a.correct:
        ref=clean(a.reference)
        error=compare(ref,clean(first))[0]['mean_absolute_rgb_error']
        for n in (1,2):
            color=adjust(plan['color'],ref,clean(best))
            if color==plan['color'] or error==0:break
            candidate=dict(plan,color=color)
            output=shot(candidate,n)
            new=compare(ref,clean(output))[0]['mean_absolute_rgb_error']
            if new>=error:break
            plan,best,error=candidate,output,new
    info=prepare(a.job,a.digest,best,a.reference,first if a.correct else None,plan['color'])
    return dict(info,selected_attempt=best.parent.name)
