"""GitHub release channel. Never executes an archive or writes to user data."""
import hashlib,io,json,os,re,secrets,shutil,tempfile,threading,time,urllib.request,zipfile
from pathlib import Path
from resilience import save
ROOT=Path(__file__).resolve().parent
REPO='alihisham91-hub/Cutroom'
BRANCH='studio-8'
BASE='studio7-win64-v1'
STORE=ROOT/'.cutroom-update'
LIMIT=8*1024*1024

def version(s):
    if not isinstance(s,str) or not re.fullmatch(r'[78]\.\d{1,5}\.\d{1,5}',s):raise ValueError('Incompatible version')
    return tuple(map(int,s.split('.')))

def installed():
    return (ROOT/'version.txt').read_text('ascii').strip()

def digest(raw):return hashlib.sha256(raw).hexdigest()

def path(name):
    if not re.fullmatch(r'(?:(?:programs|bridge|validation|remotion)/)?[A-Za-z][A-Za-z0-9_-]{0,70}\.(?:py|js|jsx|cjs|css|html)|version\.txt|bridge/manifest\.json',name):
        raise ValueError('Unsupported update path')
    dest=ROOT/name
    if dest.resolve()!=dest or dest.is_reserved():raise ValueError('Unsafe update path')
    return dest

def get(url,limit):
    req=urllib.request.Request(url,headers={'User-Agent':'CutroomStudio7','Cache-Control':'no-cache'})
    with urllib.request.urlopen(req,timeout=15) as r:
        if r.geturl()!=url:raise ValueError('Unexpected GitHub redirect')
        raw=r.read(limit+1)
    if len(raw)>limit:raise ValueError('Download exceeds the supported size')
    return raw

def validate(obj):
    if obj.get('base')!=BASE:raise ValueError('This release needs a new full installation.')
    version(obj['version'])
    files=obj['files']
    if not 4<=len(files)<=150 or not {'version.txt','main.py','index.html','lab.js'}.issubset(files):raise ValueError('Incomplete release')
    if len({k.lower() for k in files})!=len(files):raise ValueError('Duplicate update path')
    for name,h in files.items():
        path(name)
        if not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('Invalid checksum')
    return obj

def latest():
    ref=json.loads(get(f'https://api.github.com/repos/{REPO}/git/ref/heads/{BRANCH}',64000))
    sha=ref['object']['sha']
    if not re.fullmatch('[a-f0-9]{40}',sha):raise ValueError('Invalid revision')
    manifest=validate(json.loads(get(f'https://raw.githubusercontent.com/{REPO}/{sha}/release.json',128000)))
    return sha,manifest

def verify(data,m):
    validate(m)
    if set(data)!=set(m['files']) or sum(map(len,data.values()))>LIMIT:raise ValueError('Incomplete download')
    for name,raw in data.items():
        if digest(raw)!=m['files'][name]:raise ValueError('Checksum mismatch for '+name)
        if name.endswith('.py'):compile(raw,name,'exec')
    if data['version.txt'].decode().strip()!=m['version']:raise ValueError('Version mismatch')

def unpack(raw,m):
    validate(m)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        files={}
        for item in archive.infolist():
            parts=item.filename.split('/',2)
            if len(parts)!=3 or parts[1]!='app' or item.is_dir():continue
            name=parts[2];path(name)
            if name in files or name not in m['files'] or item.file_size>1000000 or (item.external_attr>>16)&0o170000==0o120000:raise ValueError('Unexpected archive entry')
            files[name]=archive.read(item)
            if sum(map(len,files.values()))>LIMIT:raise ValueError('Update too large')
    verify(files,m)
    return files

def write(dest,raw):
    dest.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(dir=dest.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        for i in range(7):
            try:os.replace(temp,dest);break
            except PermissionError:
                if i==6:raise
                time.sleep(.03*2**i)
    finally:Path(temp).unlink(missing_ok=True)

def read(name,default=None):
    file=STORE/name
    return json.loads(file.read_bytes()) if file.exists() else default

def stage(files,m):
    verify(files,m)
    STORE.mkdir(exist_ok=True)
    if STORE.resolve()!=STORE:raise ValueError('Unsafe update directory')
    temp=Path(tempfile.mkdtemp(dir=STORE))
    for name,raw in files.items():write(temp/name,raw)
    save(STORE/'pending.json',dict(folder=temp.name,manifest=m))

def restore():
    state=read('applying.json')
    if not state:return
    for name,h in state['files'].items():
        dest=path(name)
        if h is None:dest.unlink(missing_ok=True)
        else:
            data=(STORE/'previous'/name).read_bytes()
            if digest(data)!=h:raise ValueError('Backup integrity check failed')
            write(dest,data)
    (STORE/'applying.json').unlink()
    save(STORE/'result.json',{'message':'Restored '+installed()+' after an interrupted or unsuccessful update.'})

def apply():
    plan=read('pending.json')
    if not plan:return False
    (STORE/'pending.json').unlink()
    folder=STORE/plan['folder']
    if folder.resolve().parent!=STORE or not folder.name.startswith('tmp'):raise ValueError('Unexpected staging location')
    m=validate(plan['manifest'])
    if version(m['version'])<=version(installed()):raise ValueError('Stale release')
    files={name:(folder/name).read_bytes() for name in m['files']}
    verify(files,m)
    backup={}
    try:
        for name,raw in files.items():
            dest=path(name)
            if dest.exists():
                old=dest.read_bytes()
                if old==raw:continue
                write(STORE/'previous'/name,old);backup[name]=digest(old)
            else:backup[name]=None
        save(STORE/'applying.json',dict(version=installed(),files=backup))
        for name in backup:write(path(name),files[name])
        verify({n:path(n).read_bytes() for n in files},m)
        return True
    except Exception:
        restore();raise
    finally:shutil.rmtree(folder,ignore_errors=True)

def finish():
    if read('applying.json'):
        save(STORE/'result.json',dict(message='Updated to '+installed()))
        (STORE/'applying.json').unlink()

class Channel:
    def __init__(self):
        self.mutex=threading.RLock();self.info=None;self.phase='idle';self.message=read('result.json',{}).get('message','');self.stopping=False
    def view(self):
        with self.mutex:
            sha,m=self.info or ('',{})
            return dict(current=installed(),phase=self.phase,message=self.message,revision=sha,latest=m.get('version'),notes=m.get('notes',''),channel=BRANCH)
    def launch(self,op,sha,ready):
        with self.mutex:
            if self.phase in ('checking','downloading','restarting'):return self.view()
            if op=='install' and (not self.info or self.info[0]!=sha or version(self.info[1]['version'])<=version(installed())):raise ValueError('Check for an update first.')
            self.phase='checking' if op=='check' else 'downloading'
            self.message=''
            threading.Thread(target=self.run,args=(op,ready),daemon=True).start()
            return self.view()
    def run(self,op,ready):
        try:
            if op=='check':
                info=latest()
                with self.mutex:self.info=info;self.phase='checked'
            else:
                sha,m=self.info
                data=unpack(get(f'https://codeload.github.com/{REPO}/zip/{sha}',LIMIT),m)
                stage(data,m)
                ready()
        except Exception as exc:
            if op=='install':(STORE/'pending.json').unlink(missing_ok=True)
            with self.mutex:
                self.phase='error';self.message=('GitHub check failed · ' if op=='check' else 'Update failed · ')+str(exc)[:240]
