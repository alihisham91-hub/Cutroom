"""Cutroom update client. Only the configured repository can supply releases."""
import hashlib,http.client,io,json,os,re,secrets,shutil,socket,subprocess,sys,tempfile,threading,time,zipfile
from pathlib import Path
from urllib.parse import urlsplit
import psutil
ROOT=Path(__file__).resolve().parent
REPO='alihisham91-hub/Cutroom'
API='/repos/'+REPO+'/releases'
ID='com.cutroom.studio.windows'
PANEL=['manifest.json','index.html','panel.js','Launch.cmd']
FILES=['Premiere/'+s for s in PANEL]+[s+'.py' for s in 'app background bootstrap directors ears engines hardware maintenance pacing performance pipeline references reel sound team timeline'.split()]+['graphics.jsx']
LIMIT=8*1024*1024
def number(v):
    if not isinstance(v,str) or not re.fullmatch(r'(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})',v):raise ValueError('Invalid stable version')
    return tuple(map(int,v.split('.')))
def version(root):
    m=json.loads((root/'Premiere/manifest.json').read_bytes())
    if m['id']!=ID:raise ValueError('Unexpected plugin ID')
    number(m['version'])
    return m['version']
def endpoint(root):
    port=int((root/'port.txt').read_text().strip())
    if not 1024<=port<=65535:raise ValueError('Invalid local port')
    return port
def premiere():
    return any((p.info['name'] or '').lower()=='adobe premiere pro.exe' for p in psutil.process_iter(['name']))
def fetch(path,binary=False):
    accept='application/octet-stream' if binary else 'application/vnd.github+json'
    url='https://api.github.com'+path
    for _ in range(4):
        u=urlsplit(url)
        if u.scheme!='https' or not (u.hostname=='api.github.com' or (u.hostname or '').endswith('.githubusercontent.com')) or u.port not in (443,None):
            raise ValueError('Unexpected GitHub redirect')
        c=http.client.HTTPSConnection(u.hostname,timeout=25)
        try:
            c.request('GET',u.path+('?'+u.query if u.query else ''),headers={'User-Agent':'Cutroom-Updater','Accept':accept})
            r=c.getresponse()
            if r.status in (301,302,303,307,308) and binary:
                url=r.getheader('Location','');continue
            if r.status==200:
                body=r.read(LIMIT+1)
                if len(body)>LIMIT:raise ValueError('Release too large')
                return body
            if r.status not in (401,403,404):raise ValueError('GitHub HTTP '+str(r.status))
        finally:c.close()
        raise ValueError('No public stable release available. Check repository access, release publishing and GitHub limits.')
    raise ValueError('Too many redirects')
def latest(root):
    obj=json.loads(fetch(API+'/latest'))
    if obj.get('draft') or obj.get('prerelease'):raise ValueError('Stable releases only')
    tag=obj['tag_name']
    new=tag.removeprefix('v')
    if number(new)<=number(version(root)):return None
    name='Cutroom-'+new+'.zip'
    assets=[a for a in obj['assets'] if a['name']==name and a['state']=='uploaded']
    if len(assets)!=1:raise ValueError('Expected release asset '+name)
    a=assets[0]
    if not re.fullmatch('sha256:[0-9a-f]{64}',a.get('digest') or '') or not 0<a['size']<=LIMIT:raise ValueError('Missing GitHub SHA-256 digest or invalid size')
    return dict(version=new,id=int(a['id']),digest=a['digest'],size=a['size'])
def unpack(body,item):
    if len(body)!=item['size'] or 'sha256:'+hashlib.sha256(body).hexdigest()!=item['digest']:raise ValueError('Release digest mismatch')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        if sorted(z.namelist())!=sorted(FILES) or sum(x.file_size for x in z.infolist())>LIMIT:raise ValueError('Invalid release file list')
        files={f:z.read(f) for f in FILES}
    validate(files,item['version'])
    return files
def validate(files,v):
    m=json.loads(files['Premiere/manifest.json'])
    if ('info.version!=="'+v+'"').encode() not in files['Premiere/panel.js']:raise ValueError('Panel script version mismatch')
    if m['id']!=ID or m['version']!=v or m['main']!='index.html' or m['host']['app']!='premierepro':raise ValueError('Wrong plugin identity or version')
    for f in FILES:
        if not files[f]:raise ValueError('Missing '+f)
        if f.endswith('.py'):compile(files[f],f,'exec')
def log(root,msg):
    with (root/'updates.log').open('a',encoding='utf8') as f:print(time.ctime(),msg,file=f)
def registered():
    base=Path(os.environ.get('CommonProgramW6432') or os.environ['CommonProgramFiles'])/'Adobe/UXP'
    reg=(base/'PluginsInfo/v1/premierepro.json').read_text(encoding='utf-8-sig')
    paths=[p for p in (base/'Plugins/External').glob(ID+'_*') if p.name in reg and re.fullmatch(re.escape(ID)+r'_\d+\.\d+\.\d+',p.name)]
    if len(paths)!=1:raise ValueError('Expected one registered system panel. No changes made.')
    return paths[0],base/'Cutroom-Updates/Apply.ps1'

