"""Data-only motion score, preview compositor and native authoring handoff."""
from pathlib import Path
import json,math,os,re,subprocess,shutil
from PIL import Image,ImageDraw,ImageFont
import timeline,fx,numpy as np
ROOT=Path(__file__).resolve().parent
FORMAT="""Return {"concepts":[{"name":"original title","idea":"story and technique","layers":[{"type":"text","text":"headline","color":"#FFFFFF","size":0.06,"keys":[[0.1,0.5,0.14,0.8,0,0],[0.2,0.5,0.16,1,1,0]]}]}]}. Each concept is an independent animation over the supplied footage. Layers back to front, each type text, box, disc or ring. Size is width relative to canvas width (font size for text), height is optional box height relative to canvas height. Keys are [fraction of duration, center X fraction, center Y fraction, scale, opacity 0..1, clockwise degrees]. Use strictly increasing times in 0..1. Endpoints hold. Use 2-24 layers, 2-16 keys each. Keep text short and legible, avoid unverified claims. Ensure distinct narratives, spatial compositions and motion. No executable code."""
FORMAT+=""" Production tools: select a font (display condensed caps, roman, italic, clean, heavy), optional outline 0.01-0.08 em and individual ease (smooth, out, snap, in, linear, sine, spring). Additional procedural layer types mesh (gradient field), wave (light filament), silk (flowing folded ribbon), flare, glass (droplet), spark, shadow, halo, petal. Size is width fraction, height is optional height fraction, accent is a second hex. For photo use second in source seconds and mask as a polygon of 3-64 normalized x,y pairs to isolate a detail in that frame. Only mask visible areas with reliable coordinates. A source plate is always behind the layers. Choreograph a macro opening, staggered reveals and a legible final hold. Give each treatment different staging, typography, rhythm and compositing. Keep the product visible. Avoid generic centered title cards. Use layered depth and contrasting speeds."""
def validate(c):
    if not isinstance(c['name'],str) or not isinstance(c['idea'],str) or not 1<=len(c['layers'])<=64:raise ValueError('Invalid score')
    for a in c['layers']:
        if a['type'] not in ('text','box','disc','ring')+fx.types or not re.fullmatch('#[0-9A-Fa-f]{6}',a['color']):raise ValueError('Invalid layer')
        if not .001<=a['size']<=3 or not .001<=a.get('height',.1)<=3:raise ValueError('Invalid dimensions')
        if a['type']=='text' and (not a['text'].strip() or len(a['text'])>100 or a['size']>.4):raise ValueError('Check text')
        if a.get('ease','smooth') not in fx.easing or ('font' in a and a['font'] not in fx.fonts) or not 0<=a.get('outline',0)<=.12:raise ValueError('Invalid type or easing')
        if not re.fullmatch('#[0-9a-fA-F]{6}',a.get('accent','#FFFFFF')):raise ValueError('Invalid accent')
        if a['type']=='photo' and not (0<=a.get('second',0)<=3600 and 3<=len(a['mask'])<=128 and all(0<=x<=1 and 0<=y<=1 for x,y in a['mask'])):raise ValueError('Invalid source matte')
        t=-1
        if not 2<=len(a['keys'])<=32:raise ValueError('Check keys')
        for u,x,y,s,o,r in a['keys']:
            if not (t<u<=1 and u>=0 and -3<=x<=4 and -3<=y<=4 and 0<=s<=4 and 0<=o<=1 and abs(r)<=3600):raise ValueError('Invalid animation key')
            t=u
def at(keys,t,ease="smooth"):
    if t<=keys[0][0]:return keys[0][1:]
    for a,b in zip(keys,keys[1:]):
        if t<=b[0]:
            z=(t-a[0])/(b[0]-a[0]);z=fx.curve(z,ease)
            return [i+(j-i)*z for i,j in zip(a[1:],b[1:])]
    return keys[-1][1:]
