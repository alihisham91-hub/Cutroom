"""Director. Claude owns the shot decisions. Scene data never runs as code."""
import base64, json, math, os, re, secrets, threading
from pathlib import Path
import timeline
from resilience import save

lock=threading.RLock()
CRAFT="""
Work like a senior designer and editor. Establish a single visual thesis per beat.
Example of reasoning only: if speech contrasts two legal roles, ask whether a short label
or a sequential reveal of the difference clarifies it. Never infer a law, statistic or title.
If a hand turns over a product, consider letting the gesture carry the reveal in silence.
Do not transplant these examples. Decide from THIS footage and brief.
Sketch alternatives with genuinely different storytelling, not palette variations. Test
the hierarchy at phone size, the silhouette, optical alignment, rhythm of shapes and type,
Arabic joining, wording, negative space, subject interaction and the exact moment to remove each mark.
Choreograph anticipation, accent, readable hold and release where appropriate. Avoid continuous drift,
repetitive bounce, arbitrary badges, dashboard panels, empty ornament and generic slogans.
Compare against a clean cut. Remove anything whose absence improves clarity. Use the full
Bezier toolset for custom forms. If a reference exists, state why it fits or reject it;
describe transferable craft only. Never transplant motifs, palette, layouts or subject matter.
Explain the editorial payoff in each reason. A calm solution can be the strongest.
"""
SPEC="""
Deliver editable artwork in source pixels, origin upper left, layer order back to front.
Each layer {kind:"text"|"caption"|"path"|"rect"|"ellipse",name,text,font (PostScript name),
size (px),color:"#RRGGBB",stroke:"#RRGGBB",line (stroke width),fill (boolean),
x,y (center),w,h (shape dimensions),points (path only, relative to center,
each [x,y] or [x,y,inDx,inDy,outDx,outDy] for Bezier handles),closed (boolean),
start,end (seconds),ease:"smooth"|"linear",keys:[[absoluteSeconds,centerX,centerY,scalePercent,opacityPercent,rotationDegrees],...]}.
Use sparse keys. Every title must fit with 8% side margins and 16% bottom clearance.
Keep faces, gestures, products and existing type legible. No borders or artificial letterboxing.
Art direct custom curves, rhythms, typography and negative space for this specific footage.
Use connected Arabic words in logical order, deliberate line breaks, no letter spacing.
Use timed caption phrases or single word layers for emphasis. Respect dialect. No fake statistics,
quotes, titles, legal claims, logos or credits. Only use supplied words or verified speech for copy.
When explaining relationships use meaningful diagrams with separate editable parts.
Clean footage and empty layers are valid. Do not force visual effects or invent a campaign.
"""
def num(v,lo,hi):
    v=float(v)
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f'Value outside {lo}–{hi}')
    return v

def layers(rows,p):
    if not isinstance(rows,list) or len(rows)>500:raise ValueError('Expected up to 500 layers')
    w,h,d=p['w'],p['h'],p['duration']
    out=[]
    for r in rows:
        kind=r['kind']
        if kind not in ('caption','text','rect','ellipse','path'):raise ValueError('Unsupported layer '+str(kind))
        a=num(r.get('start',0),0,d);b=num(r.get('end',d),a,d+.05)
        if min(b,d)<=a:raise ValueError('Layer duration must be positive')
        z=dict(kind=kind,start=a,end=min(b,d),closed=bool(r.get('closed',False)),fill=bool(r.get('fill',True)),
               ease='linear' if r.get('ease')=='linear' else 'smooth',points=[],keys=[])
        for k,default in dict(text='',name=kind,font='ArialMT').items():
            z[k]=str(r.get(k) or default)[:1200 if k=='text' else 100].replace('\0','')
        for k,default in dict(color='#ffffff',stroke='#000000').items():
            z[k]=r.get(k,default)
            if not re.fullmatch('#[a-fA-F0-9]{6}',z[k]):raise ValueError('Expected hex color')
        for k,default in dict(x=w/2,y=h/2,w=w/4,h=h/8,size=w/16,line=0).items():
            z[k]=num(r.get(k,default),-8000 if k in ('x','y') else 0,8000)
        if kind=='path':
            if not 2<=len(r['points'])<=1024:raise ValueError('Path requires 2–1024 vertices')
            for xy in r['points']:
                if len(xy) not in (2,6):raise ValueError('Invalid Bezier point')
                z['points'].append([num(i,-8000,8000) for i in xy])
        for key in r.get('keys',[]):
            t,x,y,s,o,rot=key
            z['keys'].append([num(t,0,d+.05),num(x,-8000,8000),num(y,-8000,8000),num(s,0,2000),num(o,0,100),num(rot,-36000,36000)])
        z['keys'].sort()
        if len(z['keys'])>4000:raise ValueError('Too many keyframes')
        out.append(z)
    if len(json.dumps(out,ensure_ascii=False).encode())>650000:raise ValueError('Split this sequence into shorter scenes')
    return out

