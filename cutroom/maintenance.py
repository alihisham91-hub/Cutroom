"""Cutroom update client. Only the configured repository can supply releases."""
import hashlib,http.client,io,json,os,re,secrets,shutil,socket,subprocess,sys,tempfile,threading,time,zipfile
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
REPO='alihisham91-hub/Cutroom'
API='/repos/'+REPO+'/releases'
ID='com.cutroom.studio.windows'
PANEL=['manifest.json','index.html','panel.js','Launch.cmd']
FILES=['Premiere/'+s for s in PANEL]+[s+'.py' for s in 'app background bootstrap companion directors ears engines hardware maintenance media_intelligence semantic_video story_graph pacing performance pipeline references reel sound team timeline'.split()]+['graphics.jsx']+['Browser-Companion/'+s for s in ('manifest.json','background.js','content.js','popup.html','popup.js','README.md')]
LIMIT=8*1024*1024
OPTIONAL_FILES={'companion.py','media_intelligence.py','semantic_video.py','story_graph.py','story_graph.py','Browser-Companion/manifest.json','Browser-Companion/background.js','Browser-Companion/content.js','Browser-Companion/popup.html','Browser-Companion/popup.js','Browser-Companion/README.md'}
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
    if __name__=='__main__':
        exe=known_folder(37)/'tasklist.exe'
        out=subprocess.check_output([str(exe),'/FI','IMAGENAME eq Adobe Premiere Pro.exe','/FO','CSV','/NH'],timeout=20)
        return b'adobe premiere pro.exe' in out.lower()
    import psutil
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
def stable():
    obj=json.loads(fetch(API+'/latest'))
    if obj.get('draft') or obj.get('prerelease'):raise ValueError('Stable releases only')
    tag=obj['tag_name']
    new=tag.removeprefix('v')
    number(new)
    name='Cutroom-'+new+'.zip'
    assets=[a for a in obj['assets'] if a['name']==name and a['state']=='uploaded']
    if len(assets)!=1:raise ValueError('Expected release asset '+name)
    a=assets[0]
    if not re.fullmatch('sha256:[0-9a-f]{64}',a.get('digest') or '') or not 0<a['size']<=LIMIT:raise ValueError('Missing GitHub SHA-256 digest or invalid size')
    return dict(version=new,id=int(a['id']),digest=a['digest'],size=a['size'])
def latest(root):
    item=stable()
    return item if number(item['version'])>number(version(root)) else None
def unpack(body,item):
    if len(body)!=item['size'] or 'sha256:'+hashlib.sha256(body).hexdigest()!=item['digest']:raise ValueError('Release digest mismatch')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        if sorted(z.namelist())!=sorted(FILES) or sum(x.file_size for x in z.infolist())>LIMIT:raise ValueError('Invalid release file list')
        files={f:z.read(f) for f in FILES}
    validate(files,item['version'])
    return files
def validate(files,v):
    m=json.loads(files['Premiere/manifest.json'])
    domains=m['requiredPermissions']['network']['domains']
    if not isinstance(domains,list) or 'http://localhost:47832' not in domains or b'localhost' not in files['Premiere/panel.js']:
        raise ValueError('Release lacks the required localhost connection permission.')
    if ('info.version!=="'+v+'"').encode() not in files['Premiere/panel.js']:raise ValueError('Panel script version mismatch')
    if m['id']!=ID or m['version']!=v or m['main']!='index.html' or m['host']['app']!='premierepro':raise ValueError('Wrong plugin identity or version')
    for f in FILES:
        if not files[f]:raise ValueError('Missing '+f)
        if f.endswith('.py'):compile(files[f],f,'exec')
def log(root,msg):
    with (root/'updates.log').open('a',encoding='utf8') as f:print(time.ctime(),msg,file=f)
def registered():
    base=known_folder(43)/'Adobe/UXP'
    safe(base/'PluginsInfo/v1/premierepro.json')
    reg=(base/'PluginsInfo/v1/premierepro.json').read_text(encoding='utf-8-sig')
    paths=[p for p in (base/'Plugins/External').glob(ID+'_*') if p.name in reg and re.fullmatch(re.escape(ID)+r'_\d+\.\d+\.\d+',p.name)]
    if len(paths)!=1:raise ValueError('Expected one registered system panel. No changes made.')
    safe(paths[0]);safe(base/'Cutroom-Updates')
    return paths[0],base/'Cutroom-Updates/Apply.py'

