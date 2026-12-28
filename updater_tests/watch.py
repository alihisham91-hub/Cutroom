import tempfile,threading,json,sys,io,zipfile,time
from pathlib import Path
from unittest.mock import patch
import app,engines,references as r,team,pipeline,timeline
class Local:
 mode='local';name='test';raw=4;review=10
 def ask(self,p,v=None):
  if v:
   assert engines.frames(v,8,128)[0]
   return {'observation':'cool frame'}
  return {role:'Hold steady' for role in team.ROLES}
with tempfile.TemporaryDirectory() as td:
 root=Path(td);r.DB=root/'db.json'
 p=root/'video.mp4'
 app.run('ffmpeg','-v','error','-f','lavfi','-i','color=red:d=2:s=180x320:r=25','-f','lavfi','-i','color=blue:d=6:s=180x320:r=25','-f','lavfi','-i','anullsrc=d=8','-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[v]','-map','[v]','-map','2:a','-c:v','libx264',str(p))
 state={'media':[app.probe(p)]};stop=threading.Event()
 r.trends(dict(topic='vertical reel',provider='links',posts='https://www.instagram.com/reel/demo/'),state,stop)
 post=state['social']['items'][0]
 r.learn_many(dict(matches=[dict(id=post['id'],path=str(p))],paths=[str(p)],rights=True),state,Local(),app.proxy,stop)
 print(state['status'],state['referenceErrors'])
 x=r.read()[post['profile']]
 print(x['stats'])
 assert len(x['samples'])==3 and len(x['roles'])==8 and x['stats']['changesInFirst3']==1
 assert x['links'][0]['source']=='Instagram'
 d=dict(brief='test',references=[post['profile']],referenceApproval=True,permission=True,key=Local(),model='test',target=5,name='test')
 r.attach(d);assert 'instagram.com' not in d['brief']
 def ask(key,model,text,video=None):
  if 'RAW MEETING' in text:return dict(shot=0,view='view')
  if 'DIRECTION PROPOSAL' in text:return dict(direction='steady')
  if 'DIRECTION VOTE' in text:return dict(approve=True,reason='okay')
  if 'ASSEMBLE V1' in text:return dict(edit=[dict(shot=0)],reason='quiet')
  return {}
 pipeline.pipeline(d,state,ask,app.proxy,stop,lambda *a:[dict(id=0,a=0,b=4,label='A')])
 b=state['production'];assert b['partial'] and len(b['tools'])==8 and b['samples']
 assert 'Unreviewed-V1.xml' in zipfile.ZipFile(io.BytesIO(app.handoff(state))).namelist()
 print('8 toolkits, real video decode, timed windows, association, recoverable V1 and handoff passed')
 timeline.job_context.stop=stop
 threading.Timer(.1,stop.set).start()
 try:timeline.tool([sys.executable,'-c','import time;time.sleep(10)'])
 except ValueError as e:assert 'Stopped' in str(e)
 else:raise AssertionError()