def folder(root,uid):
    if not re.fullmatch('[0-9a-f]{16}',uid):raise ValueError('Invalid project')
    return root/uid

def read(file):
    return json.loads(file.read_text(encoding='utf8'))

def run(e,d):
    import remotion6
    root=e.home/'Director8';root.mkdir(exist_ok=True)
    dest=folder(root,d['uid']);dest.mkdir(exist_ok=True)
    save(root/'last-request.json',{k:v for k,v in d.items() if k not in ('bridge','confirmRetry','_restores')})
    if d.get('review'):
        check(e,d,root);return
    if (dest/'scene.json').exists():return
    plate=dest/'plate.mp4'
    if d.get('parent'):
        old=folder(root,d['parent'])
        p=read(old/'scene.json')
        if d['rev']!=p['rev']:raise ValueError('Scene changed. Reopen before animating.')
        if not plate.exists():
            try:os.link(old/'plate.mp4',plate)
            except OSError:
                import shutil
                shutil.copyfile(old/'plate.mp4',plate)
        selected=p['ideas'][int(d['index'])]
        prompt='Finish this approved style frame across the entire clip. Preserve edits. Return {"ideas":[{"name":"...","reason":"...","at":0,"layers":[]}]} with one fully timed design. '+json.dumps([selected,p['analysis']],ensure_ascii=False)
        if selected.get('review'):
            prompt+=' Revise to resolve critique with purposeful motion. Keep strengths, rebuild weak parts.'
    else:
        src=Path(d['path'].strip().strip('"')).resolve(strict=True)
        if not src.is_file():raise ValueError('Select a footage file')
        e.meter.phase('Conform source and audio',6)
        if not plate.exists():
            temp=dest/'conform.mp4'
            timeline.run('ffmpeg','-y','-v','error','-ss',str(num(d.get('offset',0),0,86400)),'-i',str(src),'-t',str(num(d['seconds'],.3,120)),'-map','0:V:0','-map','0:a:0?','-vf','fps=30,scale=trunc(iw*sar/2+0.5)*2:trunc(ih/2)*2,setsar=1','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-ac','2','-movflags','+faststart',str(temp))
            temp.replace(plate)
        if d.get('reference','').strip() and not (dest/'reference.mp4').exists():
            ref=Path(d['reference'].strip().strip('"')).resolve(strict=True)
            timeline.run('ffmpeg','-y','-v','error','-i',str(ref),'-t','12','-an','-vf','fps=24,scale=720:720:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1','-pix_fmt','yuv420p','-c:v','libx264',str(dest/'ref.tmp.mp4'))
            (dest/'ref.tmp.mp4').replace(dest/'reference.mp4')
        m=timeline.probe(plate);w,h=remotion6.match_size(m)
        p=dict(w=w,h=h,duration=m['seconds'],audio=bool(m['ch']),brief=d.get('brief','')[:4000],copy=d.get('copy','')[:18000],source=src.name,offset=d.get('offset',0))
        prompt="""Watch and listen first. Identify shot boundaries, protected subjects, speech vs room tone vs music and the viewer's takeaway per beat. If audio is inaccessible say so and never guess dialogue. Choose the editorial approach freely, including a music-only plan with no overlays if warranted. Propose three distinct representative style frames before animation, each with a meaningful time at which all its design layers are visible. Return {"analysis":"evidence, timestamped transcript if audible, edit and sound plan, uncertainties","ideas":[{"name":"...","reason":"...","at":1,"layers":[]}]}. """
    if not e.live_models:e.account(False)
    if not e.live_models:raise ValueError(e.auth)
    e.meter.phase('Claude • choreography' if d.get('parent') else 'Claude • editorial study',28)
    context={k:p[k] for k in ('w','h','duration','audio','brief','copy')}
    context['notes']=e.db.get('notes',[])[:8]
    model=d.get('model','auto')
    if not d.get('parent'):
        e.turn_stage='editor8'
        e.meter.phase('Understand original footage',20)
        memo=dest/'editor.json'
        if not memo.exists():
            result=e.ai(model,'Watch the original video and listen before designing. Return {"analysis":"timestamped shot map, visible evidence, purpose, gaze, hands, safe space, dialogue transcript in original language with times if audible, uncertainties, what needs explanation, where to leave alone, sound plan and why"}. Never invent speech. Separate incidental conversation from narration. Decide what to show without assuming graphics are necessary. '+json.dumps({k:v for k,v in context.items() if k!='notes'},ensure_ascii=False),plate)
            if not result.get('analysis'):raise ValueError('No editorial analysis returned')
            save(memo,result)
        p['analysis']=str(read(memo)['analysis'])[:20000]
        context['independent footage assessment']=p['analysis']
    if not d.get('parent') and (dest/'reference.mp4').exists():
        e.turn_stage='reference8'
        e.meter.phase('Extract transferable craft',38)
        principles=e.ai(model,'Study this silent reference separately. Based on the attached original shot assessment, identify transferable design principles or reject it as irrelevant. No content, wording, motifs, colors, layouts or identities. Return {"principles":"why useful or rejected, hierarchy, optical spacing, easing, hold duration, visual clarity only"}. '+p['analysis'],dest/'reference.mp4')
        p['craft']=str(principles['principles'])[:2000]
        p['analysis']+='\nReference • '+p['craft']
    context['optional craft observations']=p.get('craft','')
    e.turn_stage='director8'
    e.meter.phase('Claude • choreography' if d.get('parent') else 'Claude • style frames',54)
    reply=e.ai(model,prompt+CRAFT+SPEC+json.dumps(context,ensure_ascii=False),plate)
    if e.stop.is_set():return
    e.meter.phase('Validate editable layers',90)
    save(dest/'response.json',reply)
    if not reply.get('ideas'):raise ValueError('Missing designs. Check the saved response.')
    p.update(uid=d['uid'],rev=1,animated=bool(d.get('parent')),ideas=[],analysis=(p.get('analysis','')+'\n'+str(reply.get('analysis','')))[:25000])
    for item in reply['ideas'][:3]:
        p['ideas'].append(dict(name=str(item['name'])[:100],reason=str(item.get('reason',''))[:2000],at=num(item.get('at',0),0,p['duration']),layers=layers(item['layers'],p)))
    save(dest/'scene.json',p)
    save(root/'current.json',p['uid'])

