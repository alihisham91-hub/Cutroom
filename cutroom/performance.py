"""Local scheduling for the single Cutroom worker. Metrics never enter prompts."""
import ctypes,os,re,time,threading,shutil,sys,gc,hashlib,json,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
mode='auto'
current='background'
held=None
listener=None
last_speech='Off'
notice=''
hits={'shots':0,'speech':0,'audio':0}
_lock=threading.Lock()
_sample={}
_when=-10
def idle():
    if os.name!='nt':return 0
    class Last(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('tick',ctypes.c_uint32)]
    t=Last(ctypes.sizeof(Last),0)
    if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(t)):
        return ((ctypes.windll.kernel32.GetTickCount()-t.tick)&0xffffffff)//1000
    return 0

def sample():
    import psutil
    global _when,_sample
    with _lock:
        if time.monotonic()-_when<2:return _sample.copy()
        from hardware import read
        mem=psutil.virtual_memory()
        v=dict(cpu=psutil.cpu_percent(.12),ram=round(mem.total/2**30,1),available=round(mem.available/2**30,1),
               gpu=None,total=None,free=None,idle=idle())
        try:
            line=read('nvidia-smi','--query-gpu=memory.total,memory.free,utilization.gpu','--format=csv,noheader,nounits').splitlines()[0]
            total,free,usage=line.split(',')
            v.update(total=round(float(total)/1024,2),free=round(float(free)/1024,2))
            v['gpu']=float(usage)
        except (ValueError,IndexError):pass
        _sample=v;_when=time.monotonic()
        return v.copy()

def select(request,v):
    if request in ('quality','background'):return request
    return 'quality' if (v['idle']>=90 and v['cpu']<55 and v['available']>=10
        and (v['free'] or 0)>=10 and (v['gpu'] or 0)<60) else 'background'

def threads():
    return min(os.cpu_count() or 1,18 if current=='quality' else 8)

def status(request):
    v=sample()
    profile=select(request,v)
    return dict(v,next=profile,active=current,threads=threads(),vision=held,speech=last_speech,
                audio=getattr(listener,'device',None),cache=hits.copy(),warning=notice)

def begin(request,force=None):
    global mode,current,notice,last_speech
    mode=request if request in ('auto','background','quality') else 'auto'
    current=force or select(mode,sample())
    if force is None:
        hits.update(shots=0,speech=0,audio=0)
        notice='';last_speech='Off'
    if os.name=='nt':
        import psutil
        try:psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if current=='background' else psutil.NORMAL_PRIORITY_CLASS)
        except psutil.Error:pass

def release():
    global held,notice
    if not held:return
    from engines import ollama
    model=held
    ollama('generate',{'model':model,'keep_alive':0,'stream':False})
    for _ in range(24):
        if not any(model in (r.get('name'),r.get('model')) for r in ollama('ps')['models']):
            held=None
            return
        time.sleep(.25)
    notice='Waiting for Ollama to release '+model
    raise ValueError(notice)

def drop_audio():
    global listener
    if listener is not None:
        t=listener.t
        listener.model=None
        listener=None
        gc.collect()
        if t.cuda.is_available():t.cuda.empty_cache()

def claim(model):
    global held
    drop_audio()
    if held and model!=held:release()
    held=model

def finish():
    global notice
    try:
        drop_audio()
        release()
    except Exception as e:notice='GPU cleanup incomplete · '+str(e)[:140]

def audio_start():
    release()
    drop_audio()
    if mode=='auto':begin('auto',select(mode,sample()))

def speech_config():
    folder=ROOT/'models'
    cuda=ROOT/'cuda'/'whisper-cli.exe'
    gpu=current=='quality' and cuda.is_file() and (folder/'ggml-large-v3.bin').exists()
    kinds=['large-v3','medium','small','base'] if gpu else ['medium','small','base','large-v3']
    name=next((k for k in kinds if (folder/f'ggml-{k}.bin').is_file()),None)
    if not name:raise ValueError('Install Whisper models or supply an SRT sidecar.')
    return name,gpu

def fingerprint(path):
    path=Path(path)
    s=path.stat()
    return (str(path.resolve()),s.st_size,s.st_mtime_ns,s.st_ctime_ns)