def digest(b):return hashlib.sha256(b).hexdigest()
def baseline(files):return {k:digest(files[k]) for k in FILES}
def matches(path,expected,setup):
    if not path.is_file():return False
    content=path.read_bytes()
    if digest(content)==expected:return True
    # During migration only, recognize a network-only edit to the 2.7.1 manifest.
    if setup and path.name=='manifest.json' and expected=='58822398a75d2e949ca9d39b462277f9387e618a7070616f9c2b3d7bba89c338':
        obj=json.loads(content.decode('utf-8-sig'))
        del obj['requiredPermissions']['network']
        return digest(json.dumps(obj,sort_keys=True).encode())=='663672a0bee0c7c280467c9aa34d4f886f850a8497038710d37d0721d1483cdc'
    return False

def verify_local(root,setup=False):
    dst,helper=registered()
    if not setup:
        safe(helper)
        if not helper.is_file():raise ValueError('Run the Cutroom updater repair once.')
        if not helper.with_name('panel.json').is_file():raise ValueError('Missing protected panel baseline.')
    before=json.loads((root/'installed-hashes.json').read_bytes())
    changed=[k for k in FILES if not matches(root/k,before.get(k),setup) and not (k in OPTIONAL_FILES and k not in before and not (root/k).exists())]
    changed+=['Registered '+k for k in PANEL if not matches(dst/k,before.get('Premiere/'+k),setup)]
    if changed:raise ValueError('Local edits detected. Update stopped to preserve '+', '.join(changed[:5]))
    if endpoint(root)!=47832:raise ValueError('Unexpected engine port. Expected 47832.')
    if endpoint(root)!=int((dst/'port.txt').read_text()) or (root/'pairing.key').read_text().strip()!=(dst/'session.txt').read_text().strip():
        raise ValueError('Panel pairing mismatch. No changes made.')
    if not setup:
        stored=json.loads(helper.with_name('panel.json').read_bytes())
        if any(stored.get(k)!=before.get('Premiere/'+k) for k in PANEL):raise ValueError('Registered panel baseline mismatch.')
    return dst,helper

def safe(path):
    import stat
    for p in [*reversed(path.parents),path]:
        try:s=p.lstat()
        except FileNotFoundError:continue
        if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&1024 or (stat.S_ISREG(s.st_mode) and s.st_nlink!=1):
            raise RuntimeError('Refusing linked path '+str(p))

def write_atomic(path,data):
    safe(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:f.write(data);f.flush();os.fsync(f.fileno())
        except BaseException:
            f.close();tmp.unlink(missing_ok=True);raise
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def panel_install(dst,helper,files,v,setup):
    # The protected baseline is independent of the user-writable engine.
    base=helper.with_name('panel.json')
    safe(base);safe(helper)
    if not setup and Path(__file__).resolve()!=helper.resolve(strict=True):
        raise RuntimeError('Unexpected updater location')
    hashes=json.loads(base.read_bytes())
    targets={dst/n:files['Premiere/'+n] for n in PANEL}
    targets[base]=json.dumps({n:digest(targets[dst/n]) for n in PANEL}).encode()
    # Install this fixed helper once. Later releases only update the panel.
    if setup:
        if digest(files['maintenance.py'])!=digest(Path(__file__).read_bytes()):
            raise RuntimeError('Use the matching maintenance.py from this release.')
        targets[helper]=files['maintenance.py']
    before={}
    for p in targets:
        safe(p)
        before[p]=p.read_bytes() if p.exists() else None
        if p.parent==dst and not matches(p,hashes.get(p.name),setup):
            raise RuntimeError('Registered file changed: '+p.name)
    old=json.loads(before[dst/'manifest.json'])
    if old['id']!=ID or number(old['version'])>number(v) or (not setup and old['version']==v):
        raise ValueError('Unexpected panel ID or version')
    if premiere():raise RuntimeError('Premiere is still open.')
    backup=Path(tempfile.mkdtemp(prefix='panel-backup-',dir=helper.parent))
    for p,b in before.items():
        if b is not None:(backup/p.name).write_bytes(b)
    changed=[]
    try:
        for p,b in targets.items():
            if before[p]==b:continue
            if premiere():raise RuntimeError('Premiere reopened. Close it and retry.')
            if (p.read_bytes() if p.exists() else None)!=before[p]:raise RuntimeError('File changed: '+p.name)
            write_atomic(p,b);changed.append(p)
        for p,b in targets.items():
            if p.read_bytes()!=b:raise RuntimeError('Verification failed: '+p.name)
    except BaseException:
        failed=[]
        for p in reversed(changed):
            try:
                if before[p] is None:p.unlink(missing_ok=True)
                else:write_atomic(p,before[p])
            except OSError:failed.append(p.name)
        if failed:raise RuntimeError('Incomplete rollback for '+', '.join(failed)+' in '+str(backup))
        raise

def protected_update(sha,setup):
    import ctypes
    if not ctypes.windll.shell32.IsUserAnAdmin():raise PermissionError('Windows administrator approval required.')
    if not re.fullmatch('[0-9a-f]{64}',sha):raise ValueError('Invalid release digest.')
    dst,helper=registered()
    root=known_folder(28)/'Cutroom'
    archive=root/'queued-update.zip'
    safe(archive)
    item=stable()
    if item['digest']!='sha256:'+sha:raise ValueError('Latest release changed. Check for updates again.')
    with archive.open('rb') as f:files=unpack(f.read(LIMIT+1),item)
    panel_install(dst,helper,files,item['version'],setup)

def known_folder(csidl):
    import ctypes
    buf=ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None,csidl,None,0,buf)!=0:raise OSError('Windows folder lookup failed')
    return Path(buf.value)

