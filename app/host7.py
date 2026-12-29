"""Own one Salma service across replaceable HTTP front ends. Private JSON pipes only."""
import http.client,json,os,sys,subprocess,threading,time
from service import Service,ROOT
from resilience import event

class Front(Service):
    """Use Service's snapshot and command API without launching another worker."""
    def __init__(self,home,output):
        self.home=home/'Salma5'
        self.guard=threading.RLock()
        self.pending={};self.view={};self.ready=threading.Event()
        self.reason='Connecting to Salma';self.proc=self
        self.received=self.last=time.monotonic();self.restarts=0;self.output=output
        threading.Thread(target=self.listen,daemon=True).start()
    def listen(self):
        try:
            for line in sys.stdin:
                msg=json.loads(line)
                if 'reply' in msg:
                    slot=self.pending.get(msg['reply'])
                    if slot:slot.put(msg)
                    continue
                h=msg['health']
                self.received=time.monotonic();self.last=self.received-h['age'];self.restarts=h['restarts']
                self.reason=msg['reason']
                self.view=dict(msg.get('full',self.view),**msg['tick'])
                if h['ready'] and self.view:self.ready.set()
                else:self.ready.clear()
        finally:os._exit(74)
    def write(self,p,msg):
        with self.guard:
            self.output.write(json.dumps(msg)+'\n');self.output.flush()
    @property
    def allow(self):return False
    @allow.setter
    def allow(self,value):self.write(None,dict(allow=value))
    def shutdown(self):pass

def relay(p,s,key):
    mutex=threading.RLock()
    def send(msg):
        with mutex:
            p.stdin.write((json.dumps(msg)+'\n').encode());p.stdin.flush()
    rev=None
    def snapshot():
        nonlocal rev
        with mutex:
            v=s.view
            msg=dict(health=s.health(),reason=s.reason,tick={})
            if v:
                if rev!=v.get('rev'):
                    msg['full']=v;rev=v['rev']
                else:msg['tick']={k:v.get(k) for k in s.fields}
            send(msg)
    def snapshots():
        try:
            while p.poll() is None:
                snapshot()
                time.sleep(.35)
        except (OSError,ValueError):pass
    def commands():
        try:
            for line in p.stdout:
                if p.poll() is not None:return
                req=json.loads(line)
                if 'allow' in req:s.allow=req['allow'];continue
                try:reply=dict(result=s.submit(req['op'],req['args']))
                except Exception as ex:reply=dict(error=str(ex))
                snapshot()
                send(dict(reply,reply=req["id"]))
        except (OSError,ValueError):pass
    send(dict(key=key,owner=os.getpid()))
    for target in (commands,snapshots):threading.Thread(target=target,daemon=True).start()

def healthy(p,port):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=1)
    try:
        c.request('GET','/health')
        d=json.loads(c.getresponse().read(2048))
        return d.get('front')==p.pid and d.get('pid')==os.getpid() and d.get('pipeAge',99)<5
    except (ValueError,OSError,http.client.HTTPException,AttributeError,TypeError):return False
    finally:c.close()

def run(home,key,mode,entry=ROOT/'main.py',port=47844,service=None,interval=1,grace=10,startup=30):
    import updater7,updates7
    done=threading.Event()
    try:updater7.launcher()
    except OSError:pass
    helper=threading.Thread(target=updater7.follow,args=(key,done),daemon=True)
    helper.start()
    s=service or Service(home)
    p=None;failures=0
    try:
        while True:
            p=subprocess.Popen([sys.executable,'-E','-u','-B','-X','utf8',str(entry),mode,'--front'],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            relay(p,s,key)
            last=time.monotonic();online=False
            while p.poll() is None:
                try:p.wait(interval);break
                except subprocess.TimeoutExpired:pass
                if healthy(p,port):
                    last=time.monotonic();online=True;failures=0
                elif time.monotonic()-last>(grace if online else startup):
                    event(s.home,'front_stalled',front=p.pid)
                    p.kill();p.wait();break
                if not online or time.monotonic()-last>2:
                    try:(home/('host-'+str(os.getpid())+'.alive')).touch()
                    except OSError:pass
            if p.returncode==71:return 71
            # With no HTTP process left there can be no new editor command.
            # Check the actual worker, including the durable queue, before leaving.
            if updates7.read('pending.json') and s.ready.is_set() and not (home/'PremiereLink'/'job.json').exists():
                try:s.submit('freeze7',{})
                except (ValueError,OSError):pass
                else:return 71
            if p.returncode==0:return 0
            event(s.home,'front_restart',front=p.pid,code=p.returncode)
            mode='--restore';failures+=1
            time.sleep(min(.3*failures,4))
    finally:
        if p and p.poll() is None:p.kill();p.wait()
        done.set();helper.join(4)
        s.shutdown()
        try:(home/('host-'+str(os.getpid())+'.alive')).unlink(missing_ok=True)
        except OSError:pass
