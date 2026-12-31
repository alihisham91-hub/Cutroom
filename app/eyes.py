"""What Claude is given for a clip: labelled frames and speech timed on this computer."""
import array,base64,hashlib,json,math,re,sys,tempfile
from fractions import Fraction
from pathlib import Path
import timeline

MODEL=Path.home()/'Cutroom-Models'/'whisper'

def frames(path,count=None,edge=768,start=0,length=None):
    """Exact source frames, evenly spaced. Returns [[seconds, jpeg]]."""
    m=timeline.probe(Path(path));fps=float(Fraction(m['fps']))
    length=min(length or m['seconds'],m['seconds']-start)
    count=count or max(8,min(60,round(length*4)))
    first=round(start*fps);step=max(1,math.ceil(length*fps/count))
    with tempfile.TemporaryDirectory(prefix='cutroom-') as folder:
        timeline.run('ffmpeg','-v','error','-i',str(path),'-an','-vf',
            f"select='gte(n,{first})*lt(n,{first+math.ceil(length*fps)})*not(mod(n-{first},{step}))',scale={edge}:{edge}:force_original_aspect_ratio=decrease:force_divisible_by=2",
            '-fps_mode','passthrough','-q:v','4',str(Path(folder)/'%04d.jpg'))
        shots=sorted(Path(folder).glob('*.jpg'))
        if not shots:raise ValueError('No frames could be read from '+Path(path).name)
        return [[round((first+i*step)/fps,2),p.read_bytes()] for i,p in enumerate(shots)]

def bursts(path):
    """Measured [start, end] of each stretch of sound, split at pauses of a quarter second."""
    raw=timeline.run('ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-ar','8000','-ac','1','-f','s16le','-')
    pcm=array.array('h');pcm.frombytes(raw[:len(raw)//2*2])
    if sys.byteorder=='big':pcm.byteswap()
    hop=80;level=[]
    for i in range(0,len(pcm)-hop+1,hop):
        block=pcm[i:i+hop]
        level.append(10*math.log10(sum(x*x for x in block)/hop+.01))
    if not level:return []
    order=sorted(level);floor=order[len(order)//10];loud=order[len(order)*9//10]
    if loud-floor<6:return [[0,len(level)/100]]
    gate=floor+(loud-floor)*.32
    out=[]
    for i,v in enumerate(level):
        if v<=gate:continue
        if out and i-out[-1][1]<25:out[-1][1]=i+1
        else:out.append([i,i+1])
    return [[a/100,b/100] for a,b in out if b-a>=8]

def place(rows,sound):
    """Fix word starts. A word after a pause starts at the measured onset of sound, not inside the pause."""
    out=[];prev=0;began=-1
    for text,a,b,aligned in rows:
        low=prev if aligned else max(a,prev-.1)
        b=max(b,low+.05)
        onsets=[s for s,_ in sound if low-.15<=s<b-.03 and s>began+.05]
        start=onsets[-1] if onsets else low
        if not onsets and not any(s-.05<=low<e-.05 for s,e in sound):
            ahead=next((s for s,_ in sound if low<s<=low+.8),None)
            if ahead is not None:start=ahead;b=max(b,start+.1)
        heard=sum(max(0,min(b,e)-max(start,s)) for s,e in sound)
        if sound and heard<.15 and heard<.2*(b-start):continue   # words invented during silence
        out.append(dict(t=text,a=round(start,3),b=round(b,3)));prev=b;began=start
    for i,w in enumerate(out):
        limit=out[i+1]['a'] if i+1<len(out) else max(w['b'],w['a']+.2)
        ends=[e for s,e in sound if w['a']<e<=limit+.05]
        w['b']=round(max(w['a']+.03,min(limit,ends[0] if ends else limit)),3)
    return out

def recognize(wav,lang,progress=None):
    from faster_whisper import WhisperModel
    model=WhisperModel(str(MODEL),device='cpu',compute_type='int8',local_files_only=True)
    segments,info=model.transcribe(str(wav),language=None if lang=='auto' else lang,word_timestamps=True,condition_on_previous_text=False,beam_size=5,vad_filter=True)
    rows=[]
    for s in segments:
        stop=getattr(timeline.job_context,'stop',None)
        if stop and stop.is_set():raise ValueError('Stopped by editor')
        rows+=[[w.word.strip(),round(w.start,3),round(w.end,3),False] for w in s.words or [] if re.search(r'\w',w.word)]
        if progress and info.duration:progress(min(99,100*s.end/info.duration))
    return rows

def words(path,home,lang='auto',progress=None):
    """Every spoken word with its start and end. Kept on disk, so a clip is only transcribed once."""
    if not MODEL.is_dir():raise ValueError('Speech model missing. Expected the Whisper folder in '+str(MODEL))
    with tempfile.TemporaryDirectory(prefix='cutroom-') as folder:
        wav=Path(folder)/'speech.wav'
        timeline.run('ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-ar','16000','-ac','1','-c:a','pcm_s16le','-bitexact',str(wav))
        with wav.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        cache=Path(home)/'Speech'/(digest+'-'+lang+'-2.json');cache.parent.mkdir(exist_ok=True)
        if cache.is_file():
            try:return json.loads(cache.read_text(encoding='utf8'))
            except ValueError:pass
        found=place(recognize(wav,lang,progress),bursts(wav))
        tmp=cache.with_suffix('.tmp');tmp.write_text(json.dumps(found,ensure_ascii=False),encoding='utf8');tmp.replace(cache)
        return found

def show(path,speech=None,count=None):
    """Message blocks for one clip. The request text goes after them."""
    m=timeline.probe(Path(path));shots=frames(path,count)
    note=f"CLIP: {m['seconds']:.2f} seconds, {m.get('displayW') or m['w']} x {m.get('displayH') or m['h']}. {len(shots)} still frames follow in order, each labelled with its time in seconds. Wherever the request says video, clip or film, it means these frames."
    out=[dict(type='text',text=note)]
    for t,jpeg in shots:
        out+=[dict(type='text',text=f'{t:.2f}s'),dict(type='image',source=dict(type='base64',media_type='image/jpeg',data=base64.b64encode(jpeg).decode()))]
    if isinstance(speech,str):out.append(dict(type='text',text='SPEECH: '+speech))
    elif speech is not None:
        out.append(dict(type='text',text='SPEECH, timed on this computer as [start, end, word]. Recognition can mishear words: '+json.dumps([[w['a'],w['b'],w['t']] for w in speech],ensure_ascii=False)))
    return out