def elevate(exe,args,cwd):
    import ctypes as c
    from ctypes import wintypes as w
    class Info(c.Structure):
        _fields_=[('size',w.DWORD),('mask',w.ULONG),('hwnd',w.HWND),
                  ('verb',w.LPCWSTR),('file',w.LPCWSTR),('params',w.LPCWSTR),('dir',w.LPCWSTR),
                  ('show',c.c_int),('instance',w.HINSTANCE),('idlist',c.c_void_p),('cls',w.LPCWSTR),
                  ('key',w.HKEY),('hotkey',w.DWORD),('icon',w.HANDLE),('process',w.HANDLE)]
    shell=c.WinDLL('shell32',use_last_error=True)
    kernel=c.WinDLL('kernel32',use_last_error=True)
    kernel.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD]
    kernel.GetExitCodeProcess.argtypes=[w.HANDLE,c.POINTER(w.DWORD)]
    kernel.CloseHandle.argtypes=[w.HANDLE]
    info=Info(c.sizeof(Info),0x140,None,'runas',str(exe),subprocess.list2cmdline(args),str(cwd),1)
    ole=c.OleDLL('ole32')
    ole.CoInitializeEx(None,2)
    try:
        if not shell.ShellExecuteExW(c.byref(info)):
            err=c.get_last_error()
            if err==1223:raise RuntimeError('Administrator prompt cancelled. No panel changes.')
            raise c.WinError(err)
        if not info.process:raise RuntimeError('Windows did not return a helper process.')
        try:
            rc=w.DWORD()
            if kernel.WaitForSingleObject(info.process,0xffffffff)!=0 or not kernel.GetExitCodeProcess(info.process,c.byref(rc)):
                raise c.WinError(c.get_last_error())
            return rc.value
        finally:kernel.CloseHandle(info.process)
    finally:ole.CoUninitialize()

def approve_panel(helper,sha,setup=False):
    if not re.fullmatch('[a-f0-9]{64}',sha):raise ValueError('Invalid digest')
    script=Path(__file__).resolve() if setup else helper
    safe(script)
    exe=Path(sys._base_executable).with_name('python.exe')
    if not exe.is_file():raise RuntimeError('Python runtime missing. Repair Python first.')
    args=['-I','-S','-B',str(script),'--install' if setup else '--panel',sha]
    code=elevate(exe,args,helper.parent)
    if code:raise RuntimeError('Panel helper stopped (code '+str(code)+'). See the Windows error dialog.')

def check_runtime(root,names):
    exe=root/'.runtime/Scripts/python.exe'
    if os.name!='nt' or not exe.is_file():return
    probe='import pathlib,sys\nfor name in sys.argv[1:]: pathlib.Path(name).read_bytes()'
    result=subprocess.run([str(exe),'-I','-S','-B','-c',probe,*names],cwd=root,
                          capture_output=True,timeout=30)
    if result.returncode:
        raise RuntimeError('Engine runtime cannot read the update. '+result.stderr.decode(errors='replace')[-350:])

