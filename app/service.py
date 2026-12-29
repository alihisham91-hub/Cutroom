"""Salma process proxy. HTTP reads only immutable, last-known snapshots."""
import os,sys,subprocess,threading,time,json,queue,secrets
from pathlib import Path
from resilience import contain,terminate,event
ROOT=Path(__file__).resolve().parent
class Service:
    fields='rev busy status meter activeModel checking account quota waiting nextPoll waitReason polling queued uncertain'.split()
    def __init__(self,home,entry=ROOT/'salma_worker.py',timeout=30):
        self.home=home/'Salma5';self.home.mkdir(parents=True,exist_ok=True)
        self.guard=threading.RLock()
        self.timeout=timeout;self.entry=entry
        self.proc=None;self.pending={};self.view={};self.last=time.monotonic()
        self.closed=threading.Event();self.ready=threading.Event()
        self.allow=False;self.restarts=0;self.reason='Starting Salma'
        self.thread=threading.Thread(target=self.watch,daemon=True);self.thread.start()
    @property
    def db(self):return self.view
    @property
    def busy(self):return self.view.get('busy',False) or not self.ready.is_set()
    def location(self,key):
        import lab
        return lab.Lab.location(self,key)
    def health(self):
        return dict(ready=self.ready.is_set(),age=round(time.monotonic()-self.last,2),restarts=self.restarts)
    def receive(self,p):
        for line in p.stdout:
            if self.proc is not p:return
            try:msg=json.loads(line)
            except (ValueError,UnicodeError):continue
            if 'tick' in msg:
                self.last=time.monotonic()
                self.view=dict(msg.get('full',self.view),**msg['tick'])
                self.ready.set()
            elif 'reply' in msg:
                slot=self.pending.get(msg['reply'])
                if slot:slot.put(msg)
    def watch(self):
        failures=[]
        while not self.closed.is_set():
            p=None;close=None
            try:
                with (self.home/'worker.log').open('ab') as log:
                    p=subprocess.Popen([sys.executable,'-E','-u','-B','-X','utf8',str(self.entry),str(self.home.parent)],cwd=self.entry.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),start_new_session=os.name!='nt')
                    close=contain(p)
                    self.last=time.monotonic();self.proc=p
                    event(self.home,'worker_start',worker=p.pid,job_object=bool(close))
                    threading.Thread(target=self.receive,args=(p,),daemon=True).start()
                    permission=None
                    while not self.closed.wait(.2) and p.poll() is None:
                        if self.last+self.timeout<time.monotonic():
                            event(self.home,'worker_timeout');break
                        if permission!=self.allow:
                            permission=self.allow
                            self.write(p,dict(allow=permission))
            except Exception as exc:event(self.home,'service_fault',error=type(exc).__name__)
            finally:
                self.proc=None;self.ready.clear()
                if p:
                    terminate(p,close);p.stdin.close();p.stdout.close()
                    event(self.home,'worker_exit',code=p.returncode)
                for slot in list(self.pending.values()):slot.put(dict(error='Worker restarted. Check the saved job before retrying.'))
            if self.closed.is_set():return
            self.restarts+=1
            now=time.monotonic();failures=[t for t in failures if now-t<180]+[now]
            self.reason='Reconnecting to Salma'
            if len(failures)>=4:
                self.reason='Worker repeatedly stopped. Check Salma5/worker.log. Retrying in 60 seconds.'
                self.closed.wait(60);failures=[]
            else:self.closed.wait(.7)
    def write(self,p,msg):
        with self.guard:
            p.stdin.write((json.dumps(msg)+'\n').encode());p.stdin.flush()
    def submit(self,op,d):
        if op in ('state','pulse7'):
            if not self.view and not self.ready.wait(3):return dict(busy=True,checking=True,status=self.reason,models=[],jobs=[],research=[],log=[],notes=[],tools={},r6={},account=self.reason,worker=self.health(),rev='starting')
            v=self.view
            common=dict(worker=self.health())
            if not self.ready.is_set():common.update(status=self.reason,busy=True,meter=None)
            if op=='state':return dict(v,**common)
            keys=self.fields
            return dict({k:v.get(k) for k in keys},**common)
        if not self.ready.is_set():raise ValueError(self.reason)
        if op in ('send','folder','ae','session6','review6','files6','studio6','ae6','code6'):
            import lab
            return lab.Lab.submit(self,op,d)
        p=self.proc;key=secrets.token_hex(8);slot=queue.Queue()
        self.pending[key]=slot
        try:
            self.write(p,dict(id=key,op=op,args={k:v for k,v in d.items() if k!='bridge'}))
            try:msg=slot.get(timeout=10)
            except queue.Empty:raise ValueError('No worker acknowledgement. Check status before retrying.')
            if msg.get('error'):raise ValueError(msg['error'])
            return msg.get('result',{})
        finally:self.pending.pop(key,None)
    def shutdown(self):
        self.closed.set();self.thread.join(8)
