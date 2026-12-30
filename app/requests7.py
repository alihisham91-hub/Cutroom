"""One outstanding Claude turn. Keep an interrupted reply until reconciled."""
import json,subprocess,time,os,tempfile
from pathlib import Path
from resilience import save,event
import cloud,timeline
class Uncertain(ValueError):pass

IDLE_LIMIT=15*60
TOTAL_LIMIT=45*60
def wait_for_reply(p,out,start,stop,progress):
    last=start;size=0;notice=start
    while p.poll() is None:
        now=time.monotonic()
        written=os.fstat(out.fileno()).st_size
        if written>size:last=now;size=written
        if stop and stop.is_set():reason='Stopped'
        elif now-last>=IDLE_LIMIT:reason='No answer from Claude for 15 minutes'
        elif now-start>=TOTAL_LIMIT:reason='Claude request exceeded 45 minutes'
        else:
            if progress and now-notice>=10:
                progress(int(now-start),int(now-last),size)
                notice=now
            time.sleep(.2)
            continue
        p.kill();p.wait();return reason
    return ''


def terminal(path):
    if not path.is_file():return None
    last=None
    with path.open('rb') as f:
        for line in f:
            try:obj=json.loads(line)
            except ValueError:continue
            if isinstance(obj,dict) and obj.get('type')=='result':last=obj
    return last if isinstance(last,dict) else None

def finished(result):
    return bool(result) and result.get('subtype')=='success' and not result.get('is_error') and result.get('stop_reason') in (None,'end_turn','stop_sequence')

def limits(path):
    """The plan allowance Claude reported during the last turn."""
    info=None
    if path.is_file():
        with path.open('rb') as f:
            for line in f:
                if b'rate_limit_event' not in line:continue
                try:obj=json.loads(line)
                except ValueError:continue
                if isinstance(obj,dict) and obj.get('type')=='rate_limit_event':info=obj.get('rate_limit_info')
    return info

def recover(home):
    flag=home/'turn7.json'
    if not flag.exists():return True
    info=json.loads(flag.read_text(encoding='utf8'))
    result=terminal(home/'stream7.ndjson')
    if not finished(result):return False
    try:data=cloud.parse(result.get('result'))
    except (TypeError,ValueError):return False
    import re
    if not re.fullmatch(r'ai-[0-9a-f]{64}\.json',info['cache']):return False
    session=info.get('session')
    if session:
        if not re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{6}',session):return False
        stage=info['stage']
        fields={'create':'concepts','repair':'components','revise':'patches'}
        if stage not in fields and not re.fullmatch('critique-[01]-[01]',stage):return False
        if fields.get(stage,'reviews') not in data and not data.get('unsupported'):return False
        save(home/'Remotion6'/session/(stage+'-response.json'),data)
    save(home/info['cache'],data)
    flag.unlink();(home/'stream7.ndjson').unlink(missing_ok=True)
    event(home,'turn_saved',stage=info['stage'])
    return True

def invoke(home,cache,model,prompt,media,stage,session=None,progress=None,quota=None,effort='high'):
    if not recover(home):raise Uncertain('Previous Claude reply unknown. Confirm before retrying.')
    if cache.exists():return json.loads(cache.read_text(encoding='utf8'))
    flag=home/'turn7.json';stream=home/'stream7.ndjson'
    stop=getattr(timeline.job_context,'stop',None)
    with tempfile.TemporaryDirectory(prefix='cutroom-',ignore_cleanup_errors=True) as work:
        guide=Path(work,'guide.txt');guide.write_text(cloud.GUIDE,encoding='utf8')
        args=cloud.command(model,effort,str(guide))
        start=time.monotonic();reason=''
        with tempfile.TemporaryFile() as src,tempfile.TemporaryFile() as err,stream.open('wb') as out:
            src.write(cloud.message([*media,dict(type='text',text=prompt)]));src.seek(0)
            if stop and stop.is_set():raise ValueError('Stopped')
            save(flag,dict(cache=cache.name,model=model,stage=stage,session=session,started=time.time()))
            try:
                p=subprocess.Popen(args,cwd=work,env=cloud.claude_env(),stdin=src,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except OSError:
                flag.unlink(missing_ok=True);raise cloud.LaunchFailed('Claude Code could not start. Run claude update in PowerShell.')
            event(home,'turn_start',worker=p.pid,model=model,stage=stage)
            reason=wait_for_reply(p,out,start,stop,progress)
            out.flush();os.fsync(out.fileno());err.seek(0)
            detail=err.read(8192).decode(errors='replace')
        result=terminal(stream)
        info=limits(stream)
        if quota and info:quota(info)
        event(home,'turn_exit',code=p.returncode,elapsed=round(time.monotonic()-start,2),terminal=bool(result),stage=stage,reason=reason,output_bytes=stream.stat().st_size)
        if recover(home):return json.loads(cache.read_text(encoding='utf8'))
        if finished(result):
            flag.unlink(missing_ok=True)
            cloud.parse(result.get('result'))
            raise ValueError('Incomplete model output for '+stage+'. Check this stage before resuming.')
        if result:detail=str(result.get('result') or result.get('errors') or detail)
        if result and result.get('stop_reason')=='refusal':failure=ValueError('Claude declined this request. Change the brief and try again.')
        elif result and result.get('stop_reason')=='max_tokens':failure=ValueError('The answer was too long. Use a shorter clip.')
        elif info and info.get('status')=='rejected':failure=cloud.QuotaWait('Claude plan limit reached.')
        else:failure=cloud.generation_error(model,detail,p.returncode)
        if result or not reason and not stream.stat().st_size or isinstance(failure,(cloud.QuotaWait,cloud.ModelRejected)) and not reason and p.returncode in (0,1,2):
            flag.unlink(missing_ok=True)
            raise failure
        raise Uncertain((reason or str(failure))+' • No verified reply from Claude. Review before retrying.')
