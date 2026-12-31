"""Cutroom Studio setup. Adds what is missing and can be run again at any time."""
import hashlib,io,json,os,re,shutil,subprocess,sys,tarfile,time,urllib.request
from pathlib import Path

HERE=Path(__file__).resolve().parent
WIN=os.name=='nt'
MODEL=Path.home()/'Cutroom-Models'/'whisper'
HUB='https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo/resolve/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf/'
SPEECH={'config.json': 'b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e',
        'preprocessor_config.json': '7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711',
        'tokenizer.json': '297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd',
        'vocabulary.json': 'c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1',
        'model.bin': 'e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da'}
NPM=('https://registry.npmjs.org/npm/-/npm-11.21.3.tgz','ee5fc68e724c4bdba38db9d96d9c661d4e736e4be7001ae44d2fbbaa52159514')
PROBE=('https://registry.npmjs.org/@ffprobe-installer/win32-x64/-/win32-x64-5.1.0.tgz','97992b5e3b651c7df625831fd369eecc5ec0e9532ac98921138b1c4fbc8de96e')
warnings=[]

class Stop(Exception):pass

def say(text=''):print(text,flush=True)
def step(n,text):say();say(f'[{n}/8] {text}')

def fetch(url,dest,sha=None,label=''):
    """Resumable download, moved into place only when complete."""
    part=dest.with_name(dest.name+'.part')
    for attempt in range(6):
        try:
            have=part.stat().st_size if part.exists() else 0
            req=urllib.request.Request(url,headers={'User-Agent':'CutroomSetup','Accept-Encoding':'identity',**({'Range':f'bytes={have}-'} if have else {})})
            with urllib.request.urlopen(req,timeout=60) as r:
                if have and r.status!=206:have=0
                total=have+int(r.headers.get('Content-Length') or 0);seen=-1
                with part.open('ab' if have else 'wb') as f:
                    while block:=r.read(1<<20):
                        f.write(block);have+=len(block)
                        pct=int(100*have/total) if total else 0
                        if label and pct!=seen:seen=pct;print(f'\r      {label} {pct}% of {total/1e6:.0f} MB',end='',flush=True)
            if label:say()
            if total and have!=total:raise OSError('connection closed early')
            break
        except OSError as e:
            if getattr(e,'code',0)==416:part.unlink(missing_ok=True)
            elif attempt==5 or getattr(e,'code',0) in (401,403,404):raise Stop(f'Could not download {url.split("/")[2]}: {e}') from None
            time.sleep(2*attempt+1)
    if sha:
        with part.open('rb') as f:got=hashlib.file_digest(f,'sha256').hexdigest()
        if got!=sha:part.unlink();raise Stop('A download arrived damaged: '+dest.name)
    os.replace(part,dest)

def run(args,cwd,env=None,log=None):
    with log.open('ab') as out:
        p=subprocess.run([str(a) for a in args],cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
    return p.returncode

def copy_runtime(dest):
    py=dest/'runtime'/('python.exe')
    if py.is_file() and (dest/'runtime'/'.complete').exists():return py
    shutil.copytree(HERE/'runtime',dest/'runtime',copy_function=shutil.copyfile,dirs_exist_ok=True)
    (dest/'runtime'/'.complete').touch()
    return py

def number(path):
    try:return tuple(map(int,path.read_text('ascii').strip().split('.')))
    except (OSError,ValueError):return ()

def copy_app(dest):
    """An installed copy that is the same or newer keeps its own files."""
    keep=number(dest/'version.txt')>=number(HERE/'app'/'version.txt')
    files=[p for p in (HERE/'app').rglob('*') if p.is_file() and p.name!='version.txt']
    for p in files+[HERE/'app'/'version.txt']:
        target=dest/p.relative_to(HERE/'app')
        if keep and target.exists():continue
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
    for p in (HERE/'extras').rglob('*'):
        target=dest/p.relative_to(HERE/'extras')
        if p.is_file() and not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)

def packages(dest,py,log):
    wanted=HERE/'requirements.txt';mark=dest/'runtime'/'packages.txt'
    if mark.exists() and mark.read_bytes()==wanted.read_bytes():return
    say('      About 250 MB. This is the longest quiet part.')
    args=[py,'-E','-X','utf8','-m','pip','install','--disable-pip-version-check','--no-input','--no-warn-script-location','--only-binary',':all:','--require-hashes','--no-deps','--retries','8','--timeout','60','-r',wanted]
    if run(args,dest,None,log):raise Stop('The Python parts did not install.')
    mark.write_bytes(wanted.read_bytes())

