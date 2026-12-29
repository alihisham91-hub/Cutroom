"""On-device tests use a fresh temporary workspace and no Gemini calls."""
import os,sys,tempfile,threading,traceback,time,json,statistics,shutil,http.client,subprocess
from pathlib import Path
from service import Service
from resilience import save
ROOT=Path(__file__).resolve().parent
def main():
    report=[]
    def tell(line):
        print(line,flush=True);report.append(line)
    def check(name,fn):
        try:message=fn();tell('PASS   '+name+'   '+str(message or ''))
        except Exception as e:tell('FAIL   '+name+'   '+type(e).__name__+' '+str(e)[:240])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        h=Path(work)
        def ipc():
            s=Service(h)
            try:
                assert s.ready.wait(35),'Worker startup timeout'
                first=s.proc.pid
                assert s.submit('state',{})['worker']['ready']
                s.proc.kill()
                end=time.monotonic()+40
                while time.monotonic()<end:
                    if s.proc and s.proc.pid!=first and s.ready.is_set():break
                    time.sleep(.2)
                assert s.proc and s.proc.pid!=first and s.ready.is_set(),'No restart'
                events=[json.loads(line) for line in (s.home/'diagnostics.ndjson').read_text().splitlines()]
                contained=any(e.get('job_object') for e in events)
                if os.name=='nt':assert contained,'Windows Job Object unavailable'
                return 'Restarted after forced exit'
            finally:s.shutdown()
        def edge():
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='msedge',headless=True)
                try:
                    for j in range(50):
                        ctx=browser.new_context(service_workers='block')
                        try:
                            page=ctx.new_page();page.set_content('<h1>Cutroom</h1>',timeout=5000)
                            assert page.inner_text('h1')=='Cutroom'
                        finally:ctx.close()
                finally:browser.close()
            return '50 clean local contexts'
        def video():
            import timeline,quality
            file=h/'test.mp4'
            timeline.run('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=2','-pix_fmt','yuv420p',str(file))
            assert quality.inspect(file)['frames']==60 and timeline.probe(file)['frames']==60
            return '60 frames decoded'
        def render():
            import remotion6 as r,lab
            from meter import Meter
            e=lab.Lab(h);e.meter=Meter('run6',{},{});e.live_models=[]
            c=dict(name='Motion check',params={},components=[dict(name='Box',jsx='function Box({frame}){return <div style={{position:"absolute",top:20,left:frame*3,width:30,height:30,background:"red"}}/>}'),dict(name='Index',jsx='function Index({frame}){return <span style={{color:"white"}}>{frame}</span>}')])
            cfg=dict(source='',seconds=2,width=320,height=180,alpha=False)
            d=h/'check';m=r.render(e,c,d,cfg)
            stamp=(d/'film.mp4').stat().st_mtime_ns
            r.render(e,c,d,cfg)
            assert m['frames']==60 and stamp==(d/'film.mp4').stat().st_mtime_ns
            return '60 rendered frames and verified cache'
        def stability():
            import main as servermod
            s=servermod.studio=Service(h)
            server=servermod.ThreadingHTTPServer(('127.0.0.1',0),servermod.Handler)
            servermod.url='http://127.0.0.1:'+str(server.server_port)
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                assert s.ready.wait(35)
                ms=[]
                for j in range(200):
                    t=time.perf_counter()
                    c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    c.request('POST','/salma',json.dumps(dict(key=servermod.token,action='pulse7')))
                    resp=c.getresponse();body=json.loads(resp.read());c.close()
                    assert resp.status==200 and body['worker']['ready']
                    ms.append((time.perf_counter()-t)*1000)
                return '200 polls, p99 %.1f ms'%statistics.quantiles(ms,n=100)[98]
            finally:server.shutdown();server.server_close();s.shutdown()
        for name,fn in [('Worker',ipc),('HTTP',stability),('FFmpeg and OpenCV',video),('Edge',edge),('Remotion',render)]:
            print('Checking '+name+'…',flush=True);check(name,fn)
    path=ROOT/'Cutroom-7-Check.txt'
    path.write_text('\n'.join(report),encoding='utf8')
    print('Results saved to',path)
    return int(any(x.startswith('FAIL') for x in report))
if __name__=='__main__':sys.exit(main())
