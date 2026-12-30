"""Run in the installed Studio folder with Python and ffmpeg. No Claude allowance used."""
from pathlib import Path
import base64,sys,tempfile,threading,unittest.mock as mock,math,os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import director8 as d,timeline

class Engine:
    meter=mock.Mock()
    live_models=['test']
    stop=threading.Event()
    db={}
    calls=[]
    def ai(self,model,prompt,path):
        self.calls.append(self.turn_stage)
        if self.turn_stage=='editor8':return dict(analysis='Arabic test')
        if self.turn_stage=='reference8':return dict(principles='Different subject. Reject.')
        assert timeline.probe(path)['ch']==2
        if 'Review this actual' in prompt:return dict(verdict='revise',notes='0.2s • Check the type contrast where the underlying footage changes brightness.')
        return dict(ideas=[dict(name='Title',layers=[dict(kind='caption',text='قبل ما توقّع',keys=[[0,500,400,100,100,0]]),dict(kind='path',points=[[0,0],[1,2,3,4,5,6]])])])

def test():
    with tempfile.TemporaryDirectory() as tmp:
        e=Engine();e.home=root=Path(tmp);f=root/'testsource.mp4'
        timeline.run('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=180x320:r=30:d=1','-f','lavfi','-i','anullsrc=d=1','-c:v','libx264','-c:a','aac',str(f))
        u='a'*16;args=dict(uid=u,path=str(f),reference=str(f),seconds=1)
        d.run(e,args);d.run(e,args)
        assert e.calls==['editor8','reference8','director8']
        p=d.action(root,dict(op='load'));assert p['w']==1080 and p['h']==1920
        rows=p['ideas'][0]['layers']
        for _ in range(100):
            assert d.layers(rows*100,p)==rows*100
        for change in [dict(x=float('nan')),dict(kind='script'),dict(start=2),dict(color='javascript:')]:
            try:d.layers([dict(rows[0],**change)],p);raise AssertionError()
            except ValueError:pass
        dest=root/'Director8'/u
        res=d.track(dest/'plate.mp4',p,dict(start=0,end=.9,x=540,y=960))
        assert res['keys']
        req=dict(uid=u,index=0,rev=1)
        d.action(root,dict(req,op='save',layers=rows))
        try:d.action(root,dict(req,op='save',layers=rows));raise AssertionError()
        except ValueError:pass
        req.update(rev=2)
        with mock.patch.object(os,'startfile',create=True):
            out=Path(d.action(root,dict(req,op='export'))['path'])
            assert 'توقّع' in (out/'Captions.srt').read_text(encoding='utf-8-sig')
            assert 'addShape' in (out/'Build.jsx').read_text(encoding='utf8')
        d.run(e,dict(req,uid='b'*16,parent=u))
        b='c'*16
        raw=timeline.run('ffmpeg','-v','error','-f','lavfi','-i','color=blue:s=540x960','-frames:v','1','-c:v','png','-f','image2pipe','-')
        for i in range(12):d.action(root,dict(req,op='frame',batch=b,frame=i,image=base64.b64encode(raw).decode()))
        d.run(e,dict(req,batch=b,review=True))
        assert d.action(root,dict(op='load'))['ideas'][0]['review']['verdict']=='revise'
        print('Source, audio, reference, cache, 20000 layer checks, stale write, tracker, Arabic export, animation and review passed')
if __name__=='__main__':test()