def srt(rows):
    def stamp(t):
        m,ms=divmod(round(t*1000),1000);m,s=divmod(m,60);h,m=divmod(m,60)
        return f'{h:02}:{m:02}:{s:02},{ms:03}'
    return '\n\n'.join(f"{i+1}\n{stamp(r['start'])} --> {stamp(r['end'])}\n{r['text']}" for i,r in enumerate(sorted((r for r in rows if r['kind']=='caption'),key=lambda r:r['start'])))

def action(home,d):
    root=home/'Director8';op=d['op']
    if op=='last':
        if not (root/'last-request.json').exists():raise ValueError('No saved Director request')
        return read(root/'last-request.json')
    if op=='list':
        return [x.parent.name for x in sorted(root.glob('*/scene.json'),key=lambda f:f.stat().st_mtime,reverse=True)]
    if not d.get('uid') and not (root/'current.json').exists():return {}
    dest=folder(root,d.get('uid') or read(root/'current.json'));file=dest/'scene.json'
    with lock:
        p=read(file)
        if op=='load':return p
        if p['rev']!=d['rev']:raise ValueError('A newer revision exists. Reopen project.')
        idea=p['ideas'][int(d['index'])]
        if op=='frame':
            n=int(num(d['frame'],0,1440))
            raw=base64.b64decode(d['image'],validate=True)
            if not raw.startswith(b'\x89PNG\r\n\x1a\n') or len(raw)>1500000:raise ValueError('Invalid overlay')
            f=folder(dest,d['batch']);f.mkdir(exist_ok=True)
            (f/('%04d.png'%n)).write_bytes(raw)
            return {}
        if op=='save':
            idea.pop('review',None)
            rows=layers(d['layers'],p)
            save(dest/f"revision-{p['rev']}.json",p)
            idea['layers']=rows;p['rev']+=1;save(file,p)
            return dict(rev=p['rev'])
        if op in ('export','ae'):
            out=dest/('Adobe-'+secrets.token_hex(4));out.mkdir()
            data=dict(w=p['w'],h=p['h'],duration=p['duration'],layers=idea['layers'],id=out.name)
            script='var scene8='+json.dumps(data,ensure_ascii=True,allow_nan=False)+';\n'+Path(__file__).with_name('adobe8.jsx').read_text(encoding='utf8')
            (out/'Build.jsx').write_text(script,encoding='utf8')
            subs=srt(idea['layers'])
            if subs:(out/'Captions.srt').write_text(subs,encoding='utf-8-sig')
            save(out/'layers.json',data)
            if op=='ae':
                import salma
                salma.launch(out/'Build.jsx')
            else:os.startfile(out)
            return dict(path=str(out))
        if op!='track':raise ValueError('Unknown edit')
    return track(dest/'plate.mp4',p,d)

