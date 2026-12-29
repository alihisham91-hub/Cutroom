"""Motion Studio local render queue and non-destructive versions."""
from timeline import run,probe,job_context,Fraction
from pathlib import Path
import json,os,secrets,shutil,subprocess,time,random,re,tempfile,sys
import salma
ROOT=Path(__file__).resolve().parent
def renderer():
    paths=[ROOT/'runtime/Lib/site-packages/playwright/driver/node.exe',Path((ROOT/'node-path.txt').read_text().strip()),Path(shutil.which('node') or 'missing')]
    for p in paths:
        if p.is_file():return str(p)
    raise ValueError('Install Node.js x64 (22 or 24) and restart Cutroom.')
def overlay(plan,dest,full=False):
    data=json.loads(plan.read_text(encoding='utf8'))
    size=data['width'],data['height']
    w,h=[round(x*(1 if full else min(1,960/max(size)))/2)*2 for x in size]
    frames=round(data['duration']*data['fps'])
    args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgba','-s',f'{w}x{h}','-r',str(Fraction(data['fps']).limit_denominator(1001)),'-i','pipe:0','-threads','4']
    if full:args+=['-c:v','prores_ks','-profile:v','4','-pix_fmt','yuva444p10le','-alpha_bits','16']
    else:args+=['-c:v','qtrle','-pix_fmt','argb']
    args.append(str(dest))
    flags=subprocess.CREATE_NO_WINDOW
    with tempfile.TemporaryFile() as log:
        a=subprocess.Popen([renderer(),str(ROOT/'layers.js'),str(plan),str(w),str(h)],stdout=subprocess.PIPE,stderr=log,creationflags=flags)
        b=None
        try:
            b=subprocess.Popen(args,stdin=a.stdout,stderr=log,creationflags=flags)
            a.stdout.close()
            end=time.monotonic()+max(120,frames*.9)
            while b.poll() is None:
                if getattr(job_context,'stop',None) and job_context.stop.is_set():raise ValueError('Stopped by editor')
                if time.monotonic()>end:raise ValueError('Motion export timeout')
                time.sleep(.12)
            if a.wait(8) or b.returncode:
                log.seek(0);raise ValueError(log.read().decode(errors='replace')[-800:])
            if probe(dest)['frames']!=frames:raise ValueError('Incomplete overlay')
        finally:
            for p in [a,b]:
                if p and p.poll() is None:p.kill();p.wait()