def apply_release(root,files,item,setup=False):
    v=item['version']
    validate(files,v)
    if number(v)<=number(version(root)):raise ValueError('Expected a newer release')
    dst,helper=verify_local(root,setup)
    if premiere():raise ValueError('Premiere reopened')
    if digest((root/'queued-update.zip').read_bytes())!=item['digest'].split(':')[1]:raise ValueError('Staged package changed')
    backup=Path(tempfile.mkdtemp(prefix='backup-update-',dir=root))
    names=FILES+['installed-hashes.json']
    payload=dict(files,**{'installed-hashes.json':json.dumps(baseline(files)).encode()})
    before={}
    for k in names:
        source=root/k
        before[k]=source.read_bytes() if source.is_file() else None
        if before[k] is not None:
            saved=backup/k;saved.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,saved)
    log(root,'Local backup '+backup.name)
    # A rename across directories can retain a private staging DACL on NTFS.
    # Create each replacement beside its destination, including during rollback.
    changed=[]
    try:
        verify_local(root,setup)
        if premiere():raise ValueError('Premiere reopened')
        for k in names:
            target=root/k
            safe(target)
            target.parent.mkdir(parents=True,exist_ok=True)
            write_atomic(target,payload[k])
            changed.append(k)
            if target.read_bytes()!=payload[k]:raise ValueError('Write check failed for '+k)
        check_runtime(root,names)
        approve_panel(helper,item['digest'].split(':')[1],setup)
    except BaseException:
        failed=[]
        for k in reversed(changed):
            try:
                if before[k] is None:(root/k).unlink(missing_ok=True)
                else:write_atomic(root/k,before[k])
            except OSError:failed.append(k)
        if failed:raise RuntimeError('Incomplete rollback: '+', '.join(failed)+' Backup: '+str(backup))
        log(root,'Local files restored. Verify registered panel on next launch.')
        raise

    # A committed panel must keep its matching engine even if a final read fails.
    verify_local(root)

class Updates:
    def __init__(self,root=ROOT):
        self.root=root;self.ready=None;self.queued=False;self.installing=False;self.guard=threading.Lock()
    def record(self,msg):
        (self.root/'last-update.txt').write_text(msg,encoding='utf8')
        log(self.root,msg)
    def run(self,op,data,server,state,joblock):
        with self.guard:
            root=self.root
            if op=='diagnose':
                verify_local(root)
                return dict(version=version(root))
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
                write_atomic(root/'queued-update.zip',body)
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

def migrate():
    root=known_folder(28)/'Cutroom'
    safe(root)
    if not root.is_dir():raise ValueError('Cutroom is missing for this Windows account.')
    if sys.maxsize<=2**32:raise RuntimeError('Use 64-bit Python to repair this installation.')
    if premiere():raise RuntimeError('Save and exit Premiere first.')
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try:sock.bind(('127.0.0.1',endpoint(root)))
        except OSError:raise RuntimeError('Engine still running. Save your work, restart Windows and run this before opening Premiere.')
        dst,helper=verify_local(root,setup=True)
        item=stable()
        v=item['version']
        if number(version(root))>number(v):raise ValueError('Refusing to downgrade.')
        print('Checking Cutroom '+v+' against GitHub Releases...',flush=True)
        body=fetch(API+'/assets/'+str(item['id']),True)
        files=unpack(body,item)
        if files['maintenance.py']!=Path(__file__).read_bytes():raise ValueError('Get the repair package matching the latest release.')
        archive=root/'queued-update.zip'
        if archive.exists():raise RuntimeError('An update is already staged. Check the engine before retrying.')
        write_atomic(archive,body)
        try:
            if version(root)==v:
                if any((root/k).read_bytes()!=b for k,b in files.items()):raise ValueError('Local release differs.')
                approve_panel(helper,digest(body),True)
            else:apply_release(root,files,item,setup=True)
            verify_local(root)
            msg='Verified Cutroom '+v+' and the new updater. Open Premiere.'
            Updates(root).record(msg);print(msg)
        finally:archive.unlink(missing_ok=True)

if __name__=='__main__':
    if os.name!='nt':sys.exit('Windows only')
    if len(sys.argv)==3 and sys.argv[1] in ('--panel','--install'):
        import ctypes
        try:protected_update(sys.argv[2],sys.argv[1]=='--install')
        except Exception as e:
            ctypes.windll.user32.MessageBoxW(None,str(e)[:600],'Cutroom panel update stopped',0x10010)
            sys.exit(1)
    elif sys.argv[1:]==['--repair']:
        try:migrate()
        except Exception as e:sys.exit('Stopped: '+str(e))
    else:sys.exit('Use the Cutroom repair launcher.')
