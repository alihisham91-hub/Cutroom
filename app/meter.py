import time, statistics, threading

class Meter:
    def __init__(self,op,request,history):
        self.start=time.monotonic()
        self.end=None
        self.lock=threading.RLock()
        self.key=op
        if op=='run6':
            self.key+='|'+str((request.get('shape'),request.get('seconds'),bool(request.get('alpha')),bool(request.get('path')),request.get('model')))
        self.learn=not request.get('resume6') and op!='resume'
        self.history=history
        self.samples=history.get(self.key,[]) if self.learn else []
        self.stage=''
        self.percent=None
        self.frame=None
        self.phase('',None)
    def phase(self,name,percent):
        with self.lock:
            self.stage=name
            self.percent=percent
            self.frame=None
            self.since=time.monotonic()
    def render(self,value):
        with self.lock:
            self.frame=max(0,min(100,value))
    def finish(self,ok):
        with self.lock:
            self.end=time.monotonic()
            if ok:
                self.phase('Complete',100)
                if self.learn and self.end-self.start>=2:
                    self.history[self.key]=(self.samples+[self.end-self.start])[-7:]
    def view(self):
        with self.lock:
            now=self.end or time.monotonic()
            elapsed=now-self.start
            left=statistics.median(self.samples)-elapsed if self.samples else None
            pct=self.percent
            if pct is None and self.samples:pct=min(95,elapsed*100/statistics.median(self.samples))
            renderLeft=None
            if self.frame and 5<=self.frame<100:
                renderLeft=round((now-self.since)*(100-self.frame)/self.frame)
            if self.end:left=renderLeft=None
            return dict(stage=self.stage,elapsed=int(elapsed),percent=pct,frame=self.frame,
                        remaining=round(left) if left and left>1 else None,renderLeft=renderLeft)
