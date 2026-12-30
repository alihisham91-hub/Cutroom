"""Dedicated Salma host. Single writer, durable FIFO and compact status stream."""
import sys,os,threading,json,time,queue,secrets
from pathlib import Path
from resilience import save,event
import lab,requests7

class Worker(lab.Lab):
    def __init__(self,home):
        super().__init__(home)
        self.ledger=self.home/'jobs7.json'
        self.jobs7=lab.read(self.ledger,dict(current=None,queue=[],paused=False))
        self.uncertain=not requests7.recover(self.home)
        if self.migrated and (self.jobs7['current'] or self.jobs7['queue'] or (self.home/'research-active.json').exists()):self.jobs7.update(current=None,paused=True)
        self.frozen=False
        self.retry=None
        active=self.jobs7['current']
        if active:
            if self.db.get('pendingQuota'):self.jobs7['current']=None
            elif not self.uncertain and active.get('tries',0)<2 and not self.jobs7['paused']:
                active['tries']=active.get('tries',0)+1
                self.retry=active
            else:self.jobs7['paused']=True
        elif (self.home/'research-active.json').exists() and not self.jobs7['paused']:
            old=lab.read(self.home/'research-active.json',{})
            if old.get('session')==self.db.get('latest6'):
                self.retry=dict(args=dict(model=old.get('model','auto'),resume6=True))
        if self.uncertain:self.status='Claude reply unconfirmed • choose Resume to review retry'
        elif self.jobs7['paused']:self.status='Paused • resume the saved job or start a new one'
        self.commit()
    def commit(self):save(self.ledger,self.jobs7)
    def attach(self,name):
        with self.guard:
            if self.jobs7['current']:
                self.jobs7['current']['args'].update(resume6=True)
                self.jobs7['current']['session']=name
                self.commit()
    def submit(self,op,d):
        with self.guard:
            if op=='freeze7':
                if self.busy or self.checking or self.retry or self.jobs7['queue'] or self.db.get('pendingQuota'):
                    raise ValueError('Finish active or waiting jobs before installing.')
                self.frozen=True
                return {}
            if self.frozen:raise ValueError('Restarting for an update')
            if op=='enqueue7':
                if d.get('resume6'):raise ValueError('Only new projects can be queued')
                src=d.get('path','').strip().strip('"')
                if src:d['queuedStamp']=Path(src).stat().st_mtime_ns
                self.jobs7['queue'].append(d);self.commit();return {}
            if op=='clear7':
                self.jobs7['queue']=[];self.commit();return {}
            if op=='stop':
                self.retry=None;self.jobs7.update(paused=True,current=None);self.commit()
            if op in ('edit81','direct8','run6','resume','canvas','assess','remix','direct','review','reference','custom','example') and self.uncertain:
                if self.busy:raise ValueError('Wait for the current job.')
                if not d.pop('confirmRetry',False):raise ValueError('Confirm a possible duplicate Claude request before continuing.')
                if not requests7.recover(self.home):
                    (self.home/'turn7.json').replace(self.home/'unconfirmed7.json')
                self.uncertain=False
            if op in ('edit81','direct8','run6'):
                if self.busy or self.checking or self.db.get('pendingQuota'):raise ValueError('Wait for the current job or account check.')
                if d.get('queuedStamp') and Path(d['path'].strip().strip('"')).stat().st_mtime_ns!=d['queuedStamp']:
                    raise ValueError('Queued footage changed. Review the source before submitting again.')
                self.retry=None
                self.jobs7.update(current=dict(op=op,args=d,tries=d.pop('_restores',0)),paused=False)
                self.commit()
            return super().submit(op,d)
    def settle(self,op):
        self.uncertain=(self.home/'turn7.json').exists()
        if op in ('edit81','direct8','run6'):
            self.jobs7.update(current=None,paused=not (self.status.startswith('Finished') or self.db.get('pendingQuota')))
            self.commit()
    def advance(self):
        with self.guard:
            if self.frozen or self.busy or self.checking:return
            if self.uncertain:return
            if self.db.get('pendingQuota'):self.recover();return
            if self.retry:
                entry=self.retry;self.retry=None
                if entry.get('session') and entry['session']!=self.db.get('latest6'):raise ValueError('Saved session changed')
                self.submit(entry.get('op','run6'),dict(entry['args'],_restores=entry.get('tries',1)));return
            if self.jobs7['queue'] and not self.jobs7['paused']:
                job=self.jobs7['queue'].pop(0)
                try:self.submit('run6',job)
                except Exception:
                    self.jobs7['queue'].insert(0,job);self.jobs7['paused']=True;self.commit();raise
                return
            if not self.jobs7['paused']:self.recover();self.tick()

def main(home):
    out=sys.stdout;sys.stdout=sys.stderr
    def emit(**v):out.write(json.dumps(v,allow_nan=False)+'\n');out.flush()
    controls=queue.Queue()
    def receive():
        for line in sys.stdin:controls.put(json.loads(line))
        os._exit(0)
    threading.Thread(target=receive,daemon=True).start()
    w=Worker(home)
    allow=False;stamp=None;rev=0;prefix=secrets.token_hex(5);last=None;changed=time.monotonic()
    while True:
        request=None;response=None
        try:
            try:request=controls.get(timeout=.4)
            except queue.Empty:pass
            if request and 'allow' in request:allow=request['allow']
            elif request:
                response=w.submit(request['op'],request['args'])
            elif allow:w.advance()
        except Exception as ex:
            if request and 'id' in request:emit(reply=request['id'],error=str(ex));request=None
            else:w.status='Paused • '+str(ex)[:170]
        session=w.home/'Remotion6'/w.db.get('latest6','')
        def modified(p):
            try:return p.stat().st_mtime_ns
            except OSError:return 0
        current=(w.busy,w.checking,w.auth,tuple(w.live_models),w.db.get('latest6'),modified(w.home/'studio.json'),modified(session/'session.json'),modified(session/'research-progress.json'),modified(session/'sources.json'),modified(session/'Review.html'),w.previous_failure)
        more={}
        if current!=stamp:
            snap=w.snapshot()
            rev+=1;stamp=current;more['full']=snap
        timer=w.meter.view() if w.meter else None
        progress=(w.status,w.busy,(timer or {}).get('frame'))
        if progress!=last:changed=time.monotonic();last=progress
        if w.busy and time.monotonic()-changed>420:
            event(w.home,'stage_stalled');os._exit(72)
        emit(tick=dict(rev=prefix+str(rev),busy=w.busy,status=w.status,checking=w.checking,account=w.auth,activeModel=w.active_model if w.busy else None,quota=w.quota,waiting=bool(w.db.get('pendingQuota')),nextPoll=w.next_poll,waitReason=w.wait_reason,polling=w.polling,meter=timer,queued=len(w.jobs7['queue']),uncertain=w.uncertain),**more)
        if request and 'id' in request:emit(reply=request['id'],result=response)
if __name__=='__main__':main(Path(sys.argv[1]))
