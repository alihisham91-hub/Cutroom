"""Single-writer mailboxes for Premiere UXP and Studio. No network required."""
import json,secrets,time,math,re,os
from pathlib import Path
import xml.etree.ElementTree as ET

from resilience import save as write
def read(p):
    try:
        if p.stat().st_size>16000000:raise ValueError('Oversize bridge message')
        return json.loads(p.read_text(encoding='utf-8-sig'))
    except (FileNotFoundError,PermissionError,UnicodeError,json.JSONDecodeError):return None
def norm(path):return os.path.normcase(os.path.normpath(path)) if path else ''
class Link:
    def __init__(self,home,state):
        self.root=home/'PremiereLink'
        self.root.mkdir(parents=True,exist_ok=True)
        self.state=state
        self.job=self.root/'job.json'
        self.identity=self.root/'studio.json'
        self.session=secrets.token_hex(12)
        self.project='';self.online=False;self.seen='';self.receipt='';self.auto=False;self.version=''
        self.touch()
    def touch(self):
        write(self.identity,dict(protocol='cutroom-402',session=self.session,at=time.time()))
    def current(self):
        if not self.job.exists():return None
        job=read(self.job)
        if not job:raise ValueError('Unreadable handoff. Inspect PremiereLink/job.json')
        return job
    def sync(self):
        self.touch()
        ping=read(self.root/'premiere.json')
        if ping and ping.get('session')==self.session:
            self.project=ping.get('project','');self.version=ping.get('version','4.0.2');self.auto=bool(ping.get('auto'))
            self.online=abs(time.time()-ping['at'])<16
        else:self.online=False
        if not self.online or norm(self.state.get('timeline',{}).get('target'))!=norm(self.project):
            self.state.pop('timeline',None)
            self.seen=''
        if self.online and ping.get('sync') and ping['sync']!=self.seen:
            data=read(self.root/'ranges.json')
            if data and data.get('id')==ping['sync'] and norm(data['target'])==norm(self.project):
                rows=data['sources']
                if not rows or not all(Path(x['path']).is_absolute() and math.isfinite(x['b']) and 0<=x['a']<x['b'] and math.isfinite(x['start']) for x in rows):
                    raise ValueError('Invalid source ranges. Sync again.')
                rows.sort(key=lambda x:(x['start'],x['track']))
                self.state['timeline']=dict(sources=rows,target=self.project,project=data['project'],skipped=data['skipped'])
                self.state['status']=f"Premiere • {len(rows)} video ranges received, {data['skipped']} skipped"
                self.seen=ping['sync']
        job=self.current()
        if not job:return
        ack=read(self.root/'receipt.json')
        if not ack or ack.get('id')!=job['id'] or norm(ack.get('target'))!=norm(job['target']):return
        if ack.get('attempt')==self.receipt:return
        if ack.get('ok') is True and ack.get('verified')==[i['name'] for i in job['items']]:
            self.state['status']='Premiere verified • '+', '.join(ack['verified'])
            self.job.replace(self.root/('completed-'+job['id']+'.json'))
        else:self.state['status']='Handoff retained • '+str(ack.get('message','Verify Premiere and retry'))[:300]
        self.receipt=ack.get('attempt')
    def enqueue(self,ids,overlay=None,expected=None):
        self.sync()
        if expected and norm(expected)!=norm(self.project):raise ValueError('Premiere project changed')
        if self.current():raise ValueError('Complete the existing import first')
        if not self.online or not self.project:raise ValueError('Connect the bridge and open a saved Premiere project first')
        if self.state.get('sourceTarget') and norm(self.state['sourceTarget'])!=norm(self.project):raise ValueError('Switch back to the original Premiere project')
        uid=secrets.token_hex(8)
        items=[]
        for i in ids:
            reel=self.state['reels'][i]
            name,payload=sequence(reel,i,uid,overlay)
            filename=f'{uid}-{i+1}.xml'
            (self.root/filename).write_bytes(payload)
            items.append(dict(name=name,file=filename,clips=len(reel['rows'])+int(bool(overlay)),overlay=bool(overlay)))
        write(self.job,dict(id=uid,target=self.project,items=items,approved=True))
        self.state['status']='Waiting for automatic import' if self.auto else 'Ready • Import approved reels in Premiere'
    def clear(self):
        job=self.current()
        if job:self.job.replace(self.root/('cancelled-'+job['id']+'.json'))
        self.state['status']='Queue cleared. Any import already started may finish in Premiere.'



def sequence(reel,i,uid,overlay):
    tree=ET.parse(reel['path'])
    title=re.sub(r'[\x00-\x1f\\/:*?"<>|]',' ',reel['title']).strip()[:60] or 'Reel'
    name=f'{title} [CR-{uid[:8]}-{i+1}]'
    tree.find('sequence/name').text=name
    if overlay:
        import timeline
        m=timeline.probe(Path(overlay))
        ox=ET.fromstring(timeline.export([m],[dict(id=0,a=0,b=m['seconds'])],name))
        track=ox.find('sequence/media/video/track')
        for el in track.iter():
            if 'id' in el.attrib:el.set('id','gfx-'+el.get('id'))
        duration=int(tree.findtext('sequence/duration'))
        if abs(int(ox.findtext('sequence/duration'))-duration)>1:raise ValueError('Overlay and edit length differ')
        track.find('clipitem/end').text=str(duration)
        tree.find('sequence/media/video').append(track)
    payload=b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+ET.tostring(tree.getroot(),encoding='utf-8')
    return name,payload
