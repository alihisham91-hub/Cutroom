"""Own a single local UI session across service restarts."""
import json,subprocess,sys,time,secrets,http.client,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
HOME=ROOT.parent/'Projects' if (ROOT/'portable').exists() else Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Cutroom4'

import updates7
def alive(pid,port,trial=False):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
    try:
        conn.request('GET','/health')
        r=conn.getresponse()
        data=json.loads(r.read(2048))
        if trial and (not isinstance(data,dict) or not data.get('worker',{}).get('ready') or data.get('version')!=updates7.installed()):return False
        return r.status==200 and (data.get('pid') if isinstance(data,dict) else data)==pid
    except (ValueError,OSError,http.client.HTTPException):return False
    finally:conn.close()

def host_responding(beat):
    try:return time.time()-beat.stat().st_mtime<8
    except OSError:return False

def supervise(entry,port=47844,interval=2,grace=20,delay=2):
    key=secrets.token_hex(24)
    trial=False;refresh=False
    failures=[]
    HOME.mkdir(exist_ok=True,parents=True)
    while True:
        mode='--restore' if failures or refresh else '--start'
        proc=subprocess.Popen([sys.executable,'-E','-B','-X','utf8',str(entry),mode],cwd=ROOT,stdin=subprocess.PIPE)
        try:
            proc.stdin.write((key+'\n').encode());proc.stdin.close()
            last=time.monotonic()
            while proc.poll() is None:
                try:proc.wait(interval);break
                except subprocess.TimeoutExpired:pass
                beat=HOME/('host-'+str(proc.pid)+'.alive')
                if alive(proc.pid,port,trial):
                    last=time.monotonic()
                    if trial:updates7.finish();trial=False
                elif not trial and host_responding(beat):
                    last=time.monotonic()
                elif time.monotonic()-last>(45 if trial else grace) and proc.poll() is None:
                    proc.terminate();proc.wait();break
        except KeyboardInterrupt:
            if proc.poll() is None:proc.terminate()
            return 0
        if trial:
            updates7.restore();trial=False;refresh=True
            continue
        if proc.returncode==71 and updates7.read('pending.json'):
            refresh=True
            try:trial=updates7.apply()
            except Exception as ex:
                print('Update failed',ex,flush=True)
                if updates7.read('applying.json'):raise
                updates7.save(updates7.STORE/'result.json',dict(message='Update failed. Kept previous version. '+str(ex)[:120]))
            continue
        if proc.returncode==0:return 0
        now=time.monotonic()
        failures=[t for t in failures if now-t<300]+[now]
        with (HOME/'server-recovery.log').open('a',encoding='utf8') as log:
            print(time.strftime('%Y-%m-%d %H:%M:%S'),'server exit',proc.returncode,'in last 5 min',len(failures),file=log)
        if len(failures)>4:
            print('Cutroom repeatedly stopped. Check server-recovery.log and server-error.log in',HOME)
            return 1
        print('Restoring Cutroom connection…',flush=True)
        time.sleep(delay*len(failures))
if __name__=='__main__':
    HOME.mkdir(exist_ok=True,parents=True)
    if os.name=='nt':
        import msvcrt
        gate=(HOME/'supervisor7.lock').open('a+b')
        gate.seek(0)
        try:msvcrt.locking(gate.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            (HOME/'reopen').touch();sys.exit(0)
    updates7.restore()
    sys.exit(supervise(ROOT/'main.py'))
