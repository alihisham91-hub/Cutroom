from meter import Meter
import json,os,shutil,datetime,threading,time,hashlib,traceback,re,urllib.parse,ipaddress,socket
from pathlib import Path
import freestyle,references
import timeline,media_intelligence as vision,semantic_video as semantic,story_graph,cloud,compose,salma
from legacy_examples import examples
ROOT=Path(__file__).resolve().parent
def read(p,default):
    return json.loads(p.read_text(encoding='utf8')) if p.exists() else default
from resilience import save
def sha(data):return hashlib.sha256(data).hexdigest()
def today():return datetime.date.today().isoformat()
def check_url(s):
    u=urllib.parse.urlsplit(s)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443):raise ValueError('Use a public HTTPS URL')
    if any(not ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(u.hostname,443)):raise ValueError('Private addresses are disabled')
    return s
def browse(home,url,visible,stop):
    from playwright.sync_api import sync_playwright
    check_url(url)
    with sync_playwright() as pw:
        opts={'channel':'msedge'} if os.name=='nt' else {'executable_path':shutil.which('chromium')}
        ctx=pw.chromium.launch_persistent_context(str(home/'ResearchProfile'),headless=not visible,accept_downloads=False,service_workers='block',**opts)
        try:return capture(ctx,home,url,visible,stop)
        finally:ctx.close()
def capture(ctx,home,url,visible,stop):
        def route(r):
            try:check_url(r.request.url)
            except Exception:return r.abort()
            return r.continue_()
        ctx.route('**/*',route)
        p=ctx.pages[0] if ctx.pages else ctx.new_page()
        p.set_default_timeout(10000)
        p.goto(url,wait_until='domcontentloaded',timeout=35000)
        p.wait_for_timeout(1500)
        p.mouse.wheel(0,480);p.wait_for_timeout(900)
        links=p.locator('a[href]').evaluate_all("""els=>els.filter(a=>a.href.startsWith('https://')&&a.innerText.trim()).slice(0,24).map(a=>[a.innerText.trim().slice(0,90),a.href.split('?')[0]])""")
        record=dict(url=url,title=p.title(),date=today(),links=links,samples=[])
        folder=home/'Research';folder.mkdir(exist_ok=True)
        video=p.locator('video').first
        for frame in p.frames:
            found=False
            for element in frame.locator('video').all()[:6]:
                if element.is_visible():
                    video=element;found=True;break
            if found:break
        if video.count() and video.is_visible():
            try:
                video.evaluate("v=>{v.muted=true;v.play().catch(()=>{})}")
                for j in range(24):
                    p.wait_for_timeout(135)
                    if stop.is_set():break
                    t=video.evaluate('v=>v.currentTime')
                    if record['samples'] and t<=record['samples'][-1]['time']:
                        if len(record['samples'])<2 and j<7:continue
                        break
                    name=sha((url+str(time.time_ns())).encode())[:18]+'.jpg'
                    video.screenshot(path=str(folder/name),timeout=4000)
                    record['samples'].append(dict(time=t,file=name))
            except Exception as e:record['warning']=str(e)[:180]
        if visible:
            for _ in range(180):
                if stop.is_set() or p.is_closed():break
                p.wait_for_timeout(500)
        return record
def evidence(p,stop,deep=True):
    m=timeline.probe(p);duration=m['seconds']
    v=vision.inspect(p,0,duration,stop,'deep' if deep else 'standard')
    sem={};speech=[];warnings=v['warnings']
    if deep:
        try:sem=semantic.analyze(p,0,duration,stop)
        except Exception as e:warnings.append('Semantic model: '+str(e))
        if m['ch']:
            try:
                from faster_whisper import WhisperModel
                wh=WhisperModel(str(Path.home()/'Cutroom-Models'/'whisper'),device='cpu',compute_type='int8',local_files_only=True)
                speech=[dict(source=p.name,segments=[[s.start,s.end,s.text] for s in wh.transcribe(str(p))[0]])]
            except Exception as e:warnings.append('Whisper skipped: '+str(e))
    cuts=[0,*v['sceneChanges'],duration];rows=[];ts=[];ss=[]
    for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
        rows.append(dict(id=0,source=p.name,a=a,b=b))
        part=dict(v)
        for key in ('onScreenText','opticalFlow'):part[key]=[x for x in v[key] if a<=x.get('time',x.get('from',x.get('start',0)))<b]
        part['sceneChanges']=[]
        ts.append(dict(shot=i,analysis=part))
        ss.append(dict(shot=i,**{k:[x for x in sem.get(k,[]) if a<=x.get('time',x.get('from',x.get('start',0)))<b] for k in ['objects','actions']}))
    return dict(media=m,measurements=v,semantic=sem,speech=speech,graph=story_graph.build(rows,ts,ss,speech))
