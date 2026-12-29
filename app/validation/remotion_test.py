"""Offline integration test using moving calibration marks and mock Gemini responses."""
import sys,os,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import remotion6 as r,lab,cloud,timeline
from quality import AXES
def design(i):
 return dict(name='Test '+str(i),params={'color':['red','green','blue'][i]},components=[dict(name='Gauge',jsx='function Gauge({frame,width,height,params}){return <div style={{position:"absolute",top:45,left:frame*5,width:60,height:60,background:params.color}}/>}'.replace('top:45','top:'+str(45+i*110))),dict(name='Count',jsx='function Count({frame}){return <span style={{color:"white"}}>{frame}</span>}')])
def main():
 with tempfile.TemporaryDirectory() as tmp:
    h=Path(tmp);e=lab.Lab(h);e.meter=lab.Meter('run6',{},{});e.account=lambda x:None;e.live_models=['gemini-test']
    def collect(folder,engine,brief):
        bank=[]
        for i in range(4):
            key='fixture'+str(i)
            timeline.run('ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=2','-pix_fmt','yuv420p',str(folder/(key+'.mp4')))
            bank.append(dict(studio='test fixture',project='test',url='',seconds=2,key=key,id='R'+str(i)))
        lab.save(folder/'sources.json',bank)
        return bank
    r.collect=collect;cloud.cli_guard=lambda:None;calls=[]
    def fake(model,prompt,path):
        calls.append(path.name)
        assert timeline.probe(path)['frames']>0
        if 'research observations' in prompt:
            ds=list(map(design,range(3)));ds[0]['components'][0]['jsx']='function Gauge(){return <div>'
            return dict(research={'R'+str(i):'fixture' for i in range(4)},concepts=ds)
        if 'Error:' in prompt:return dict(components=[design(0)['components'][0]])
        if 'Revise failed' in prompt:return dict(patches={str(i+1):dict(components=[design(i)['components'][1]]) for i in range(3)})
        return dict(reviews={'C'+str(i+1):dict(original=False,correction='mock rejection') for i in range(3)})
    e.ai=fake
    r.run(e,dict(model='gemini-test',brief='test only',seconds=2,shape='wide',alpha=False))
    out=e.home/'Remotion6'/e.db['latest6']
    s=lab.read(out/'session.json',{})
    assert s['done'] and len(s['films'])==3 and all(x['status']=='Draft' for x in s['films'])
    assert len(calls)==6 and (out/'Salma-Results.zip').exists()
    r.run(e,dict(resume6=True));assert len(calls)==6
    print('OK',calls)
if __name__=='__main__':main()
