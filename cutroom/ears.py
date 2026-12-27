"""Local audio descriptors and optional CLAP audio/text embeddings."""
import performance as perf
import hashlib,json,math,os,sqlite3,threading,statistics,sys
from pathlib import Path
from timeline import run
DB=Path.home()/'.cutroom-audio.sqlite3'
MODEL='laion/clap-htsat-unfused'
MUSIC=['soft emotional piano','warm acoustic guitar','luxury cinematic orchestral strings','epic dramatic trailer','upbeat corporate pop','energetic electronic dance music','dark hip hop trap beat','lofi chill jazz','ambient atmospheric pads','rock guitar and drums','Arabic oud percussion','funky bass groove','tense suspense underscore','vocals and singing']
FX=['short mouse click or tap','digital notification beep','camera shutter','swishing whoosh transition','cinematic rising sweep','low bass impact boom','door closing','footsteps','water splashing','wind blowing','birds chirping','crowd and room ambience','traffic and street noise','rain falling','applause','glass breaking','paper rustling','explosion','electronic glitch','soft pop']
def database():
    db=sqlite3.connect(DB,timeout=30)
    db.execute('CREATE TABLE IF NOT EXISTS scans (id TEXT PRIMARY KEY, info TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS changes (digest TEXT PRIMARY KEY, kind TEXT)')
    return db
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def descriptors(pcm,env):
    peak=max(env)
    active=[i for i,v in enumerate(env) if v>=peak*.08]
    span=(active[-1]-active[0]+1)/50
    rise=(env.index(peak)-active[0])/50
    delta=sum((a-b)**2 for a,b in zip(pcm,pcm[1:]))
    brightness=math.sqrt(delta/max(1,sum(a*a for a in pcm)))
    # Autocorrelation of positive energy changes at 50 Hz, with a minimum of four repeats.
    novelty=[max(0,b-a)/peak for a,b in zip(env,env[1:])]
    mean=statistics.mean(novelty) if novelty else 0
    pulse=[x-mean for x in novelty]
    power=sum(x*x for x in pulse)
    lags=range(16,min(51,len(pulse)//4+1))
    corr,lag=max(((sum(x*y for x,y in zip(pulse,pulse[j:]))/max(1e-8,power),j) for j in lags),default=(0,0))
    bpm=round(3000/lag) if corr>.17 and span>3 else 0
    kind='music' if (span>=4 and bpm) or (span>=7 and brightness<1.08) else 'sfx'
    tags=['bright' if brightness>1.05 else 'dark bass' if brightness<.48 else 'warm',
          'sharp attack' if rise<.06 else 'gradual attack' if rise>.25 else 'soft attack']
    if bpm:tags+=['rhythmic','fast energetic' if bpm>=115 else 'slow relaxed' if bpm<90 else 'midtempo']
    elif span>=5:tags+=['sustained ambient']
    if span<.24:tags+=['click tap short']
    elif span<4:
        if rise/span>.64:tags+=['riser sweep']
        elif rise>.09:tags+=['whoosh swell']
        elif brightness<.85:tags+=['impact thud']
        else:tags+=['snap burst']
    return dict(kind=kind,tags=tags,bpm=bpm,pulse=round(corr,3),brightness=round(brightness,3),attack=round(rise,3))
class Listener:
    def __init__(self):
        os.environ['HF_HUB_OFFLINE']='1';os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
        try:
            import numpy as np,torch
            from transformers import ClapModel,ClapProcessor
            self.device='cpu'
            torch.set_num_threads(perf.threads())
            if perf.current=='quality' and torch.cuda.is_available() and torch.cuda.mem_get_info()[0]>6*1024**3:self.device='cuda'
            self.np=np;self.t=torch
            self.process=ClapProcessor.from_pretrained(MODEL,local_files_only=True)
            self.model=ClapModel.from_pretrained(MODEL,local_files_only=True).eval()
            try:self.model.to(self.device)
            except RuntimeError:
                self.device='cpu';self.model.cpu();torch.cuda.empty_cache()
                perf.notice='CLAP on CPU after GPU allocation failed'
            self.prompts={}
            self.labels=['instrumental music, '+k for k in MUSIC]+['a sound effect of '+k for k in FX]+['a person speaking without music']
            self.text(self.labels)
        except Exception as e:raise ValueError('CLAP unavailable. Run Install-Listener.cmd or select Acoustic scan. '+str(e)[:180]) from None
    def encode(self,batch,fn):
        with self.t.inference_mode():
            x=fn(**batch.to(self.device))
            if not self.t.is_tensor(x):x=x.pooler_output
            return self.t.nn.functional.normalize(x,dim=-1).cpu().numpy()
    def text(self,strings):
        new=list(dict.fromkeys(x for x in strings if x not in self.prompts))
        if new:
            batch=self.process.tokenizer(new,padding=True,truncation=True,max_length=77,return_tensors='pt')
            vectors=self.encode(batch,self.model.get_text_features)
            self.prompts.update(zip(new,vectors))
        return self.np.stack([self.prompts[x] for x in strings])
    def describe(self,p,item):
        np=self.np;duration=item['duration'];room=max(0,duration-10)
        offsets=[0] if room==0 else sorted({round(room*q,3) for q in (.1,.5,.9)})
        vectors=[]
        for offset in offsets:
            data=run('ffmpeg','-nostdin','-v','error','-ss',str(offset),'-i',str(p),'-t','10','-map','0:a:0','-ac','1','-ar','48000','-f','f32le','-')
            pcm=np.frombuffer(data,dtype='<f4').copy()[:480000]
            if not len(pcm):continue
            batch=self.process.feature_extractor(pcm,sampling_rate=48000,return_tensors='pt')
            vectors.append(self.encode(batch,self.model.get_audio_features)[0])
        if not vectors:raise ValueError('Empty audio input')
        matrix=np.stack(vectors)
        scores=(matrix@self.text(self.labels).T).mean(axis=0)
        music=float(max(scores[:len(MUSIC)]));sfx=float(max(scores[len(MUSIC):-1]))
        kind='music' if music>sfx else 'sfx'
        if float(scores[-1])>max(music,sfx):kind='review'
        top=sorted(range(len(scores)),key=lambda i:-scores[i])[:3]
        item.update(kind=kind,semantic=[self.labels[i] for i in top],vectors=matrix.tolist(),margin=round(abs(music-sfx),3))
    def match(self,item,query):
        return float((self.np.asarray(item['vectors'])@self.text([query])[0]).mean())

def index(state,opts,stop):
    import sound
    if not opts.get('authorized'):raise ValueError('Confirm you can analyze these local files.')
    raw=opts.get('folder','').strip().strip('"')
    if not raw:raise ValueError('Choose an audio library.')
    root=Path(raw).expanduser().resolve()
    if not root.is_dir():raise ValueError('Folder not found.')
    use=opts.get('listener','acoustic')=='clap'
    state.update(status='Loading local listener…',catalog=None,_audioPaths={})
    perf.audio_start()
    model=Listener() if use else None
    perf.listener=model
    db=database();warnings=[];items=[];seen=set();cache=0;duplicates=0
    try:
        paths=[]
        for folder,dirs,files in os.walk(root,followlinks=False):
            dirs[:]=[d for d in dirs if not d.startswith('Cutroom-Mix-')]
            for name in files:
                p=Path(folder)/name
                if p.suffix.lower() in sound.FORMATS and p.resolve().is_relative_to(root):paths.append(p)
        for n,p in enumerate(paths,1):
            if stop.is_set():raise ValueError('Scan stopped. Completed files cached.')
            state['status']=f'Listening locally · {n}/{len(paths)} · '+p.name
            try:
                sha=digest(p)
                if sha in seen:duplicates+=1;continue
                ident=('clap-v1-' if use else 'acoustic-v1-')+sha
                row=db.execute('SELECT info FROM scans WHERE id=?',(ident,)).fetchone()
                if row:item=json.loads(row[0]);cache+=1
                else:
                    item=sound.measure(p)
                    item.pop('path',None)
                    if model:model.describe(p,item)
                    with db:db.execute('INSERT OR REPLACE INTO scans VALUES (?,?)',(ident,json.dumps(item)))
                item["hits"]=[tuple(hit) for hit in item["hits"]]
                seen.add(sha)
                override=db.execute('SELECT kind FROM changes WHERE digest=?',(sha,)).fetchone()
                item.update(digest=sha,path=str(p),label=str(p.relative_to(root)),detected=item['kind'])
                if override:item['kind']=override[0]
                items.append(item)
            except (OSError,ValueError,KeyError,IndexError) as ex:warnings.append(p.name+' · '+str(ex)[:100])
    finally:db.close()
    items.sort(key=lambda i:i['digest'])
    public=[{k:v for k,v in i.items() if k in ('label','kind','detected','semantic','tags','digest','bpm','duration','attack','margin')} for i in items]
    perf.hits['audio']+=cache
    state['_audioPaths']={i['digest']:i['path'] for i in items}
    state['catalog']=dict(items=public,warnings=warnings,cached=cache,duplicates=duplicates,engine=('CLAP · '+model.device if model else 'Acoustic'))
    state['status']=f'{len(items)} unique sounds · {cache} cached · {duplicates} duplicates · {len(warnings)} skipped'
    return {k:[x for x in items if x['kind']==k] for k in ('music','sfx')},model
def correct(state,data):
    kind=data['kind']
    if kind not in ('music','sfx','review','auto'):raise ValueError('Unknown category')
    record=next(i for i in state['catalog']['items'] if i['digest']==data['digest'])
    db=database()
    try:
        with db:
            if kind=='auto':db.execute('DELETE FROM changes WHERE digest=?',(record['digest'],))
            else:db.execute('INSERT OR REPLACE INTO changes VALUES (?,?)',(record['digest'],kind))
        record['kind']=record['detected'] if kind=='auto' else kind
    finally:db.close()
    return record

def audition(state,sha):
    p=Path(state['_audioPaths'][sha])
    if not p.is_file() or digest(p)!=sha:raise ValueError('File changed. Rescan this folder.')
    row=next(x for x in state['catalog']['items'] if x['digest']==sha)
    start=max(0,row['duration']/2-6) if row['kind']=='music' else 0
    return run('ffmpeg','-nostdin','-v','error','-ss',str(start),'-i',str(p),'-t','12','-map','0:a:0','-ar','44100','-ac','2','-f','wav','-')
