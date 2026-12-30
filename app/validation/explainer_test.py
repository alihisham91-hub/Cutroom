"""Claude transport and Explainer with a mock Claude and mock speech model. No Claude allowance used."""
import json,re,sys,tempfile,threading,time,types,os
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cloud,eyes,explainer as x,requests7,timeline
from meter import Meter

def denied(f,text='',kind=ValueError):
    try:f()
    except kind as e:
        assert text in str(e),str(e);return
    raise AssertionError('expected rejection: '+text)

FAKE='''import json,sys
msg=json.loads(sys.stdin.readline());kind=sys.argv[1]
assert msg["message"]["content"][-1]["type"]=="text"
def say(**v):print(json.dumps(v),flush=True)
limit=dict(status="rejected" if kind=="limit" else "allowed",resetsAt=%d,rateLimitType="five_hour",isUsingOverage=kind=="paid",unifiedWindows=dict(five_hour=dict(utilization=1.0 if kind=="limit" else .25,resetsAt=%d),seven_day=dict(utilization=.4,resetsAt=%d)))
if kind=="old":sys.stderr.write("error: unknown option");sys.exit(1)
if kind=="cut":say(type="system");sys.exit(0)
say(type="rate_limit_event",rate_limit_info=limit)
if kind=="limit":say(type="result",subtype="success",is_error=True,result="You have hit your limit");sys.exit(1)
if kind=="refuse":say(type="result",subtype="success",is_error=False,stop_reason="refusal",result="");sys.exit(0)
say(type="result",subtype="success",is_error=False,stop_reason="end_turn",result='```json\\n{"ok":1}\\n```')
'''

def transport(home):
    later=int(time.time())+900
    script=home/'fake.py';script.write_text(FAKE%(later,later,later),encoding='utf8')
    def ask(kind):
        seen=[];cache=home/('ai-'+format(abs(hash(kind))%16**8,'064x')+'.json')
        with patch.object(cloud,'command',lambda *a:[sys.executable,str(script),kind]):
            try:return requests7.invoke(home,cache,'claude-opus','hello',[],'edit81',quota=seen.append),seen
            finally:ask.quota=cloud.allowances(seen[-1]) if seen else {}
    reply,_=ask('good');assert reply=={'ok':1}
    assert ask.quota['five']['left']==75 and ask.quota['week']['left']==60 and cloud.available(ask.quota,time.time())
    denied(lambda:ask('limit'),'limit reached',cloud.QuotaWait)
    assert not cloud.available(ask.quota,time.time()) and cloud.next_check(ask.quota,time.time())>later and cloud.available(ask.quota,later+1)
    ask('paid');assert not cloud.available(ask.quota,time.time())   # paid overage stops the next request
    denied(lambda:ask('old'),'claude update');denied(lambda:ask('refuse'),'declined')
    assert not (home/'turn7.json').exists()
    denied(lambda:ask('cut'),'Review before retrying',requests7.Uncertain)
    assert (home/'turn7.json').exists();denied(lambda:ask('again'),'unknown',requests7.Uncertain)
    (home/'turn7.json').unlink()
    with patch.dict(os.environ,dict(ANTHROPIC_API_KEY='x',ANTHROPIC_AUTH_TOKEN='x',CLAUDE_CODE_USE_BEDROCK='1',CLAUDE_CODE_OAUTH_TOKEN='plan')):
        env=cloud.claude_env();assert 'ANTHROPIC_API_KEY' not in env and 'ANTHROPIC_AUTH_TOKEN' not in env and 'CLAUDE_CODE_USE_BEDROCK' not in env and env['CLAUDE_CODE_OAUTH_TOKEN']=='plan'
    def status(**v):
        with patch.object(cloud,'cli_guard',lambda:'claude'),patch.object(cloud,'tool',lambda *a,**k:types.SimpleNamespace(stdout=json.dumps(v).encode())):return cloud.account()
    assert status(loggedIn=True,authMethod='claude.ai',subscriptionType='max')=='Signed in to Claude Max'
    denied(lambda:status(loggedIn=True,authMethod='api_key'),'bills');denied(lambda:status(loggedIn=False),'Not signed in')