PRESET={'large-v3':'large.v3'}
def word_rows(raw):
    """Whisper token JSON -> [word, start, end, aligned]. A token can hold half a character, so decode per word."""
    out=[]
    for seg in json.loads(raw.lstrip(b'\xef\xbb\xbf').decode('latin-1'))['transcription']:
        first=True
        for t in seg.get('tokens',[]):
            text=t['text']
            if text.startswith('[_') or not text:continue
            aligned=t.get('t_dtw',-1)>=0
            a,b=t['offsets']['from']/1000,(t['t_dtw']/100 if aligned else t['offsets']['to']/1000)
            if first or text.startswith(' '):out.append([text,a,b,aligned])
            else:
                w=out[-1];w[0]+=text;w[2]=max(w[2],b);w[3]=w[3] and aligned
            first=False
    rows=[[w.encode('latin-1').decode('utf8','replace').strip(),a,b,ok] for w,a,b,ok in out]
    return [r for r in rows if re.search(r'\w',r[0])]

def word_run(command,target,preset,seconds):
    """Ask for aligned word times. Older whisper-cli builds lack these options and exit without a file."""
    from timeline import tool
    error=''
    for extra in (['-dtw',preset,'-nfa'],['-dtw',preset],[]):
        target.unlink(missing_ok=True)
        p=tool([*command,'-ojf',*extra],timeout=300+12*seconds)
        if p.returncode==0 and target.is_file():return word_rows(target.read_bytes())
        error=p.stderr.decode(errors='replace')[-300:]
    raise ValueError('Whisper word timing failed. '+error)

def transcribe(path,lang,identity=None,words=False):
    global last_speech,notice,_when
    from timeline import run
    if mode=='auto' and not held:begin(mode,select(mode,sample()))
    name,gpu=speech_config()
    base=ROOT/'models'
    if gpu:
        release()
        _when=-10
        gpu=(sample()['free'] or 0)>=7
        if not gpu:
            name='medium' if (base/'ggml-medium.bin').exists() else 'base'
            notice='Low VRAM · Whisper on CPU'
    def recognize(name,gpu):
        global last_speech
        model=base/f'ggml-{name}.bin'
        last_speech=name+(' CUDA' if gpu else ' CPU')
        cache=Path.home()/'.cutroom-selects'/'speech'
        cache.mkdir(parents=True,exist_ok=True)
        key=repr(('whisper-words-v1' if words else 'whisper-v2',identity or fingerprint(path),lang,fingerprint(model),gpu))
        target=cache/(hashlib.sha256(key.encode()).hexdigest()+'.json')
        if target.exists():
            try:
                rows=json.loads(target.read_text(encoding='utf8'))
                if isinstance(rows,list):
                    hits['speech']+=1
                    return rows
            except (OSError,ValueError):pass
        exe=str(ROOT/'cuda'/'whisper-cli.exe') if gpu else shutil.which('whisper-cli')
        if not exe:raise ValueError('Install Whisper or supply an SRT sidecar.')
        with tempfile.TemporaryDirectory() as tmp:
            wav=Path(tmp,'speech.wav');out=Path(tmp,'words')
            run('ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-ar','16000','-ac','1','-c:a','pcm_s16le',str(wav))
            language_args=[] if lang in ('','auto') else ['-l',lang]
            command=[exe,*([] if gpu else ['-ng']),'-t',str(threads()),'-m',str(model),*language_args,'-f',str(wav),'-of',str(out)]
            if words:rows=word_run(command,out.with_suffix('.json'),PRESET.get(name,name),wav.stat().st_size/32000)
            else:
                run(*command,'-oj')
                found=json.loads(out.with_suffix('.json').read_text(encoding='utf-8-sig'))['transcription']
                rows=[[x['offsets']['from']/1000,x['offsets']['to']/1000,x['text']] for x in found if x['text'].strip()]
        tmp=target.with_suffix('.tmp')
        tmp.write_text(json.dumps(rows),encoding='utf8');tmp.replace(target)
        return rows
    try:return recognize(name,gpu)
    except (ValueError,OSError) as e:
        if not gpu:raise
        notice='Whisper CUDA failed · CPU fallback'
        return recognize('medium' if (base/'ggml-medium.bin').exists() else 'base',False)