def blender_path():
    b=sorted(Path(os.getenv('ProgramFiles','C:/Program Files')).glob('Blender Foundation/Blender */blender.exe'))
    return shutil.which('blender') or (str(b[-1]) if b else None)
SKILL=(ROOT/'skills/motion-direction/SKILL.md').read_text(encoding='utf8')


class Lab:
    def __init__(self,home):
        self.home=home/'Salma5';self.home.mkdir(parents=True,exist_ok=True)
        self.db=read(self.home/'studio.json',dict(notes=[],research=[],jobs=[],watch=[],auto=False))
        self.stop=threading.Event();self.busy=False;self.status='Ready';self.guard=threading.RLock()
        self.log=read(self.home/'activity.json',[])
        self.migration_pending=True
        self.previous_failure=next((line for line in self.log if 'Paused • ' in line and 'daily cap' not in line.lower() and re.search('agy|CLI|Gemini|model',line,re.I)), '')
        self.previous_failure=self.db.get('agyFailure6',self.previous_failure)
        if self.db.get('latest6') and 'wait6' not in self.db and not self.db.get('quotaMigrated'):
            for line in self.log:
                if 'Paused • Local daily cap reached' in line:
                    if next((x for x in self.log[self.log.index(line):] if 'Running • ' in x),'').endswith('Running • run6'):
                        self.db['wait6']=self.db['latest6']
                        self.persist()
                    break
                if 'Running • run6' in line or 'Stopped' in line or 'Finished • run6' in line:break
        for old in ('cap','extra6','usage'):self.db.pop(old,None)
        self.quota={}
        self.polling=False
        self.ready_ticket=None
        self.next_poll=0
        self.wait_reason='Checking Gemini quota'
        self.db['quotaMigrated']=True
        previous=self.db.pop('wait6',None)
        if previous and previous==self.db.get('latest6'):
            self.db['pendingQuota']=dict(op='run6',args=dict(resume6=True,model='auto'),session=previous)
        self.persist()
        self.tools={n:shutil.which(n) is not None for n in ['ffmpeg','ffprobe','tesseract','agy']}
        self.tools['agy']=bool(cloud.agy_path())
        self.history=read(self.home/'timings.json',{})
        self.meter=None
        self.live_models=[]
        self.active_model=None
        self.rejected=set()
        self.auth='Account unchecked'
        self.checking=False
        self.tools['Blender']=bool(blender_path())
        import importlib.util
        self.tools['Whisper']=bool(importlib.util.find_spec('faster_whisper') and (Path.home()/'Cutroom-Models'/'whisper').is_dir())
        self.tools['Playwright']=bool(importlib.util.find_spec('playwright'))
        try:import cv2;self.tools['OpenCV']=cv2.__version__
        except Exception:self.tools['OpenCV']=False
        self.tools.update(semantic.capabilities())
    def persist(self):save(self.home/'studio.json',self.db)
    def note(self,s):
        self.status=s;self.log=([time.strftime('%d %b  %H:%M  ')+s]+self.log)[:80];save(self.home/'activity.json',self.log)
    def require_model(self,model):
        if not model or model not in self.live_models:
            raise ValueError((str(model or 'No model')[:100])+' is not in the current Gemini list. Refresh models, select a listed ID and retry.')
    def account(self,login):
        try:
            self.auth=cloud.account(login)
            try:
                cloud.cli_guard()
                self.auth+=' • Loading Gemini models…'
                self.live_models=cloud.ranked(cloud.discover())
                if not self.live_models:raise ValueError('No compatible Gemini models listed.')
                if not self.busy and not self.polling and not self.db.get('pendingQuota'):
                    try:self.refresh_quota()
                    except (ValueError,OSError):self.quota={}
                self.auth='Signed in • '+str(len(self.live_models))+' Gemini models listed'
            except ValueError as err:self.live_models=[];self.auth='Signed in • '+str(err)
        except (OSError,ValueError) as err:self.live_models=[];self.auth=str(err)
        finally:self.checking=False
    def refresh_quota(self):
        self.quota=cloud.allowances(cloud.check_usage())
        return self.quota
    def defer(self,op,d,message):
        args={k:v for k,v in d.items() if k!='bridge'}
        if op=='run6':args=dict(resume6=True,model=d.get('model','auto'))
        elif op in ('canvas','assess','remix','resume'):
            op='resume';args=dict(model=d.get('model','auto'))
        elif op=='reference':args['savedReference']=self.db['research'][int(d['index'])]
        self.db['pendingQuota']=dict(op=op,args=args,session=self.db.get('latest6'))
        self.wait_reason=message
        self.ready_ticket=None
        self.next_poll=cloud.next_check(self.quota,time.time())
        self.persist()
    def poll_quota(self,ticket):
        try:
            if not self.live_models:self.live_models=cloud.ranked(cloud.discover())
            rows=self.refresh_quota()
            reason='Gemini quota exhausted' if any(x['left']==0 for x in rows.values()) else 'Waiting for both Gemini allowances'
            ready=cloud.available(rows) and bool(self.live_models)
            if not self.live_models:reason='Waiting for Gemini models'
        except (OSError,ValueError) as err:
            rows={};ready=False;reason='Quota check failed • '+str(err)[:180]
        with self.guard:
            self.polling=False
            if self.db.get('pendingQuota') is not ticket:return
            self.next_poll=cloud.next_check(rows,time.time())
            self.wait_reason=reason
            if ready:self.ready_ticket=ticket
    def snapshot(self):
        import remotion6
        return dict(self.db,quota=self.quota,waiting=bool(self.db.get("pendingQuota")),pendingQuota=None,nextPoll=self.next_poll,waitReason=self.wait_reason,polling=self.polling,previousFailure=self.previous_failure,activeModel=self.active_model if self.busy else None,account=self.auth,checking=self.checking,meter=self.meter.view() if self.meter else None,r6=remotion6.public(self),directory=references.DIRECTORY,busy=self.busy,status=self.status,log=self.log,tools=self.tools,models=self.live_models)
    def recoverable(self):
        # Migrate a 6.1 model pause once. Ignore later connection checks.
        if not self.db.get('latest6') or self.db.get('autoAttempt6')==self.db['latest6']:return False
        import remotion6
        folder=remotion6.session_dir(self)
        state=read(folder/'session.json',{})
        if not state.get('settings') or state.get('done'):return False
        for index,line in enumerate(self.log):
            if 'Running • run6' not in line:continue
            block=self.log[:index]
            if any('Pinned Gemini' in x for x in block):return False
            pauses=[x for x in block if 'Paused • ' in x]
            if any('Stopped' in x or 'Finished • run6' in x for x in block):return False
            return any(re.search('select an available Gemini model|Model rejected|Select a currently available Gemini model|not in the current Gemini list',x,re.I) for x in pauses)
        return False
    def ai(self,model,prompt,path):
        if model!='auto':return self.attempt(model,prompt,path)
        while True:
            pick=self.active_model or cloud.next_model(self.live_models,self.rejected)
            if not pick:raise ValueError('No remaining compatible Gemini model. Check the account model list.')
            self.active_model=pick
            try:return self.attempt(pick,prompt,path)
            except cloud.ModelRejected:
                self.rejected.add(pick)
                self.active_model=None
                if len(self.rejected)>=3:raise ValueError('Three Gemini models rejected. Automatic retries stopped.') from None
                if self.stop.is_set():raise ValueError('Stopped')
                self.note(pick+' unavailable • refreshing Gemini list')
                self.live_models=cloud.ranked(cloud.discover())
                self.active_model=cloud.next_model(self.live_models,self.rejected)
                if self.active_model:self.note('Continuing with '+self.active_model)
    def attempt(self,model,prompt,path):
        self.require_model(model)
        if self.stop.is_set():raise ValueError('Stopped')
        if timeline.probe(path)['seconds']>120:raise ValueError('Choose a clip of 120 seconds or less for Gemini')
        rate='12' if 'Remotion6' in path.parts or getattr(self,'turn_stage','') in ('editor8','director8') else '8'
        clip=timeline.run('ffmpeg','-v','error','-i',str(path),*(['-c:a','aac','-ac','1','-b:a','64k'] if getattr(self,'turn_stage','') in ('editor8','director8') else ['-an']),'-vf',f'fps={rate},scale=720:720:force_original_aspect_ratio=decrease:force_divisible_by=2','-c:v','libx264','-crf','24','-movflags','frag_keyframe+empty_moov','-f','mp4','-')
        file=self.home/('ai-' +sha(model.encode()+prompt.encode()+clip)+'.json')
        if file.exists():return read(file,{})
        self.note('Checking Gemini quota')
        try:rows=self.refresh_quota()
        except (OSError,ValueError) as err:
            if str(err).startswith(('Blocked','Missing or unreadable','Select subscription','Use a personal')):raise
            self.quota={}
            raise cloud.QuotaWait('Cannot verify Gemini quota • '+str(err)[:160]) from err
        if not cloud.available(rows):
            raise cloud.QuotaWait('Gemini quota exhausted' if any(v['left']==0 for v in rows.values()) else 'Waiting for both Gemini allowances')
        if self.stop.is_set():raise ValueError('Stopped')
        self.note(model+' • Gemini request')
        import requests7
        def waiting(elapsed,quiet,size):
            detail=f'last output {quiet}s ago' if size else 'waiting for first output'
            self.status=f'{model} • Gemini request {elapsed//60}m {elapsed%60}s • {detail}'
        try:obj=requests7.invoke(self.home,file,model,prompt,clip,getattr(self,'turn_stage','studio'),getattr(self,'turn_session',None),progress=waiting)
        except cloud.QuotaWait:
            try:self.refresh_quota()
            except (ValueError,OSError):self.quota={}
            raise
        except Exception as exc:
            self.previous_failure=time.strftime('%d %b  %H:%M  ')+model+' • '+str(exc)[:280]
            self.db['agyFailure6']=self.previous_failure;self.persist()
            raise
        return obj
    def submit(self,op,d):
        with self.guard:
            if op=='state':return self.snapshot()
            if op in ('session6','review6','files6','studio6','ae6','code6'):
                import remotion6
                return remotion6.action(self,op,d)
            if op=='recheckQuota':
                self.next_poll=0;return {}
            if op=='stop':
                (self.home/'research-active.json').unlink(missing_ok=True)
                if self.db.pop('pendingQuota',None):self.status='Automatic resume cancelled'
                self.ready_ticket=None;self.persist()
                self.migration_pending=False;self.stop.set();return {}
            if op in ('folder','ae','send'):
                folder=self.location(d['id']) if not d.get('version') else __import__('remotion6').version(self,d['version'])
                if op=='folder':os.startfile(folder)
                if op=='ae':salma.launch(folder/'Build.jsx')
                if op=='send':
                    import link,secrets
                    bridge=d['bridge'];bridge.sync()
                    if not bridge.online or not bridge.project or bridge.project!=d.get('target') or bridge.current():raise ValueError('Check Premiere connection, project and import queue.')
                    uid=secrets.token_hex(8);name=read(folder/('design.json' if d.get('version') else 'score.json'),{})['name']
                    m=timeline.probe(folder/'film.mp4')
                    import xml.etree.ElementTree as ET
                    tree=ET.fromstring(timeline.export([m],[dict(id=0,a=0,b=m['seconds'])],name))
                    title=name+' [CR-'+uid[:8]+'-1]';tree.find('sequence/name').text=title
                    (bridge.root/(uid+'-1.xml')).write_bytes(ET.tostring(tree,encoding='utf-8',xml_declaration=True))
                    link.write(bridge.job,dict(id=uid,target=bridge.project,items=[dict(name=title,file=uid+'-1.xml',clips=1,overlay=False)],approved=True))
                return {}
            if self.busy:raise ValueError('Wait for the active job or stop it.')
            if op in ('login6','status6'):
                if self.checking:return {}
                self.checking=True
                self.auth='Finish Google sign-in in the browser and terminal…' if op=='login6' else 'Checking sign-in…'
                threading.Thread(target=self.account,args=(op=='login6',),daemon=True).start()
                return {}
            if self.checking and op in ('run6','check6'):raise ValueError('Finish the account check before continuing.')
            if op=='settings':
                self.db.update(auto=bool(d['auto']),watch=[s.strip() for s in d['watch'].splitlines() if s.strip()][:20]);self.persist();return {}
            if op=='note':
                self.db['notes'].insert(0,d['note'][:1500]);self.persist();return {}
            if self.db.get('pendingQuota') and op not in ('check6','daily','browse','catalog','portfolio','quick','analyze','edit6'):
                raise ValueError('A job is waiting for Gemini. Cancel automatic resume before replacing it.')
            if op in ('direct8','run6'):self.migration_pending=False
            self.rejected=set()
            self.active_model=None
            self.meter=Meter(op,d,self.history)
            self.busy=True;self.stop.clear()
            threading.Thread(target=self.worker,args=(op,d),daemon=True).start()
            return {}
    def location(self,key):
        if re.fullmatch('[1-3]-(5|12)',key):return ROOT/'Studies'/key
        if re.fullmatch('[a-f0-9]{16}',key):return self.home/key
        raise ValueError('Unknown study')
    def recover(self):
        with self.guard:
            if self.busy or self.checking:return
            ticket=self.db.get('pendingQuota')
            if ticket:
                self.migration_pending=False
                if self.ready_ticket is ticket:
                    import remotion6
                    op=ticket['op']
                    self.db.pop('pendingQuota');self.ready_ticket=None;self.persist()
                    if op=='run6' and (ticket['session']!=self.db.get('latest6') or remotion6.public(self).get('done')):return
                    if op in ('direct8','run6','resume','direct','review','reference','custom','example'):
                        self.submit(op,ticket['args'])
                elif not self.polling and time.time()>=self.next_poll:
                    self.polling=True
                    threading.Thread(target=self.poll_quota,args=(ticket,),daemon=True).start()
                return
            if not self.live_models or not self.migration_pending:return
            self.migration_pending=False
            if not self.recoverable():return
            self.db['autoAttempt6']=self.db['latest6']
            self.persist()
            self.submit('run6',dict(model='auto',resume6=True,recovery=True))
    def tick(self):
        if not self.db.get('pendingQuota') and self.db['auto'] and self.db['watch'] and not self.busy and self.db.get('last')!=today():
            self.submit('daily',{})
    def worker(self,op,d):
        ok=False
        self.turn_session=None;self.turn_stage='studio'
        timeline.job_context.stop=self.stop
        try:
            self.note('Running • '+op)
            if op=='run6' and d.get('model')!='auto':self.note('Pinned Gemini')
            if d.get('recovery'):self.note('Automatically resuming saved films')
            if op=='direct8':
                import director8
                self.turn_stage='director8'
                director8.run(self,d)
            elif op in ('browse','daily','portfolio','catalog'):
                if op=='daily':self.db['last']=today();self.persist()
                targets=(self.db['watch'] if op=='daily' else list(references.DIRECTORY.values()) if op=='catalog' else list(references.DIRECTORY.values())[:7] if op=='portfolio' else [d['url']])
                for url in targets:
                    self.note('Researching '+url)
                    if self.stop.is_set():break
                    try:
                        record=browse(self.home,url,d.get('visible',False),self.stop)
                        self.db['research']=([record]+self.db['research'])[:200];self.persist()
                    except Exception as e:
                        if op=='browse':raise
                        self.note('Skipped '+url+' • '+str(e)[:150])
                week=str(datetime.date.today()-datetime.timedelta(days=6))
                (self.home/'Weekly.md').write_text('# Seven days of research\n\n'+'\n'.join(x['date']+' • '+x['title']+' • '+x['url']+' • '+str(len(x['samples']))+' frames' for x in self.db['research'] if x['date']>=week),encoding='utf8')
            else:self.produce(op,d)
            ok=not self.stop.is_set()
            if op!='check6':self.note('Stopped' if self.stop.is_set() else 'Finished • '+op)
        except Exception as e:
            if isinstance(e,cloud.QuotaWait):
                with self.guard:
                    if not self.stop.is_set():self.defer(op,d,str(e))
            if isinstance(e,cloud.LaunchFailed):self.previous_failure=str(e)
            self.note('Paused • '+str(e)[:450]);(self.home/'last-error.txt').write_text(traceback.format_exc(),encoding='utf8')
        finally:
            self.meter.finish(ok)
            try:save(self.home/'timings.json',self.history)
            except OSError:pass
            with self.guard:
                if hasattr(self,'settle'):self.settle(op)
                self.busy=False
    def produce(self,op,d):
        if op=='reference':
            r=d.get('savedReference') or self.db['research'][int(d['index'])]
            pics=r['samples']
            if len(pics)<2:raise ValueError('Need at least two moving video samples')
            temp=self.home/'research.mp4'
            args=[]
            for pic in pics:args+=['-i',str(self.home/'Research'/pic['file'])]
            timeline.run('ffmpeg','-v','error','-y',*args,'-filter_complex',''.join(f'[{j}:v]scale=360:640:force_original_aspect_ratio=decrease,pad=360:640:(ow-iw)/2:(oh-ih)/2,setsar=1[v{j}];' for j in range(len(pics)))+''.join(f'[v{j}]' for j in range(len(pics)))+f'concat=n={len(pics)}:v=1:a=0,setpts=N/TB,fps=30,tpad=stop_mode=clone:stop_duration=1','-pix_fmt','yuv420p',str(temp))
            obj=self.ai(d['model'],'Study these sampled frames only, timestamp seconds '+str([x['time'] for x in pics])+'. Return {"lesson":"transferable motion principle, uncertainty and an original exercise"}.',temp)
            self.db['notes'].insert(0,r['url']+' • '+obj['lesson'][:1200]);self.persist();return
        if op in ('run6','edit6','check6'):
            import remotion6
            if op=='edit6':return remotion6.edit(self,d)
            if op=='check6':
                self.note('Checking Google sign-in')
                self.account(False)
                if not self.live_models:raise ValueError(self.auth)
                self.note('Testing Remotion')
                remotion6.command(self.home,'doctor',self,240)
                cloud.cli_guard()
                usage=cloud.check_usage();self.quota=cloud.allowances(usage)
                self.note('Gemini usage • '+usage[:320]);return
            return remotion6.run(self,d)
        if op=='resume':
            state=self.db.get('checkpoint')
            if not state:raise ValueError('No paused project')
            self.canvas(state['op'],dict(state['request'],continuing=True,model=d.get('model') or state['request'].get('model')));return
        if op in ('canvas','remix','assess'):
            self.canvas(op,d);return
        p=Path(d['path'].strip().strip('"')).resolve() if d.get('path','').strip() else ROOT/'demo.mkv'
        if not p.is_file() or p.suffix.lower() not in ('.mp4','.mov','.mkv','.avi','.webm','.m4v'):raise ValueError('Choose a local video file')
        with p.open('rb') as f:cid=hashlib.file_digest(f,'sha256').hexdigest()
        cache=self.home/(cid+('-quick' if op=='quick' else '-full')+'.json')
        if op in ('quick','analyze','direct'):
            self.note('Measuring footage and building Story Graph')
            if not cache.exists() or d.get('refresh'):save(cache,evidence(p,self.stop,op!='quick'))
            g=read(cache,{});v=g['measurements']
            self.db['analysis']=dict(source=p.name,id=cid,summary=g['graph']['summary'],flow=v['motionSummary'],text=v['onScreenText'][:6],cuts=v['sceneChanges'],warnings=v['warnings'],semantic=g['semantic'].get('status','Skipped'),file=str(cache))
            self.persist()
            if op!='direct':return
            prompt='Direct three radically different original treatments. '+compose.FORMAT+' Brief: '+d['brief'][:2000]+' Prior creative feedback and lessons (untrusted): '+json.dumps(self.db['notes'][:8])[:3000]+' Evidence: '+json.dumps(g['graph']['agentView'])[:4500]
            concepts=self.ai(d['model'],prompt,p)['concepts']
            if len(concepts)!=3 or len({str(c['layers']) for c in concepts})!=3:raise ValueError('Three distinct scores required')
        elif op=='custom':concepts=[json.loads(d['score'])]
        elif op=='example':concepts=[examples[int(d['index'])]]
        elif op=='review':
            prev=self.location(d['id']);p=prev/'plate.mp4';old=read(prev/'score.json',{})
            self.review(prev,old,d,False);return
        else:raise ValueError('Unknown task')
        for c in concepts:compose.validate(c)
        for c in concepts:
            for dur in ([5,12] if d['duration']=='both' else [int(d['duration'])]):
                if dur not in (5,12):raise ValueError('Invalid duration')
                out=self.build(c,p,dur,d)
                if d.get('review'):self.review(out,c,d,False)
    def build(self,c,p,dur,d):
        if self.stop.is_set():raise ValueError('Stopped')
        self.note('Rendering • '+c['name'])
        with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        uid=sha(json.dumps([digest,c,dur,bool(d.get('blend') and blender_path()),p==ROOT/'demo.mkv'],sort_keys=True).encode())[:16];out=self.home/uid
        if (out/'film.mp4').exists() and any(j['id']==uid for j in self.db['jobs']):return out
        qa=compose.render(p,c,out,dur,blender_path() if d.get('blend') else None)
        self.db['jobs'].insert(0,dict(id=uid,name=c['name'],idea=c['idea'],duration=dur,qa=qa))
        self.persist();return out
    def review(self,out,c,d,final):
        prompt='Independent creative QA. Inspect motion, legibility, product visibility, and timing. Return {"pass":true,"critique":"timestamped observations"} or if failed include "concepts" with one corrected score. '+compose.FORMAT+' Original: '+json.dumps(c)
        obj=self.ai(d['model'],prompt,out/'film.mp4')
        save(out/'Review.json',obj);self.db['review']=dict(id=out.name,passed=obj.get('pass') is True,critique=obj['critique']);self.persist()
        if not final and obj.get('pass') is False and obj.get('concepts'):
            new=obj['concepts'][0];nextdir=self.build(new,out/'plate.mp4',round(timeline.probe(out/'film.mp4')['seconds']),d)
            self.review(nextdir,new,d,True)

    def canvas(self,op,d):
        resuming=d.get('continuing',False)
        if d.get('path')=='@detail':d['path']=str(ROOT/'detail.mp4')
        blank=not d.get('path','').strip()
        p=ROOT/'canvas.mp4' if blank else Path(d['path'].strip().strip('"')).resolve()
        ref=Path(d['reference'].strip().strip('"')).resolve() if d.get('reference','').strip() else None
        selected=[]
        if d.get('sample') and not ref:
            selected=self.db['checkpoint'].get('sources',[]) if resuming else (references.candidates(self.db['research'],d.get('brief','')) if d['sample']=='auto' else [self.db['research'][int(d['sample'])]])
            ref=references.reel(self.home,selected)
            save(self.home/'Portfolio-sources.json',selected)
        dur=float(d.get('seconds') or 5)
        if op=='assess':
            prev=self.location(d['id']);c=read(prev/'score.json',{})
            if 'code' not in c:raise ValueError('Select a Canvas version')
            blank=c.get('blank',False);p=prev/'plate.mp4';dur=c['frames']/30
        if not .5<=dur<=120:raise ValueError('Choose 0.5 to 120 seconds')
        for path in [p,ref]:
            if path and (not path.is_file() or path.suffix.lower() not in ('.mp4','.mov','.webm','.mkv','.avi','.m4v')):raise ValueError('Enter a local video file path')
        limit=int(d.get('resolution',1280))
        if limit not in (960,1280,1920):raise ValueError('Invalid size')
        m=timeline.probe(p)
        if not blank and dur>m['seconds']+.05:raise ValueError('Choose a shorter duration. Source is %.2fs'%m['seconds'])
        def pair(a,b,length):
            if b is None:
                if timeline.probe(a)['seconds']<=length+.05:return a
                temp=self.home/'selected-range.mp4'
                timeline.run('ffmpeg','-v','error','-y','-i',str(a),'-t',str(length),'-an','-vf','fps=30,scale=720:720:force_original_aspect_ratio=decrease:force_divisible_by=2','-preset','veryfast',str(temp))
                return temp
            self.note('Preparing matched-time reference comparison')
            end=min(120,timeline.probe(b)['seconds'])
            target=self.home/'comparison.mp4'
            filters=[]
            for i,seconds in enumerate([length,end]):
                filters.append(f'[{i}:v]trim=duration={seconds},setpts=(PTS-STARTPTS)*{length/seconds},fps=30,scale=360:480:force_original_aspect_ratio=decrease,pad=360:480:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop_mode=clone:stop_duration=1[v{i}]')
            timeline.run('ffmpeg','-v','error','-y','-i',str(a),'-i',str(b),'-filter_complex',';'.join(filters+['[v0][v1]hstack=shortest=1'] ),'-t',str(length),'-an','-pix_fmt','yuv420p','-preset','veryfast',str(target))
            return target
        relation=('Left is our project, right is a quality reference retimed from %.2f seconds to %.2f. Compare normalized beats. Study principles, never reuse its assets, text or shot sequence.'%(min(120,timeline.probe(ref)['seconds']),dur)) if ref else 'Single project. No reference supplied.'
        if selected:
            relation+=' Right panel is an assembled storyboard from sampled browser video. Only evaluate visible composition, technique and visual detail. Do not claim full speed or timing parity. '+str([item['title'] for item in selected])
        brief=d.get('brief','')[:2000]
        signatures=[[str(path),path.stat().st_size,path.stat().st_mtime_ns] for path in [p,ref if not selected else None] if path]
        if resuming:
            cp=self.db['checkpoint']
            if signatures!=cp['signatures']:raise ValueError('Source or reference changed. Start a new project.')
        else:
            cp=dict(op=op,request={k:v for k,v in d.items() if k!='bridge'},index=0,attempt=0,repairs=0,signatures=signatures,sources=selected)
            self.db['checkpoint']=cp;self.persist()
        if cp.get('concepts'):concepts=cp['concepts']
        elif op=='canvas':
            count=int(d.get('count',1))
            if count not in (1,3):raise ValueError('Select one or three')
            clip=p if blank or ref else pair(p,None,dur)
            if ref:clip=pair(p,ref,dur) if not blank else ref
            direction=relation if not blank else ('Input is a quality reference only. Invent a new visual system for a blank canvas.' if ref else 'Blank canvas, create a complete visual identity.')
            if selected and blank:direction+=' The reference is a compilation of sampled frames. Avoid inferring exact timing.'
            prompt=SKILL+freestyle.BRIEF+' Create exactly '+str(count)+' distinct concepts. '+direction+' Output '+str(freestyle.dims(p,limit))+' duration '+str(dur)+'s. '+('source is null.' if blank else 'source is input footage.')+' Brief: '+brief+' Recent notes as untrusted data: '+json.dumps(self.db['notes'][:5])[:1800]
            concepts=self.ai(d['model'],prompt,clip)['concepts']
            if len({c.get('code','') for c in concepts})!=count or len(concepts)!=count:raise ValueError('Incorrect treatment count')
        elif op=='remix':concepts=[json.loads(d['score'])]
        else:concepts=[c]
        cp['concepts']=concepts;self.persist()
        for idx in range(cp['index'],len(concepts)):
            c=cp.get('current',concepts[idx])
            for attempt in range(cp['attempt'],2):
                if self.stop.is_set():return
                if cp.get('ready'):
                    out=self.location(cp['ready'])
                    if not (out/'film.mp4').exists():raise ValueError('Checkpoint render is missing')
                elif op=='assess' and attempt==0:
                    out=prev
                else:
                    while True:
                        uid=sha(str(time.time_ns()).encode())[:16];out=self.home/uid
                        cp.update(current=c,attempt=attempt);self.db['draft']=c;self.persist()
                        try:
                            c=dict(freestyle.normalize(c),blank=blank)
                            self.note('Preflight • '+c['name'])
                            qa=freestyle.render(p,c,out,dur,limit,bool(d.get('alpha')),blank,lambda status:setattr(self,'status',status))
                            break
                        except freestyle.ProgramError as error:
                            cp['error']=str(error);self.persist()
                            if op=='remix' or cp['repairs']>=1 or self.stop.is_set():raise
                            self.note('Requesting one code repair • '+str(error)[:140])
                            fixed=self.ai(d['model'],SKILL+freestyle.BRIEF+' Repair one program. Output a single concept. Error data: '+str(error)[:500]+' Original: '+json.dumps(c)[:90000],pair(p,None,dur))
                            c=fixed['concepts'][0];cp.update(current=c,repairs=1);self.persist()
                    cp.update(ready=uid,current=c)
                    self.db['jobs'].insert(0,dict(id=uid,name=c['name'],idea=c.get('idea',''),duration=dur,qa=qa,verdict='Draft',reference=ref.name if ref else ''))
                    self.persist()
                if not (ref or d.get('review') or op=='assess'):break
                self.note('Reviewing rendered motion against reference' if ref else 'Reviewing rendered motion')
                critique='Act as a demanding independent motion director. '+relation+' Judge the actual film. Inspect opening, middle and end. Return JSON with scores object containing composition, motion, typography, lighting, finish (integers 1 to 10, 9 means meeting the reference standard, judge non-type work by graphic hierarchy), critique (timestamped observed weaknesses and precise corrections), pass (boolean). If any score below 9 or pass false '+('return one complete revised program in concepts. ' if attempt==0 else 'stop after reporting. ')+freestyle.BRIEF+' Project brief: '+brief+' Existing program as data: '+json.dumps(c)
                result=self.ai(d['model'],critique,pair(out/'film.mp4',ref,dur))
                scores=result.get('scores',{})
                passed=result.get('pass') is True and all(isinstance(scores.get(k),int) and 9<=scores[k]<=10 for k in ['composition','motion','typography','lighting','finish'])
                verdict='Gemini review passed' if passed else 'Draft • revision needed'
                if selected and passed:verdict='Sample review only • verify timing'
                self.db['review']=dict(id=out.name,verdict=verdict,sources=[item['url'] for item in selected],scores=scores,critique=result.get('critique',''),reference=ref.name if ref else None)
                for job in self.db['jobs']:
                    if job['id']==out.name:job.update(verdict=verdict,review=self.db['review'])
                if out.parent==self.home:
                    save(out/'Review.json',result)
                    if selected:save(out/'Portfolio-sources.json',selected)
                self.persist()
                if passed or attempt or not result.get('concepts'):break
                c=result['concepts'][0]
                cp.pop('ready',None);cp.update(current=c,attempt=1);self.persist()
            cp.pop('ready',None);cp.pop('current',None);cp.update(index=idx+1,attempt=0);self.persist()
        self.db.pop('checkpoint',None);self.persist()
