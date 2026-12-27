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
FILES=['Premiere/'+s for s in PANEL]+[s+'.py' for s in 'app background bootstrap directors ears engines hardware maintenance pacing performance pipeline reel sound team timeline'.split()]+['graphics.jsx']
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
def adobe():
    for key in ('CommonProgramW6432','CommonProgramFiles','CommonProgramFiles(x86)'):
        if os.getenv(key):
            exe=Path(os.environ[key])/'Adobe/Adobe Desktop Common/RemoteComponents/UPI/UnifiedPluginInstallerAgent/UnifiedPluginInstallerAgent.exe'
            if exe.is_file():return exe
    raise RuntimeError('Adobe Unified Plugin Installer Agent missing. Repair Adobe Desktop Common.')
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
        gh=shutil.which('gh')
        if not gh and os.name=='nt':
            loc=Path(os.environ['ProgramFiles'])/'GitHub CLI/gh.exe'
            if loc.is_file():gh=str(loc)
        if gh:
            p=subprocess.run([gh,'api','--hostname','github.com',path,'-H','Accept: '+accept],stdin=subprocess.DEVNULL,capture_output=True,timeout=60,env=dict(os.environ,GH_PROMPT_DISABLED='1',GH_NO_UPDATE_NOTIFIER='1'))
            if not p.returncode and len(p.stdout)<=LIMIT:return p.stdout
        raise ValueError('No accessible stable release. For private repos sign in to GitHub CLI with gh auth login. Check repository access and rate limits.')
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
    if m['id']!=ID or m['version']!=v or m['main']!='index.html' or m['host']['app']!='premierepro':raise ValueError('Wrong plugin identity or version')
    for f in FILES:
        if not files[f]:raise ValueError('Missing '+f)
        if f.endswith('.py'):compile(files[f],f,'exec')
def log(root,msg):
    with (root/'updates.log').open('a',encoding='utf8') as f:print(time.ctime(),msg,file=f)
def install(root,files,v,migrate=False):
    validate(files,v)
    if not migrate and number(v)<=number(version(root)):raise ValueError('Updates must advance the installed version')
    exe=adobe()
    if premiere():raise ValueError('Close Premiere first')
    if migrate:
        with socket.socket() as s:
            for port in range(47832,47864):
                try:s.bind(('127.0.0.1',port));break
                except OSError:continue
            else:raise RuntimeError('No available Cutroom loopback port')
        key=secrets.token_urlsafe(32)
    else:
        port=endpoint(root)
        key=(root/'pairing.key').read_text().strip()
    if not re.fullmatch('[A-Za-z0-9_-]{43}',key):raise ValueError('Invalid Cutroom pairing key')
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)
        (stage/'Premiere').mkdir()
        for f in FILES:(stage/f).write_bytes(files[f])
        (stage/'port.txt').write_text(str(port))
        (stage/'pairing.key').write_text(key,encoding='ascii')
        m=json.loads(files['Premiere/manifest.json'])
        m['requiredPermissions']['network']['domains']=['http://127.0.0.1:'+str(port)]
        with zipfile.ZipFile(stage/'Cutroom.ccx','w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('manifest.json',json.dumps(m))
            for f in PANEL[1:]:z.writestr(f,files['Premiere/'+f])
            z.writestr('session.txt',key);z.writestr('port.txt',str(port))
        names=FILES+['port.txt','pairing.key','Cutroom.ccx']
        backup=Path(tempfile.mkdtemp(prefix='backup-update-',dir=root))
        (backup/'Premiere').mkdir()
        for f in names:
            if (root/f).exists():shutil.copy2(root/f,backup/f)
        log(root,'Backup '+backup.name)
        changed=[]
        try:
            for f in names:
                os.replace(stage/f,root/f);changed.append(f)
            result=subprocess.run([str(exe),'/install',str(root/'Cutroom.ccx')],cwd=exe.parent,capture_output=True,text=True,errors='replace')
            log(root,'UPIA '+str(result.returncode)+' '+(result.stdout+result.stderr)[:1500])
            if result.returncode:raise RuntimeError('Adobe installer returned '+str(result.returncode))
        except BaseException:
            for f in reversed(changed):
                if (backup/f).exists():shutil.copy2(backup/f,root/f)
                else:(root/f).unlink(missing_ok=True)
            log(root,'Restored local files. Verify Adobe registration separately.')
            raise
    log(root,'Installed local files '+v+' on loopback port '+str(port))
    return port

class Updates:
    def __init__(self,root=ROOT):
        self.root=root;self.ready=None;self.queued=False;self.guard=threading.Lock()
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
                self.queued=False;self.ready=None;self.record('Update cancelled.');return {}
            if self.queued:raise ValueError('Update already queued. Close Premiere or cancel.')
            if op=='check':
                self.ready=None
                self.ready=latest(root)
                return {'version':self.ready['version'] if self.ready else None}
            if op!='queue' or not self.ready or self.ready['version']!=data.get('version'):raise ValueError('Check for updates first.')
            if state['busy'] or not joblock.acquire(False):raise ValueError('Wait for Cutroom to finish processing.')
            try:
                adobe()
                item=self.ready
                body=fetch(API+'/assets/'+str(item['id']),True)
                files=unpack(body,item)
                self.record('Verified '+item['version']+'. Close Premiere to install.')
                self.queued=True
                threading.Thread(target=self.wait,args=(item,files,server,joblock),daemon=False).start()
                return {'queued':True}
            finally:joblock.release()
    def wait(self,item,files,server,joblock):
        try:
            while True:
                time.sleep(2)
                with self.guard:
                    if not self.queued or self.ready is not item:return
                    if premiere() or not joblock.acquire(False):continue
                    break
            try:
                server.shutdown();server.server_close()
                install(self.root,files,item['version'])
                self.record('Adobe installer returned success for '+item['version']+'. Verify the panel version.')
            finally:joblock.release()
        except Exception as e:
            self.record('Update failed · '+str(e)[:240])
        finally:
            if self.ready is item:self.queued=False