def media(dest,py):
    tools=dest/'tools';tools.mkdir(exist_ok=True)
    if not (tools/'ffmpeg.exe').is_file():
        found=sorted((dest/'runtime/Lib/site-packages/imageio_ffmpeg/binaries').glob('ffmpeg-*.exe'))
        if not found:raise Stop('FFmpeg is missing from the Python parts.')
        shutil.copyfile(found[-1],tools/'ffmpeg.tmp');os.replace(tools/'ffmpeg.tmp',tools/'ffmpeg.exe')
    if not (tools/'ffprobe.exe').is_file():
        tgz=tools/'ffprobe.tgz';fetch(PROBE[0],tgz,PROBE[1],'ffprobe')
        with tarfile.open(tgz) as t:(tools/'ffprobe.tmp').write_bytes(t.extractfile('package/ffprobe.exe').read())
        os.replace(tools/'ffprobe.tmp',tools/'ffprobe.exe');tgz.unlink()

def samples(dest):
    """Plain local clips used when a page is opened without footage."""
    clip=lambda name,src,*a:(dest/name).is_file() or make(dest/name,src,*a)
    def make(out,src,*codec):
        tmp=out.with_name('new-'+out.name)
        p=subprocess.run([str(dest/'tools/ffmpeg.exe'),'-v','error','-y','-f','lavfi','-i',src,'-pix_fmt','yuv420p',*codec,str(tmp)],capture_output=True)
        if p.returncode:raise Stop('FFmpeg could not write a test clip. '+p.stderr.decode(errors='replace')[-200:])
        os.replace(tmp,out)
    clip('canvas.mp4','color=0x101114:s=1280x720:r=30:d=12')
    clip('demo.mkv','gradients=s=1280x720:r=30:d=12:c0=0x0C1F50:c1=0x5DE1FB:speed=0.02')
    clip('detail.mp4','gradients=s=1280x720:r=30:d=12:c0=0x231533:c1=0xFFB65C:speed=0.02')

def modules(dest,log):
    """Motion renderer. Editing and the Explainer work without it."""
    node=dest/'runtime/Lib/site-packages/playwright/driver/node.exe'
    (dest/'node-path.txt').write_text(str(node),encoding='utf8')
    jobs=[(HERE/'locks/root',dest,'@napi-rs/canvas'),(HERE/'locks/remotion',dest/'remotion','@remotion/renderer')]
    todo=[j for j in jobs if not (j[1]/'node_modules'/'.complete').exists()]
    if not todo:return node
    npm=dest/'download';npm.mkdir(exist_ok=True)
    fetch(NPM[0],npm/'npm.tgz',NPM[1])
    with tarfile.open(npm/'npm.tgz') as t:t.extractall(npm/'npm',filter='data')
    env=dict(os.environ,PATH=str(node.parent)+os.pathsep+os.environ['PATH'],npm_config_cache=str(npm/'cache'),npm_config_update_notifier='false')
    for lock,folder,name in todo:
        for f in lock.iterdir():shutil.copyfile(f,folder/f.name)
        args=[node,npm/'npm/package/bin/npm-cli.js','ci','--ignore-scripts','--no-audit','--no-fund','--loglevel','error']
        if run(args,folder,env,log) or not (folder/'node_modules'/name).is_dir():raise Stop('The motion renderer did not install.')
        (folder/'node_modules'/'.complete').touch()
    shutil.rmtree(npm,ignore_errors=True)
    if run([node,'render.cjs',dest,'doctor'],dest/'remotion',env,log):say('      Its browser will download the first time you render.')
    return node

def fonts():
    """Installs the two client fonts for this Windows user, for After Effects."""
    import ctypes,winreg
    folder=Path(os.environ['LOCALAPPDATA'])/'Microsoft'/'Windows'/'Fonts';folder.mkdir(parents=True,exist_ok=True)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows NT\CurrentVersion\Fonts') as key:
        for file,name in (('Jomhuria-Regular.ttf','Jomhuria Regular (TrueType)'),('IBMPlexSansArabic-Bold.ttf','IBM Plex Sans Arabic Bold (TrueType)')):
            target=folder/file
            if target.exists() or (Path(os.environ['SystemRoot'])/'Fonts'/file).exists():continue
            shutil.copyfile(HERE/'client-fonts'/file,target)
            winreg.SetValueEx(key,name,0,winreg.REG_SZ,str(target))
            ctypes.windll.gdi32.AddFontResourceW(str(target))

