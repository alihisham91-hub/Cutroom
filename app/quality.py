"""Independent research and review, scoped to public project pages and per-brief sessions."""
from pathlib import Path
import time,subprocess,tempfile,threading,json,sys,os,re,html,shutil,zipfile,webbrowser,math,statistics
import cv2,numpy as np
import lab,timeline,freestyle,cloud
ROOT=Path(__file__).resolve().parent
PROJECTS=lab.read(ROOT/'projects.json',[])
AXES=['composition','movement','hierarchy','detail','coherence']
# Catalog tags are English. Translate only retrieval terms, never the creative brief.
AR_TAGS={
    'شرح توضيح توضيحي تفسير قانون قانوني قانونية محامي محاماة محكمة مقارنة فصل استقالة تعليم تعليمي':'editorial illustration storytelling',
    'خط خطوط كتابة حروف عناوين عنوان نص نصوص تايبوغرافي تايبوجرافي كابشن كابتشن ترجمة':'typography title',
    'متحرك متحركة تحريك حركة':'motion animation',
    'مطبخ طاسة مقلاة حديد زهر طبخ طهي خامات معدن':'materials product',
    'اعلان اعلاني اعلانات تجاري تسويق':'commercial',
    'منتج منتجات':'product',
    'هوية علامة شعار براند':'brand identity',
    'عطر عطور تجميل':'fragrance beauty luxury',
    'ازياء ملابس موضة':'fashion',
    'رياضة رياضي كرة':'sports',
    'سيارة سيارات':'automotive',
    'موسيقى صوت':'audio',
    'قصة سرد حكاية':'storytelling',
    'شخصيات شخصية':'character',
}
def terms(brief):
    t=re.sub(r'[ـً-ٰٟ]','',brief.lower()).translate(str.maketrans('إأآى','اااي'))
    words=set(re.findall(r'[^\W_]+',t))
    for token in list(words):
        for prefix in ('وال','بال','لل','ال','و'):
            if token.startswith(prefix):words.add(token[len(prefix):])
    for group,tags in AR_TAGS.items():
        if words.intersection(group.split()):words.update(tags.split())
    return words
def rank(brief):
    keywords=terms(brief)
    ranked=sorted(PROJECTS,key=lambda p:-len(keywords.intersection(re.findall('[a-z]{3,}',' '.join(p[:3]).lower()))))
    order=[];seen=set()
    while ranked:
        for p in ranked[:]:
            if p[0] in seen:continue
            seen.add(p[0]);order.append(p);ranked.remove(p)
        seen.clear()
    return order
def readframes(p):
    cap=cv2.VideoCapture(str(p))
    try:
        while True:
            ok,f=cap.read()
            if not ok:break
            yield cv2.resize(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),(96,54))
    finally:cap.release()
def inspect(p):
    seq=list(readframes(p))
    if len(seq)<2:raise ValueError('No frames')
    diff=[float(cv2.absdiff(a,b).mean()) for a,b in zip(seq,seq[1:])]
    holds=[];start=None
    for i,d in enumerate(diff+[100]):
        if d<.16 and start is None:start=i
        if d>=.16 and start is not None:
            if i-start>=30:holds.append([start,i])
            start=None
    return dict(frames=len(seq),motion_frames=sum(x>.4 for x in diff),holds=holds,possible_flashes=[i for i in range(1,len(seq)-1) if min(diff[i-1:i+1])>35 and cv2.absdiff(seq[i-1],seq[i+1]).mean()<5],signature=np.stack(seq[::5]))