def digest(b):return hashlib.sha256(b).hexdigest()
def baseline(files):return {k:digest(files[k]) for k in FILES}
def verify_local(root):
    dst,helper=registered()
    if not helper.is_file():raise ValueError('Run the one-time updater setup.')
    before=json.loads((root/'installed-hashes.json').read_bytes())
    changed=[k for k in FILES if not (root/k).is_file() or digest((root/k).read_bytes())!=before.get(k)]
    changed+=['Registered '+k for k in PANEL if not (dst/k).is_file() or digest((dst/k).read_bytes())!=before.get('Premiere/'+k)]
    if changed:raise ValueError('Local edits detected. Update stopped to preserve '+', '.join(changed[:5]))
    if endpoint(root)!=int((dst/'port.txt').read_text()) or (root/'pairing.key').read_text().strip()!=(dst/'session.txt').read_text().strip():
        raise ValueError('Panel pairing mismatch. No changes made.')
    return dst,helper

def approve_panel(helper,sha):
    if not re.fullmatch('[a-f0-9]{64}',sha):raise ValueError('Invalid digest')
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    # Elevate only the fixed, admin-installed panel helper. Do not run the engine as administrator.
    command=r"""$ErrorActionPreference='Stop'
$helper=Join-Path ([Environment]::GetFolderPath('CommonProgramFiles')) 'Adobe\UXP\Cutroom-Updates\Apply.ps1'
$params='-NoProfile -NonInteractive -File "'+$helper+'" -Digest '+$env:CUTROOM_DIGEST
$p=Start-Process -FilePath "$PSHOME\powershell.exe" -ArgumentList $params -Verb RunAs -Wait -PassThru
exit $p.ExitCode"""
    result=subprocess.run([str(ps),'-NoProfile','-NonInteractive','-Command',command],cwd=ps.parent,env=dict(os.environ,CUTROOM_DIGEST=sha),capture_output=True)
    if result.returncode:raise RuntimeError('Panel install declined or failed. Check Windows permission, public GitHub access and script policy.')

def apply_release(root,files,item):
    v=item['version']
    validate(files,v)
    if number(v)<=number(version(root)):raise ValueError('Expected a newer release')
    dst,helper=verify_local(root)
    if premiere():raise ValueError('Premiere reopened')
    if digest((root/'queued-update.zip').read_bytes())!=item['digest'].split(':')[1]:raise ValueError('Staged package changed')
    backup=Path(tempfile.mkdtemp(prefix='backup-update-',dir=root))
    (backup/'Premiere').mkdir()
    names=FILES+['installed-hashes.json']
    payload=dict(files,**{'installed-hashes.json':json.dumps(baseline(files)).encode()})
    for k in names:shutil.copy2(root/k,backup/k)
    log(root,'Local backup '+backup.name)
    with tempfile.TemporaryDirectory(dir=root) as td:
        tmp=Path(td);(tmp/'Premiere').mkdir()
        for k,b in payload.items():(tmp/k).write_bytes(b)
        changed=[]
        try:
            verify_local(root)
            if premiere():raise ValueError('Premiere reopened')
            for k in names:
                os.replace(tmp/k,root/k);changed.append(k)
                if (root/k).read_bytes()!=payload[k]:raise ValueError('Write check failed for '+k)
            approve_panel(helper,item['digest'].split(':')[1])
            verify_local(root)
        except BaseException:
            for k in reversed(changed):shutil.copy2(backup/k,root/k)
            log(root,'Local files restored. Verify registered panel on next launch.')
            raise

class Updates:
    def __init__(self,root=ROOT):
        self.root=root;self.ready=None;self.queued=False;self.installing=False;self.guard=threading.Lock()
    def record(self,msg):
        (self.root/'last-update.txt').write_text(msg,encoding='utf8')
        log(self.root,msg)
    def run(self,op,data,server,state,joblock):
        with self.guard:
            root=self.root
            if op=='info':
                path=root/'last-update.txt'
                return dict(current=version(root),repo=REPO,queued=self.queued,last=path.read_text(encoding='utf8') if path.exists() else '')
            if op=='cancel':
                if self.installing:raise ValueError('Installation is in progress.')
                if not self.queued:raise ValueError('No update is queued.')
                self.queued=False;self.ready=None;(root/'queued-update.zip').unlink(missing_ok=True);self.record('Update cancelled.');return {}
            if self.queued:raise ValueError('Update already queued. Close Premiere or cancel.')
            if op=='check':
                self.ready=None
                self.ready=latest(root)
                return {'version':self.ready['version'] if self.ready else None}
            if op!='queue' or not self.ready or self.ready['version']!=data.get('version'):raise ValueError('Check for updates first.')
            if state['busy'] or not joblock.acquire(False):raise ValueError('Wait for Cutroom to finish processing.')
            try:
                verify_local(root)
                item=self.ready
                body=fetch(API+'/assets/'+str(item['id']),True)
                files=unpack(body,item)
                (root/'queued-update.zip').write_bytes(body)
                self.record('Verified '+item['version']+'. Close Premiere to install.')
                self.queued=True
                threading.Thread(target=self.wait,args=(item,files,server,joblock),daemon=False).start()
                return {'queued':True}
            finally:joblock.release()
    def wait(self,item,files,server,joblock):
        result=None
        try:
            while True:
                time.sleep(2)
                with self.guard:
                    if not self.queued or self.ready is not item:return
                    if premiere() or not joblock.acquire(False):continue
                    self.installing=True
                    break
            try:
                server.shutdown();server.server_close()
                apply_release(self.root,files,item)
                result='Installed and verified Cutroom '+item['version']+'. You can reopen Premiere.'
                self.record(result)
            finally:joblock.release()
        except Exception as e:
            result='Update failed · '+str(e)[:240]
            self.record(result)
        finally:
            with self.guard:
                if self.ready is item:
                    self.installing=False;self.queued=False;self.ready=None
                    (self.root/'queued-update.zip').unlink(missing_ok=True)
            if result and os.name=='nt':
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,result,'Cutroom update',0x10000)