tracker=threading.Lock()
def track(path,p,d):
    """Bounded template matching. Return absolute positions, never silently extrapolate."""
    import numpy as np
    w,h=p['w'],p['h'];W,H=w//4,h//4
    a=num(d['start'],0,p['duration']);b=num(d['end'],a,min(a+15,p['duration']+.05))
    x,y=round(num(d['x'],0,w)/4),round(num(d['y'],0,h)/4)
    if not tracker.acquire(False):raise ValueError('Another track is running')
    try:
        raw=timeline.run('ffmpeg','-v','error','-ss',str(a),'-i',str(path),'-t',str(b-a),'-vf',f'fps=12,scale={W}:{H}','-pix_fmt','gray','-f','rawvideo','-')
        frames=np.frombuffer(raw,dtype='uint8').reshape(-1,H,W)
        if len(frames)<2 or min(x,y,W-x,H-y)<9:raise ValueError('Start inside the shot on a visible detail')
        patch=frames[0,y-8:y+9,x-8:x+9].astype('f')
        patch-=patch.mean()
        if patch.std()<6:raise ValueError('Choose a more distinctive detail')
        keys=[]
        for i,f in enumerate(frames):
            if i:
                l=max(x-18,0);t=max(y-18,0)
                tiles=np.lib.stride_tricks.sliding_window_view(f[t:y+19,l:x+19],(17,17)).astype('f')
                tiles-=tiles.mean((2,3),keepdims=True)
                score=(tiles*patch).mean((2,3))/(tiles.std((2,3))*patch.std()+.01)
                if score.max()<.72:break
                dy,dx=np.unravel_index(score.argmax(),score.shape)
                x=int(l+dx+8);y=int(t+dy+8)
            keys.append([a+i/12,x*4,y*4,100,100,0])
        return dict(keys=keys,lost=len(keys)<len(frames))
    finally:tracker.release()

def check(e,d,root):
    """Composite the editor's transparent frames on the plate for a separate visual pass."""
    dest=folder(root,d['uid']);file=dest/'scene.json'
    p=read(file);idea=p['ideas'][int(d['index'])]
    if p['rev']!=d['rev']:raise ValueError('Save a new proof after editing')
    batch=folder(dest,d['batch']);movie=batch/'proof.mp4'
    rate=min(12,math.ceil(240/p['duration']))
    total=math.ceil(rate*p['duration'])
    if not movie.exists():
        e.meter.phase('Composite review frames',18)
        if any(not (batch/('%04d.png'%i)).exists() for i in range(total)):raise ValueError('Incomplete proof')
        timeline.run('ffmpeg','-y','-v','error','-i',str(dest/'plate.mp4'),'-framerate',str(rate),'-i',str(batch/'%04d.png'),
                     '-filter_complex',f"[0:v]fps={rate},scale={p['w']//2*2}:{p['h']//2*2}[base];[1:v]scale={p['w']}:{p['h']}[art];[base][art]overlay=0:0,fps=30,format=yuv420p[v]",
                     '-map','[v]','-map','0:a:0?','-c:v','libx264','-preset','veryfast','-c:a','aac',str(batch/'temp.mp4'))
        (batch/'temp.mp4').replace(movie)
        for f in batch.glob('*.png'):f.unlink()
    if not e.live_models:e.account(False)
    e.meter.phase('Claude • critique composite',55)
    result=e.ai(d.get('model','auto'),"""Review this actual composite as a demanding senior motion designer on a phone. Report only observable issues with timecodes. Check subject occlusion, safe area, craft and originality of illustration, typography (including joined Arabic and hierarchy), contrast, speech sync, data accuracy, restraint, easing and visual continuity. Flag generic, irrelevant or template-like decoration. This is sampled footage, state limitations. Give actionable changes and what should stay, including timestamped evidence like 1.5s. Explain whether each addition beats a clean shot. Return {"verdict":"revise" or "pass","notes":"timecoded critique"}. Brief and approved copy: """+json.dumps([p['brief'],p['copy']],ensure_ascii=False),movie)
    with lock:
        if read(file)['rev']!=p['rev']:raise ValueError('Review superseded by newer edits')
        notes=str(result.get('notes','')).strip()
        if len(notes)<35 or not re.search(r'\d+(?:[:.]\d+|s)',notes):raise ValueError('Review lacks timed evidence. Check draft manually.')
        idea['review']=dict(verdict='pass' if result.get('verdict')=='pass' else 'revise',notes=str(result['notes'])[:6000],rate=rate)
        p['rev']+=1;save(file,p);save(root/'current.json',p['uid'])
