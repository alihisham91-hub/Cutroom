"""One isolated Edge process per batch, new context per URL."""
import os,sys,shutil,json,subprocess,time,threading
from pathlib import Path
from resilience import contain,terminate,event

class Batch:
    def __init__(self,cache):
        self.cache=cache;self.proc=None;self.count=0
    def close(self):
        if self.proc is None:return
        p=self.proc;self.proc=None
        try:
            p.stdin.close();p.wait(timeout=2)
        except (OSError,subprocess.TimeoutExpired):pass
        terminate(p,self.release)
    def fetch(self,idx,folder,engine,label,timeout=45):
        if self.count>=7 or (self.proc and self.proc.poll() is not None):self.close()
        if self.proc is None:
            with (self.cache/'scan.log').open('ab') as log:
                self.proc=subprocess.Popen([sys.executable,'-E','-B','-X','utf8',str(Path(__file__).resolve())],stdin=subprocess.PIPE,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),start_new_session=os.name!='nt')
            self.release=contain(self.proc);self.count=0
            event(self.cache,'browser_start',worker=self.proc.pid,contained=bool(self.release))
        self.count+=1;start=time.monotonic()
        file=folder/'capture.json'
        try:
            self.proc.stdin.write((json.dumps([idx,str(folder)])+'\n').encode());self.proc.stdin.flush()
            while not file.exists():
                if engine.stop.wait(.15):raise ValueError('Stopped')
                elapsed=time.monotonic()-start
                if self.proc.poll() is not None:raise ValueError('Edge worker closed')
                if elapsed>=timeout:raise ValueError('Edge scan timeout')
                engine.status=f'{label} · browsing {int(elapsed)}s'
            data=json.loads(file.read_text(encoding='utf8'))
        except Exception:
            self.close();raise
        if 'error' in data:raise ValueError(data['error'])

def run():
    from playwright.sync_api import sync_playwright
    import lab,quality
    with sync_playwright() as pw:
        opts={'channel':'msedge'} if os.name=='nt' else {'executable_path':shutil.which('chromium')}
        browser=None
        for line in sys.stdin:
            idx,path=json.loads(line);folder=Path(path)
            try:
                url=lab.check_url(quality.PROJECTS[idx][3])
                if not browser or not browser.is_connected():browser=pw.chromium.launch(headless=True,**opts)
                ctx=browser.new_context(accept_downloads=False,service_workers='block')
                try:record=lab.capture(ctx,folder,url,False,threading.Event())
                finally:ctx.close()
            except Exception as exc:record={'error':(str(exc) or type(exc).__name__).splitlines()[0][:150]}
            lab.save(folder/'capture.json',record)
        if browser and browser.is_connected():browser.close()
if __name__=='__main__':run()
