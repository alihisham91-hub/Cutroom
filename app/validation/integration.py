from pathlib import Path
import os
import tempfile,threading,sys,time,json
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1]); sys.path.insert(0,str(Path.cwd()))
import lab,cloud,timeline
with tempfile.TemporaryDirectory() as tmp:
 h=Path(tmp);p=h/'minute.mp4'
 timeline.run('ffmpeg','-v','error','-stream_loop','-1','-i','Studies/2-5/film.mp4','-f','lavfi','-i','anullsrc=r=16000:cl=mono','-vf','scale=270:480','-t','60','-c:v','libx264','-preset','ultrafast','-c:a','aac',str(p))
 x=lab.Lab(h);x.produce('analyze',dict(path=str(p)))
 print(x.db['analysis'],flush=True)
 assert x.db['analysis']['flow']['intervals']>0
 import requests7
 model='claude-opus';x.live_models=[model];x.speech=lambda p:None
 x.quota=dict(five=dict(left=0,reset=time.time()+600))
 try:x.ai(model,'quota test',lab.ROOT/'demo.mkv');raise AssertionError()
 except cloud.QuotaWait:pass
 x.quota=dict(five=dict(left=1,reset=time.time()+600))
 calls=[]
 def fake(home,cache,*args,**named):
    calls.append(cache);lab.save(cache,{'ok':True});return {'ok':True}
 requests7.invoke=fake
 for _ in range(2):assert x.ai(model,'cache test',lab.ROOT/'demo.mkv')['ok']
 assert len(calls)==1
 print('Quota and caching OK')
