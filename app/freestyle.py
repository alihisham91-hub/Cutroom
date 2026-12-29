"""Offline Chromium worker for source-editable drawing programs."""
import json,base64,os,shutil,subprocess,sys,math,threading
from pathlib import Path
import cv2,timeline,fx
ROOT=Path(__file__).resolve().parent
BRIEF="""Create an original motion design as a deterministic rendering program. Return JSON only {"concepts":[{"name":"short title","idea":"art direction","params":{"title":"...","ink":"#..."},"code":"function draw(ctx,W,H,t,u,source,params){ ... }"}]}. Code is plain JavaScript running in an offline dedicated worker with OffscreenCanvas 2D. Never use network, imports, DOM, timers, messaging, randomness or external files. ctx is cleared to transparent each frame. source is the current footage ImageBitmap or null on a blank canvas. For overlays leave background transparent as footage will be composited below. Use ctx.drawImage(source,...) only for special image manipulations. t is seconds, u normalized 0..1. Helpers clamp(v), mix(a,b,t), ease(t) cosine, out(t) quartic, gate(start,end,t), rand(integerSeed) deterministic, TAU, label(text,x,y,size,font,color,align) with center middle default. Fonts Display (condensed uppercase), Heavy, Clean, Italic, Roman. All values in pixels. Work relative to dimensions. Put all editable copy and palette in params. Each program must invent a visual system, a choreographed opening, a transformation motivated by the content, and a resolved hold. Avoid generic cards and simple text overlays. Develop a signature moving form using custom paths, spatial typography, evolving geometry, depth, hand-built textures or image fragmentation. Design detailed animation between beats. Use optical alignment and typographic contrast. Give important lettering 7 percent margins and keep faces or key labels visible. Keep runtime bounded. No sample placeholders. No source references beyond attached material."""
class ProgramError(ValueError):pass
def normalize(c):
    if not isinstance(c,dict):raise ProgramError('Expected an object with code')
    c=dict(c)
    import re
    code=c.get('code','')
    if not isinstance(code,str):raise ProgramError('Missing drawing program')
    code=re.sub(r'^\s*```(?:javascript|js)?\s*|\s*```\s*$','',code,flags=re.I)
    code=re.sub(r'^\s*export\s+(?:default\s+)?function\s+draw\s*\(','function draw(',code)
    if len(code)>120000 or not re.search(r'function\s+draw\s*\(',code):raise ProgramError('Expected a named draw function')
    if not isinstance(c.get('params',{}),dict):raise ProgramError('params must be an object')
    c['code']=code;c['name']=str(c.get('name') or 'Untitled')[:90]
    return c
def dims(p,limit):
    m=timeline.probe(p);w,h=m['displayW'],m['displayH']
    return tuple(max(2,round(d*limit/max(w,h)/2)*2) for d in (w,h))