def sprite(a,w,h,p):
    if a['type'] in fx.types or 'font' in a:return fx.make(a,w,h,p)
    n=max(2,round(a['size']*w));c=a['color'];kind=a['type']
    if kind=='text':
        f=ImageFont.truetype(('C:/Windows/Fonts/arialbd.ttf' if os.name=='nt' else '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),n)
        l,t,r,b=f.getbbox(a['text']);im=Image.new('RGBA',(r-l+6,b-t+6));ImageDraw.Draw(im).text((3-l,3-t),a['text'],font=f,fill=c)
    else:
        im=Image.new('RGBA',(n,max(2,round(h*a.get('height',.1))) if kind=='box' else n))
        d=ImageDraw.Draw(im);rect=(0,0,im.width-1,im.height-1)
        if kind=='box':d.rectangle(rect,fill=c)
        else:d.ellipse(rect,outline=c,width=max(2,w//240),fill=None if kind=='ring' else c)
    return im
def render(p,c,out,duration,blender=None,w=540):
    validate(c);out.mkdir(parents=True,exist_ok=True)
    h=round(w*8/9)*2;fps=30;N=round(fps*duration)
    src=out/'plate.mp4';dst=out/'film.mp4'
    timeline.run('ffmpeg','-v','error','-y','-i',str(p),'-vf',f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps=30,tpad=stop_mode=clone:stop_duration={duration}','-an','-t',str(duration),'-pix_fmt','yuv420p','-preset','veryfast',str(src))
    if p.name=='demo.mkv' and p.parent==ROOT:
        timeline.run('ffmpeg','-v','error','-y','-i',str(p),'-filter_complex',f'[0:v]fps=30,scale={w}:{h},split[f][r];[r]reverse[b];[f][b]concat=n=2:v=1:a=0,loop=loop=-1:size=106:start=0,setpts=N/(30*TB),zoompan=z=1+0.095*on/{N}:x=iw/2-iw/zoom/2:y=ih/2-ih/zoom/2:d=1:s={w}x{h}:fps=30','-frames:v',str(N),'-preset','veryfast','-pix_fmt','yuv420p',str(src))
    layers=[sprite(a,w,h,p) for a in c['layers']]
    for i,im in enumerate(layers):im.save(out/f'{i}.png')
    layers=[np.asarray(im) for im in layers]
    data=dict(c,width=w,height=h,frames=N,fps=fps)
    js=json.dumps(data,ensure_ascii=True,allow_nan=False)
    (out/'score.json').write_text(js)
    baked=dict(data,layers=[dict(a,keys=[[k/(N-1),*at(a['keys'],k/(N-1),a.get('ease','smooth'))] for k in range(N)]) if a.get('ease') else a for a in c['layers']])
    js=json.dumps(baked,ensure_ascii=True)
    (out/'timing.json').write_text(js)
    (out/'Build.jsx').write_text('var score='+js+';\n'+(ROOT/'native.jsx').read_text())
    kw=dict(creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    dec=subprocess.Popen(['ffmpeg','-loglevel','error','-i',str(src),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE,**kw)
    enc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','30','-i','-','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE,**kw)
    issues=set()
    try:
        for k in range(N):
            stop=getattr(timeline.job_context,'stop',None)
            if stop and stop.is_set():raise ValueError('Render stopped')
            frame=np.frombuffer(dec.stdout.read(w*h*3),np.uint8).reshape(h,w,3).copy()
            for i,(a,im) in enumerate(zip(c['layers'],layers)):
                x,y,s,o,r=at(a['keys'],k/(N-1),a.get('ease','smooth'))
                if o<.005 or s<.002:continue
                if a['type']=='text' and o>.85 and not a.get('bleed') and (min(x,1-x)*w<im.shape[1]*s/2 or min(y,1-y)*h<im.shape[0]*s/2):issues.add(f'Text {i+1} crosses edge')
                fx.draw(frame,im,x,y,s,min(1,o),r)
            enc.stdin.write(frame.tobytes())
        enc.stdin.close()
        if dec.wait(30) or enc.wait(60):raise ValueError('Render failed')
    finally:
        for proc in (dec,enc):
            if proc.poll() is None:proc.kill();proc.wait()
    m=timeline.probe(dst.resolve())
    if m['frames']!=N:raise ValueError('Wrong render length')
    timeline.run('ffmpeg','-v','error','-xerror','-i',str(dst),'-f','null','-')
    xml=timeline.export([m],[dict(id=0,a=0,b=m['seconds'])],c['name'])
    (out/'Premiere.xml').write_bytes(xml if isinstance(xml,bytes) else xml.encode())
    if blender:
        q=timeline.tool([blender,'-b','--factory-startup','--python-exit-code','1','-P',str(ROOT/'sequence.py'),'--',str(out.resolve())],timeout=120)
        if q.returncode:issues.add('Blender failed '+q.stdout.decode(errors='replace')[-300:])
    return dict(frames=N,issues=sorted(issues),blend=(out/'Edit.blend').exists())