SPEECH=[('المادة',.5),('186',1),('هنتكلم',1.5),('عنها',2),('النهاردة',3.1),('استنى',5),('تاني',5.5),('محكمة',7),('النقد',7.5),('بتحكم',8.2),('في',8.8),('الدعوى',9.2),('ولأول',11),('مرة',11.5),('شكرا',14)]

class Engine:
    live_models=['claude-opus']
    def __init__(self,home,replies):
        self.home=home;self.replies=replies;self.asked=[];self.stop=threading.Event();self.meter=Meter('edit81',{},{});self.log=[]
    def note(self,s):self.log.append(s)
    def ai(self,model,prompt,path,media=None):
        self.asked.append(prompt);assert sum(b['type']=='image' for b in media)>=8
        r=self.replies.pop(0)
        if isinstance(r,Exception):raise r
        return r

def explainer(home):
    clip=home/'Talk 1.mp4'
    timeline.run('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=270x480:r=30000/1001:d=16','-f','lavfi','-i','sine=d=16','-shortest','-c:v','libx264','-preset','ultrafast','-c:a','aac',str(clip))
    shots=eyes.frames(clip,10);assert 8<=len(shots)<=11 and shots[0][0]==0 and all(b[0]>a[0] for a,b in zip(shots,shots[1:]))
    words=[dict(t=t,a=a,b=a+.4) for t,a in SPEECH]
    c=dict(name='Client A',fixes='النقد=النقض',look={})
    good=dict(until=4,items=[dict(type='head',text='محكمة النقض',line=3,say='محكمة النقض'),dict(type='slip',text='تحكم في الدعوى',small='',icon='scales',line=3,say='بتحكم في الدعوى'),dict(type='stamp',text='لأول مرة',line=4,say='ولأول مرة')])
    lost=dict(until=0,items=[dict(type='line',text='x',line=0,say='كلام مش موجود خالص')])
    first=dict(drop=[2,5],trim=True,fixes=[dict(line=0,text='نص مختلف تماما عن الكلام')],graphics=[good,lost],summary='s',doubts=['line 3'])
    up=lambda g:dict(g,until=g['until']+1,items=[dict(i,line=i['line']+1) for i in g['items']])   # Claude counts from 1
    good,lost=up(good),up(lost);first=dict(first,drop=[3,6],fixes=[dict(first['fixes'][0],line=1)],graphics=[good,lost])
    args=lambda batch,**k:dict(dict(batch=batch,paths=str(clip),client=c,target='',brief='',cuts=True,tighten=False),**k)
    f=Fraction(30000,1001)
    with patch.object(eyes,'words',lambda *a:[dict(w) for w in words]):
        e=Engine(home,[first,dict(first,fixes=[],graphics=[good])]);x.run(e,args('a'*12))
        assert len(e.asked)==2 and 'Fix for line 1 ' in e.asked[1] and 'Graphic 2' in e.asked[1]   # one correction round
        uid='a'*12+'0000';p=x.action(home,dict(op='load',uid=uid))
        texts=[l['text'] for l in p['lines']];assert texts==['المادة 186 هنتكلم عنها','النهاردة','استنى تاني','محكمة النقض بتحكم في الدعوى','ولأول مرة','شكرا'],texts
        assert [l['keep'] for l in p['lines']]==[True,True,False,True,True,False] and len(p['graphics'])==1 and not p['dropped'] and p['notes']==['line 3']
        out=home/'Explainer'/uid/p['result']['folder'];seq=ET.parse(out/'Cut.xml').getroot().find('sequence')
        spans=[[int(k.findtext(n)) for n in ('start','end','in','out')] for k in seq.findall('media/video/track/clipitem')]
        assert len(spans)==2 and spans[0][0]==0 and spans[1][0]==spans[0][1]
        for s,b,i,o in spans:
            assert b-s==o-i
            for edge in (i/f,o/f):assert not any(w['a']<edge<w['b'] for w in words)
        data=json.loads(re.search(r'var DATA = (.*);\n',(out/'Graphics.jsx').read_text()).group(1));g=data['graphics'][0]
        at=lambda t:next(float((s+t*f-i)/f) for s,b,i,o in spans if i<=t*f<=o)
        for item,t in zip(g['items'],(7,8.2,11)):assert abs(g['start']+item['at']+x.LEAD-at(t))<.01
        assert 'محكمة النقض' in (out/'Captions.srt').read_text(encoding='utf-8-sig')
        e.replies=[];x.run(e,args('a'*12));assert len(e.asked)==2   # finished clips are not sent again
        # Unusable graphics are left out after the correction, and the edit still finishes
        e=Engine(home,[first,first]);x.run(e,args('b'*12));p=x.action(home,dict(op='load',uid='b'*12+'0000'));assert len(p['graphics'])==1 and p['dropped']
        # Cutting switched off keeps every frame
        e=Engine(home,[dict(first,fixes=[],graphics=[good])]);x.run(e,args('c'*12,cuts=False));p=x.action(home,dict(op='load',uid='c'*12+'0000'))
        assert p['result']['clips']==1 and abs(p['result']['seconds']-p['media']['seconds'])<.05
        # A limit mid-batch pauses, and resuming only does the rest
        two=str(clip)+'\n"'+str(clip)+'"';ok=dict(first,fixes=[],graphics=[good]);e=Engine(home,[ok,cloud.QuotaWait('limit')])
        denied(lambda:x.run(e,args('d'*12,paths=two)),'limit',cloud.QuotaWait)
        e.replies=[ok];x.run(e,args('d'*12,paths=two));assert len(e.asked)==3
        # One bad path does not stop the others
        e=Engine(home,[ok]);x.run(e,args('e'*12,paths=str(home/'none.mp4')+'\n'+str(clip)));assert any('Skipped' in s for s in e.log)
        denied(lambda:x.run(e,args('f'*12,paths='')),'1 to 12');denied(lambda:x.run(e,args('../../../aaaa')),'Invalid')
    p=x.action(home,dict(op='load',uid=uid));edit=dict(op='build',uid=uid,rev=p['rev'],lines=[dict(keep=True,text=t) for t in texts],graphics=p['graphics'],trim=False,name='A/b: "c"')
    q=x.action(home,edit);assert q['result']['clips']==1 and q['rev']==p['rev']+1
    denied(lambda:x.action(home,edit),'another window');denied(lambda:x.action(home,dict(op='load',uid='../x')),'Invalid project')
    away=json.loads(json.dumps(p['graphics']));away[0]['items'][0]['line']=2;cut=[dict(keep=i!=2,text=t) for i,t in enumerate(texts)]
    denied(lambda:x.action(home,dict(edit,rev=q['rev'],lines=cut,graphics=away)),'a line you cut')
    with patch.object(Path,'home',return_value=home):
        x.action(home,dict(op='clients',do='save',client=dict(c,look=dict(accent='#5DE1FB'))));assert x.clients(home,{})['clients'][0]['look']['accent']=='#5DE1FB'
        denied(lambda:x.clients(home,dict(do='save',client=dict(name='B',look=dict(accent='blue')))),'#RRGGBB')
        x.clients(home,dict(do='delete',name='Client A'));assert not x.clients(home,{})['clients']
    sound=[[1,2],[3,4.2]]
    placed=eyes.place([['one',.2,1.5,True],['two',1.5,1.98,True],['three',2,3.6,True],['four',3.6,4.1,True],['ghost',8,9,True]],sound)
    assert [w['t'] for w in placed]==['one','two','three','four'] and [w['a'] for w in placed]==[1,1.5,3,3.6]

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as t:transport(Path(t))
    with tempfile.TemporaryDirectory() as t:explainer(Path(t))
    print('Claude transport, limits, sign-in, Explainer cuts, graphics, batches and clients passed')