def render(p,c,out,dur,limit=960,alpha=False,blank=False,progress=None):
    from playwright.sync_api import sync_playwright
    out.mkdir(exist_ok=True,parents=True)
    w,h=dims(p,limit);fps=30;N=round(dur*fps)
    if not 15<=N<=3600:raise ValueError('Select 0.5 to 120 seconds')
    c=normalize(c)
    src=out/'plate.mp4';dest=out/'film.mp4'
    score=dict(c,blank=blank,width=w,height=h,frames=N,fps=fps)
    (out/'score.json').write_text(json.dumps(score,ensure_ascii=False,indent=2),encoding='utf8')
    (out/'motion.js').write_text(c['code'],encoding='utf8')
    timeline.run('ffmpeg','-v','error','-y','-i',str(p),'-vf',f'scale={w}:{h},setsar=1,fps=30,tpad=stop_mode=clone:stop_duration={dur}','-an','-frames:v',str(N),'-preset','veryfast','-crf','16',str(src))
    fonts=[[name.title(),'url(data:font/ttf;base64,'+base64.b64encode((ROOT/'fonts'/(font+'.ttf')).read_bytes()).decode()+')'] for name,font in fx.fonts.items()]
    js=f'const W={w},H={h},N={N},FPS=30,params='+json.dumps(c.get('params',{}))+';\n'+(ROOT/'worker.js').read_text()+'\n'+c['code']
    args=['ffmpeg','-v','error','-y','-threads','3','-i',str(src),'-framerate','30','-f','image2pipe','-c:v','png','-i','-','-filter_complex_threads','3','-filter_complex','[0:v][1:v]overlay=shortest=1:format=auto,format=yuv420p[film]','-map','[film]','-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-movflags','+faststart',str(dest)]
    if alpha:args+=['-map','1:v','-c:v','prores_ks','-profile:v','4','-pix_fmt','yuva444p10le','-threads','3',str(out/'Overlay.mov')]
    proc=None;cap=None
    with sync_playwright() as pw:
        opts={'channel':'msedge','chromium_sandbox':True} if os.name=='nt' else {'executable_path':'/tmp/chromium'}
        browser=pw.chromium.launch(headless=True,**opts)
        try:
            page=browser.new_page(offline=True,accept_downloads=False,service_workers='block')
            page.route('**/*',lambda r:r.abort())
            page.set_content("""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; worker-src blob:; font-src data:; connect-src 'none'; script-src 'unsafe-inline' blob:">""")
            try:
                page.evaluate("""async ([js,fonts])=>{
                    const worker=new Worker(URL.createObjectURL(new Blob([js],{type:'text/javascript'})));
                    window.step=(obj)=>new Promise((resolve,reject)=>{
                     let timer=setTimeout(()=>{worker.terminate();reject(Error('Animation exceeded frame deadline'))},7000);
                     worker.onerror=e=>{clearTimeout(timer);reject(Error(e.message))};
                     worker.onmessage=e=>{clearTimeout(timer);if(e.data.error)reject(Error(e.data.error));else if(e.data.ready)resolve(true);else{
                      const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.readAsDataURL(e.data.result)
                     }};
                     if(obj.image)obj.image=new Blob([Uint8Array.from(atob(obj.image),c=>c.charCodeAt(0))],{type:'image/jpeg'});
                     worker.postMessage(obj);
                    });
                    return step({fonts})
                }""",[js,fonts])
            except Exception as e:
                if 'font' in str(e).lower() and 'load' in str(e).lower():raise
                raise ProgramError('Program initialization: '+str(e)[:420]) from e
            def draw(i,image):
                try:
                    data=base64.b64decode(page.evaluate('x=>step(x)',dict(i=i,image=image)))
                    if not data.startswith(b'\x89PNG') or len(data)>w*h*6+1024:raise ValueError('Invalid image')
                    return data
                except Exception as e:raise ProgramError('Frame %d at %.3fs: %s'%(i,i/fps,str(e)[:480])) from e
            test=None if blank else cv2.VideoCapture(str(src))
            if progress:progress('Checking seven frames')
            checks=[];filmstrip=[]
            try:
                for u in [0,.1,.25,.5,.75,.9,1]:
                    i=round((N-1)*u);image=None
                    stop=getattr(timeline.job_context,'stop',None)
                    if stop and stop.is_set():raise ValueError('Stopped')
                    if test is not None:
                        test.set(cv2.CAP_PROP_POS_FRAMES,i);ok,frame=test.read()
                        if not ok:raise ValueError('Cannot decode test frame '+str(i))
                        image=base64.b64encode(cv2.imencode('.jpg',frame)[1]).decode()
                    data=draw(i,image)
                    import numpy as np
                    a=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_UNCHANGED)
                    if a is None or a.shape[:2]!=(h,w):raise ProgramError('Wrong canvas size at frame '+str(i))
                    mask=a[:,:,3:4].astype('f')/255 if a.shape[2]==4 else np.ones((h,w,1),'f')
                    checks.append(dict(frame=i,coverage=float(mask.mean())))
                    back=frame if test is not None else np.zeros((h,w,3),'uint8')
                    filmstrip.append(cv2.resize((a[:,:,:3]*mask+back*(1-mask)).astype('uint8'),(220,round(220*h/w))))
                (out/'Preflight.json').write_text(json.dumps(checks))
                (out/'Contact.jpg').write_bytes(cv2.imencode('.jpg',np.hstack(filmstrip))[1].tobytes())
                if max(e['coverage'] for e in checks)<.0001:raise ProgramError('All seven checks transparent')
                if blank and max(cv2.absdiff(filmstrip[0],q).mean() for q in filmstrip[1:])<.12:raise ProgramError('Blank canvas has no visible motion')
            finally:
                if test is not None:test.release()
            proc=subprocess.Popen(args,stdin=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if not blank:cap=cv2.VideoCapture(str(src))
            for i in range(N):
                stop=getattr(timeline.job_context,'stop',None)
                if stop and stop.is_set():raise ValueError('Stopped')
                image=None
                if cap is not None:
                    ok,frame=cap.read()
                    if not ok:raise ValueError('Missing frame '+str(i))
                    image=base64.b64encode(cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,94])[1]).decode()
                if progress and i%30==0:progress('Rendering %d / %d'%(i+1,N))
                proc.stdin.write(draw(i,image))
            proc.stdin.close()
            if proc.wait(100):raise ValueError('Encoding failed')
        finally:
            if cap is not None:cap.release()
            if proc and proc.poll() is None:proc.kill();proc.wait()
            browser.close()
    m=timeline.probe(dest)
    if m['frames']!=N:raise ValueError('Incorrect frame count')
    timeline.run('ffmpeg','-v','error','-xerror','-i',str(dest),'-f','null','-')
    (out/'Build.jsx').write_text("""(function(){app.beginUndoGroup("Salma / Canvas");try{if(!app.project)app.newProject();
var root=File($.fileName).parent.fsName+"/", overlay=File(root+"Overlay.mov"),comp=app.project.items.addComp("Salma / Canvas",%d,%d,1,%d/30,30);
function add(name){comp.layers.add(app.project.importFile(new ImportOptions(File(root+name))));}
if(overlay.exists){add("plate.mp4");add("Overlay.mov");}else add("film.mp4");comp.openInViewer();}finally{app.endUndoGroup();}})();"""%(w,h,N))
    xml=timeline.export([m],[dict(id=0,a=0,b=m['seconds'])],c['name'])
    (out/'Premiere.xml').write_bytes(xml if isinstance(xml,bytes) else xml.encode())
    return dict(frames=N,issues=[],blend=False,code=True,alpha=alpha)