def speech():
    if (MODEL/'model.bin').is_file() and (MODEL/'config.json').is_file():
        say('      Found the one you already have.');return
    if (MODEL/'model.bin').exists():raise Stop('There is an incomplete speech model in '+str(MODEL)+'. Rename that folder, then run this again.')
    MODEL.mkdir(parents=True,exist_ok=True)
    for name,sha in SPEECH.items():fetch(HUB+name,MODEL/name,sha,'Speech model' if name=='model.bin' else '')

def shortcut(dest):
    script="$s=New-Object -ComObject WScript.Shell;$l=$s.CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'Cutroom Studio.lnk'));$l.TargetPath=$env:CUT_TARGET;$l.WorkingDirectory=$env:CUT_DIR;$l.Save()"
    p=subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',script],env=dict(os.environ,CUT_TARGET=str(dest/'Start Cutroom.cmd'),CUT_DIR=str(dest)),capture_output=True,timeout=60)
    if p.returncode:raise OSError('no shortcut')

def check(dest,py,log):
    code="import sys;sys.path.insert(0,'.');import cv2,numpy,PIL,playwright.sync_api,faster_whisper,timeline,lab,explainer,director8,remotion6;from pathlib import Path;m=timeline.probe(Path('canvas.mp4'));assert m['frames']==360"
    env=dict(os.environ,PATH=str(dest/'tools')+os.pathsep+os.environ['PATH'])
    if run([py,'-E','-B','-X','utf8','-c',code],dest,env,log):raise Stop('Cutroom is installed but its parts did not load.')

def optional(what,fn,*args):
    try:return fn(*args)
    except Exception as e:
        warnings.append(what+' '+str(e));say('      Skipped for now: '+str(e))

def busy(dest):
    """Files cannot be replaced while Cutroom is open."""
    import http.client
    try:
        c=http.client.HTTPConnection('127.0.0.1',47844,timeout=1);c.request('GET','/health');c.getresponse().read();return True
    except OSError:return False
    finally:c.close()

def main():
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else Path(os.environ['LOCALAPPDATA'])/'CutroomStudio'
    say('CUTROOM STUDIO '+(HERE/'app/version.txt').read_text().strip());say('Installing to '+str(dest))
    say('Your footage, projects and settings are not touched. You can close this window and run it again; it continues where it stopped.')
    if busy(dest):raise Stop('Cutroom is open. Close it first, then run this again.')
    dest.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(dest).free<5e9:raise Stop('At least 5 GB of free space is needed on '+dest.anchor)
    log=dest/'setup.log'
    step(1,'Copying Cutroom');py=copy_runtime(dest);copy_app(dest)
    step(2,'Downloading the Python parts');packages(dest,py,log)
    step(3,'Setting up video tools');media(dest,py);samples(dest)
    step(4,'Downloading the motion renderer, about 250 MB')
    optional('The motion renderer is not installed.',modules,dest,log)
    step(5,'Installing the fonts for After Effects');optional('The fonts are not installed.',fonts)
    step(6,'Speech model, about 1.6 GB');optional('The speech model is not installed, so the Explainer cannot transcribe yet.',speech)
    step(7,'Adding a desktop shortcut');optional('There is no desktop shortcut.',shortcut,dest)
    step(8,'Checking that it loads');check(dest,py,log)
    say()
    if warnings:
        say('Cutroom is installed, but not everything is there:');[say(' - '+w) for w in warnings]
        say('Run Install Cutroom again to retry these.')
    else:say('Done. Everything is installed.')
    if not ((Path.home()/'.local/bin/claude.exe').is_file() or shutil.which('claude')):say('Claude Code was not found. Install it from claude.com/claude-code before you sign in.')
    say();say('Open it with the Cutroom Studio shortcut, or: '+str(dest/'Start Cutroom.cmd'))
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Stop as e:say();say('STOPPED: '+str(e));say('Run Install Cutroom again. If it stops at the same place, send a screenshot of this window.');sys.exit(1)
    except KeyboardInterrupt:sys.exit(1)