def sample(home,record,target):
    samples=record['samples'];ts=[s['time'] for s in samples]
    if len(ts)<10 or ts[-1]-ts[0]<2 or max(np.diff(ts))>.65:raise ValueError('Insufficient temporal coverage')
    frames=[];changes=0;prev=None
    for s in samples:
        f=cv2.imdecode(np.frombuffer((home/'Research'/s['file']).read_bytes(),np.uint8),1)
        if f is None or min(f.shape[:2])<140:raise ValueError('Image too small')
        h,w=f.shape[:2];scale=min(640/w,480/h);f=cv2.resize(f,(round(w*scale),round(h*scale)))
        h,w=f.shape[:2];canvas=np.zeros((480,640,3),np.uint8);canvas[(480-h)//2:(480-h)//2+h,(640-w)//2:(640-w)//2+w]=f
        if prev is not None and cv2.absdiff(canvas,prev).mean()>1:changes+=1
        prev=canvas;frames.append(canvas)
    if changes<7:raise ValueError('Too few different frames')
    length=min(5.,ts[-1]-ts[0])
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        raw=Path(work)/'sample.bgr'
        with raw.open('wb') as stream:
            for i in range(int(length*30)):
                stream.write(frames[int(np.argmin(abs(np.array(ts)-ts[0]-i/30)))].tobytes())
        res=timeline.tool(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','640x480','-r','30','-i',str(raw),'-pix_fmt','yuv420p',str(target)],timeout=25)
    if res.returncode:raise ValueError('Encoding failed')
    return dict(samples=len(ts),seconds=round(int(length*30)/30,3),timestamps=ts)
def research_one(cache,idx,result):
    studio,name,tags,url=PROJECTS[idx]
    key=lab.sha(url.encode())[:16]
    target=cache/(key+'.mp4');manifest=cache/(key+'.json')
    if not manifest.exists() or not target.exists():
        record=lab.read(result.parent/'capture.json',None)
        if not record:raise ValueError('Missing capture')
        stats=sample(result.parent,record,target)
        lab.save(manifest,dict(studio=studio,project=name,url=url,tags=tags,**stats))
    try:
        info=lab.read(manifest,{})
        sig=inspect(target)['signature'][:10]
        if len(sig)<10:raise ValueError('Short sample')
        np.save(result.with_suffix('.npy'),sig,allow_pickle=False)
        lab.save(result,dict(info=info,key=key))
    except Exception:
        manifest.unlink(missing_ok=True)
        raise

def terminate_scan(proc):
    if proc.poll() is not None:return
    if os.name=='nt':
        try:subprocess.run(['taskkill','/pid',str(proc.pid),'/t','/f'],timeout=5,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError,subprocess.TimeoutExpired):pass
    if proc.poll() is None:proc.kill()
    proc.wait(timeout=5)

def isolated(cache,idx,engine,label,timeout=65):
    with tempfile.TemporaryDirectory(dir=cache,ignore_cleanup_errors=True) as temp:
        result=Path(temp)/'result.json'
        key=lab.sha(PROJECTS[idx][3].encode())[:16]
        start=time.monotonic()
        if not (cache/(key+'.mp4')).exists() or not (cache/(key+'.json')).exists():
            engine.browser7.fetch(idx,result.parent,engine,label,min(45,timeout))
        if engine.stop.is_set():raise ValueError('Stopped')
        with (cache/'scan.log').open('ab') as log:
            proc=subprocess.Popen([sys.executable,'-E','-B','-X','utf8',str(ROOT/'scan_worker.py'),str(cache),str(idx),str(result)],cwd=ROOT,stdout=log,stderr=log,stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                while proc.poll() is None:
                    if engine.stop.wait(.25):raise ValueError('Research stopped')
                    elapsed=time.monotonic()-start
                    if elapsed>=timeout:raise ValueError('Site timed out')
                    engine.status=label+' · '+str(int(elapsed))+'s of '+str(timeout)+'s maximum'
            finally:terminate_scan(proc)
        if proc.returncode:raise ValueError('Research worker exited '+str(proc.returncode))
        data=lab.read(result,{})
        if 'error' in data:raise ValueError(data['error'])
        return data['info'],data['key'],np.load(result.with_suffix('.npy'),allow_pickle=False)

def collect(folder,engine,brief):
    cache=folder.parent/'Footage';cache.mkdir(exist_ok=True)
    from browser7 import Batch
    engine.browser7=Batch(cache)
    try:return scan_all(folder,engine,brief,cache)
    finally:engine.browser7.close();engine.browser7=None
def scan_all(folder,engine,brief,cache):
    progress=folder/'research-progress.json'
    bank=[];seen=set();sigs=[]
    projects=rank(brief)
    saved={r['key'] for r in lab.read(progress,[])}
    projects.sort(key=lambda item:lab.sha(item[3].encode())[:16] not in saved)
    for number,project in enumerate(projects,1):
        studio,name,tags,url=project
        if studio in seen:continue
        if engine.stop.is_set():raise ValueError('Research stopped')
        label=f'{studio} · project {number}/{len(projects)} · {len(bank)}/6 studios'
        engine.note(label)
        engine.meter.phase('Studio research',8+int(15*len(bank)/6))
        try:
            info,key,sig=isolated(cache,PROJECTS.index(project),engine,label)
            if engine.stop.is_set():raise ValueError('Research stopped')
            if any(np.abs(sig.astype(float)-x).mean()<3 for x in sigs):continue
            shutil.copyfile(cache/(key+'.mp4'),folder/(key+'.mp4'))
            sigs.append(sig)
            bank.append(dict(info,key=key,id='R'+str(len(bank)+1)))
            seen.add(studio)
            lab.save(progress,bank)
        except Exception as e:
            if engine.stop.is_set():raise ValueError('Research stopped') from None
            engine.note('Skipped '+studio+' • '+str(e)[:100])
        if len(bank)==6:break
    if len(bank)<4:raise ValueError('Fewer than four usable studios. Generation blocked. No new model request.')
    lab.save(folder/'sources.json',bank)
    return bank
def montage(folder,bank,films,out,canvas=None):
    w,h=canvas or (720,720)
    args=[];filters=[];names='';positions=[];offset=0.
    for i,(label,p) in enumerate([(r['id'],folder/(r['key']+'.mp4')) for r in bank]+films):
        seconds=timeline.probe(p)['seconds'];positions.append([label,round(offset,2),round(offset+seconds,2)]);offset+=seconds
        args+=['-i',str(p)]
        filters.append(f'[{i}:v]fps=30,scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=PTS-STARTPTS[v{i}]')
        names+=f'[v{i}]'
    timeline.run('ffmpeg','-v','error','-y',*args,'-filter_complex',';'.join(filters+[names+f'concat=n={len(positions)}:v=1:a=0,fps=30']),'-an','-pix_fmt','yuv420p','-preset','veryfast',str(out))
    return json.dumps(positions)
def valid(review,bank,duration,source=False):
    if not isinstance(review,dict) or review.get('original') is not True:return False
    points=review.get('axes',{})
    if not isinstance(points,dict):return False
    reasons=set()
    used=set();lengths={r['id']:r['seconds'] for r in bank}
    if source:
        lengths={'SOURCE':duration}
        if not all(review.get(field) is True for field in ('subjectClear','copyGrounded','inBounds','distinctConcept')):return False
    for a in AXES:
        x=points.get(a,{})
        if not isinstance(x,dict) or x.get('result') not in ['equal','better']:return False
        key=x.get('ref')
        if not isinstance(key,str) or key not in lengths or not isinstance(x.get('reason'),str) or len(x['reason'].strip())<24:return False
        reason=' '.join(x['reason'].casefold().split())
        if source and (reason in reasons or re.search(r'\b(placeholder|lorem ipsum|todo)\b',reason)):return False
        reasons.add(reason)
        for k,maxval in [('ref_s',lengths[key]),('film_s',duration)]:
            if type(x.get(k)) not in (int,float) or not 0<=x[k]<maxval:return False
        used.add(key)
    return used=={'SOURCE'} if source else len(used)>=2