def source(state,index,base):
    if base.exists():return
    lines=[]
    reel=state['reels'][index];md=state['media'];first=md[reel['rows'][0]['id']]
    w,h=first['displayW'],first['displayH']
    w,h=[max(2,2*round(x*min(1,960/max(w,h))/2)) for x in (w,h)]
    fps=first['fps']
    with tempfile.TemporaryDirectory(dir=base.parent) as tmp:
        tmp=Path(tmp)
        for i,row in enumerate(reel['rows']):
            m=md[row['id']];args=['ffmpeg','-v','error','-y','-ss',str(row['a']),'-i',m['path']]
            if not m['ch']:args+=['-f','lavfi','-i','anullsrc']
            sf=Fraction(m['fps'])
            length=max(1,round((min(round(row['b']*sf),m['frames'])-round(row['a']*sf))*Fraction(fps)/sf))/float(Fraction(fps))
            run(*args,'-t',str(length),'-map','0:v:0','-map','0:a:0' if m['ch'] else '1:a:0','-vf',f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-ar','48000','-ac','2','-c:a','aac',str(tmp/f'{i}.mp4'))
            lines.append("file '"+str(i)+".mp4'")
        (tmp/'list.txt').write_text('\n'.join(lines))
        run('ffmpeg','-v','error','-y','-f','concat','-safe','1','-i',str(tmp/'list.txt'),'-c','copy','-movflags','+faststart',str(tmp/'source.mp4'))
        (tmp/'source.mp4').replace(base)
def location(state,index):
    root=Path(state['out'])/'Motion'/str(index)
    root.mkdir(parents=True,exist_ok=True)
    return root
def version(state,index,uid):
    return next(x for x in state['reels'][index].get('versions',[]) if x['id']==uid)
def render(state,index,d,save):
    reel=state['reels'][index]
    dest=location(state,index)
    state['status']='Preparing source for playback'
    base=dest/'source.mp4';source(state,index,base)
    history=reel.setdefault('versions',[])
    prev=version(state,index,d['parent']) if d.get('parent') else None
    mix=version(state,index,d['mix']) if d.get('mix') else None
    count=max(1,min(20,int(d.get('count',6))))
    pool=list(salma.kinds)
    random.shuffle(pool)
    preferred=salma.direction(state.get('brief','')+' '+reel['title'])['kind']
    if not history:pool.remove(preferred);pool.insert(0,preferred)
    if prev and pool[0]==prev['kind']:pool.reverse()
    for j in range(count):
        uid=secrets.token_hex(8)
        kind=prev['kind'] if prev and d.get('mode') in ('similar','revise') else pool[j%len(pool)]
        state['status']=f'Salma • {kind} • rendering {j+1} of {count}'
        notes=d.get('note','')[:400];lower=notes.lower()
        opts=dict(kind=kind,title=reel['title'],caption='',position='Bottom',speed=1)
        if prev:opts.update(prev['opts']);opts['kind']=kind
        if history and (not prev or d.get('mode')!='revise'):
            opts.update(profile=random.choice(salma.db['profiles'])['name'],speed=round(random.uniform(.76,1.34),2),accent=random.choice(['#ff866a','#76ddca','#cabaef','#ffd27e','#d3ff87','#ff91d2']))
        if mix:
            opts['kind']=mix['kind'];opts['speed']=mix['opts']['speed']
        if d.get('title'):opts['title']=d['title'][:80]
        if 'caption' in d:opts['caption']=d['caption'][:64]
        if d.get('position') in ['Top','Middle','Bottom']:opts['position']=d['position']
        for pos in ['top','bottom','middle']:
            if re.search(r'\b'+pos+r'\b',lower):opts['position']=pos.title()
        for k in pool:
            if k.lower() in lower:opts['kind']=k
        if 'faster' in lower:opts['speed']=1.45
        if 'slower' in lower:opts['speed']=.65
        match=re.search('#[a-fA-F0-9]{6}',notes)
        if match:opts['accent']=match[0]
        if 'cues' in d:opts['cues']=d['cues']
        info=salma.build(state,index,opts)
        plan=Path(info['path']).with_suffix('.json')
        tmp=dest/(uid+'-draft.mov')
        try:
            overlay(plan,tmp)
            run('ffmpeg','-v','error','-y','-i',str(base),'-i',str(tmp),'-filter_complex','[0:v][1:v]overlay=eof_action=pass:repeatlast=0','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(dest/(uid+'.mp4')))
            run('ffmpeg','-v','error','-y','-i',str(tmp),'-vf',"split[a][b];[a]format=rgb24,geq=r='64+24*mod(floor(X/20)+floor(Y/20),2)':g='64+24*mod(floor(X/20)+floor(Y/20),2)':b='64+24*mod(floor(X/20)+floor(Y/20),2)'[bg];[bg][b]overlay",'-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p',str(dest/(uid+'-alpha.mp4')))
        finally:tmp.unlink(missing_ok=True)
        history.append(dict(id=uid,num=len(history)+1,opts=opts,parent=d.get('parent'),mix=d.get('mix'),note=notes,at=d.get('at',0),favorite=False,**info))
        save()
    state['status']='Motion previews ready'
def alpha(state,index,uid):
    item=version(state,index,uid)
    target=location(state,index)/(uid+'.mov')
    if not target.exists():
        state['status']='Exporting transparent ProRes 4444 • '+item['kind']
        temp=target.with_name(uid+'-render.mov')
        try:overlay(Path(item['path']).with_suffix('.json'),temp,True);temp.replace(target)
        finally:temp.unlink(missing_ok=True)
    return target

