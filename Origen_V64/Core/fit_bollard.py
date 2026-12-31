"""Local geometric fitting for calibrated orthographic bollard captures, all distances in mm."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
from PIL import Image,ImageChops,ImageStat
WORKER=Path(__file__).resolve().parent/'editors'/'bollard_study.py'
INITIAL=dict(height=645,diameter=112,band=38)
REFERENCE=dict(height=900,diameter=160,band=70)
def load(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>2097152: raise ValueError('Use a local reference under 2 MiB')
    with Image.open(path,formats=['PNG']) as im:
        if im.size!=(512,512) or im.mode!='RGBA' or im.n_frames!=1:raise ValueError('Use a 512 x 512 orthographic RGBA image')
        if im.getchannel('A').getextrema()!=(0,255):raise ValueError('Transparent background and opaque silhouette required')
        return im.copy()
def measure(im):
    # 1.25 m ortho scale. The transparent margins distinguish the foot, upright and band.
    alpha=im.getchannel('A').point(lambda x:255 if x>=128 else 0)
    box=alpha.getbbox()
    if not box or abs(box[0]+box[2]-512)>3 or box[3]!=512 or box[1]<8:raise ValueError('Center the reference at ground level')
    mm=1250/512
    top=box[1]
    widths=[]
    for y in range(512-95,512-50):
        row=alpha.crop((0,y,512,y+1))
        bounds=row.getbbox()
        if not bounds or abs(sum(bounds[::2])-512)>4 or row.histogram()[255]!=bounds[2]-bounds[0]:
            raise ValueError('An unobstructed vertical shaft is required')
        widths.append(bounds[2]-bounds[0])
    lengths=[]
    run=0
    for y in range(top+15,top+139):
        rgb=ImageStat.Stat(im.crop((250,y,262,y+1))).mean[:3]
        if min(rgb)>110 and max(rgb)-min(rgb)<38:run+=1
        elif run:
            if run>=8:lengths.append(run)
            run=0
    if len(lengths)!=2 or abs(lengths[0]-lengths[1])>2:raise ValueError('Two white bands are required')
    result=dict(height=round((512-top)*mm),diameter=round(sorted(widths)[len(widths)//2]*mm),band=round(sum(lengths)*mm/2))
    if not 550<=result['height']<=1150 or not 95<=result['diameter']<=230 or not 32<=result['band']<=96:
        raise ValueError('Unsupported dimensions')
    return result
def score(ref,actual):
    delta=ImageStat.Stat(ImageChops.difference(ref,actual)).mean
    return dict(alpha_mae=round(delta[3],4),rgb_mae=round(sum(delta[:3])/3,4))
def run(exe,pin,dest,external=None):
    if not exe.is_absolute() or exe.name.lower() not in ('blender','blender.exe') or exe.is_symlink() or not exe.is_file() or exe.resolve()!=exe:raise ValueError('Use the reviewed Blender executable')
    if not dest.is_absolute() or dest.resolve()!=dest or dest.is_relative_to(WORKER.parents[1]):raise ValueError('Use a new private local directory outside the package')
    if os.name=='nt' and any(len(x.drive)!=2 for x in [exe,dest]):raise ValueError('Use local drives')
    dest.mkdir(mode=0o700)
    env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP','HOME','USERPROFILE','LOCALAPPDATA','APPDATA','LANG') if k in os.environ}
    def draw(label,parameters,hero):
        folder=dest/label
        folder.mkdir(mode=0o700)
        with exe.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=pin:raise ValueError('Blender binary hash mismatch')
        cmd=[str(exe),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','1','--python',str(WORKER),'--',json.dumps(dict(**parameters,hero=hero))]
        with (folder/'render.log').open('xb') as out:
            subprocess.run(cmd,cwd=folder,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=out,check=True,timeout=150)
        return load(folder/'front.png')
    ref=load(external) if external else draw('reference',REFERENCE,False)
    fitted=measure(ref)
    first=score(ref,draw('before',INITIAL,True))
    final=score(ref,draw('candidate',fitted,True))
    selected='candidate' if final['alpha_mae']<=first['alpha_mae'] and final['rgb_mae']<first['rgb_mae'] else 'before'
    receipt=dict(source='local-reference' if external else 'known-Blender-fixture',initial_mm=INITIAL,estimated_mm=fitted,before=first,candidate=final,selected=selected,live_project_changed=False)
    (dest/'result.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    return receipt
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--blender',type=Path,required=True)
    ap.add_argument('--binary-sha256',required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--reference',type=Path)
    args=ap.parse_args()
    print(json.dumps(run(args.blender,args.binary_sha256,args.output,args.reference),indent=2))
