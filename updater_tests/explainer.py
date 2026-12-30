"""Explainer mode: word timing, client profiles, cuts, phrase-tied graphics and handoff files. Run from cutroom with PYTHONPATH=."""
import json,re,tempfile,threading
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
import performance,reel,app

def denied(f,text=''):
    try:f()
    except (ValueError,KeyError) as e:
        assert text in str(e),str(e);return
    raise AssertionError('expected rejection')

# Whisper splits Arabic letters across tokens. Words must survive that.
def token(raw,a,b,dtw):return b'{"text":"'+raw+b'","offsets":{"from":%d,"to":%d},"t_dtw":%d}'%(a,b,dtw)
word=' قانون'.encode()
raw=b'{"transcription":[{"tokens":['+b','.join([token(b'[_BEG_]',0,0,-1),token(word[:4],0,200,40),token(word[4:],200,400,60),token(' العمل'.encode(),400,900,95),token(b',',900,900,96)])+b']}]}'
assert performance.word_rows(raw)==[['قانون',0,.6,True],['العمل,',.4,.96,True]]
# Older whisper-cli builds reject the options and write nothing. The plain request still works.
calls=[]
with tempfile.TemporaryDirectory() as td:
    target=Path(td,'words.json')
    def old(args,**k):
        calls.append(args)
        if '-dtw' not in args:target.write_bytes(raw)
        return type('P',(),dict(returncode=0,stderr=b'unknown argument'))()
    with patch('timeline.tool',old):assert len(performance.word_run(['whisper-cli'],target,'medium',5))==2
assert len(calls)==3

# A word after a pause starts at the measured sound, and words heard in silence are dropped.
sound=[[1,2],[3,4.2]]
placed=reel.place([['one',.2,1.5,True],['two',1.5,1.98,True],['three',2,3.6,True],['four',3.6,4.1,True],['ghost',8,9,True]],sound)
assert [w['t'] for w in placed]==['one','two','three','four'] and [w['a'] for w in placed]==[1,1.5,3,3.6],placed
assert placed[1]['b']==2
assert reel.place([['a',0,2.02,True],['late',2,2.4,True]],[[1,2],[2.6,3.4]])[1]['a']==2.6

assert reel.correct('محكمة النقد العملية',reel.corrections('النقد = النقض\nالعملية=العمالية'))=='محكمة النقض العمالية'
denied(lambda:reel.corrections('no separator'),'heard = correct')
base=dict(name='Client A',look={})
assert reel.client(base)['look']==reel.LOOK
for bad in (dict(paper='red'),dict(fontBig='a"];alert(1)'),dict(edges='x'),dict(position='x')):denied(lambda:reel.client(dict(name='A',look=bad)))
denied(lambda:reel.client(dict(name=' ')))

speech=[('المادة',.5),('186',1),('هنتكلم',1.5),('عنها',2),('النهاردة',3.1),('استنى',5),('تاني',5.5),('محكمة',7),('النقد',7.5),('بتحكم',8.2),('في',8.8),('الدعوى',9.1),('ولأول',11),('مرة',11.5),('شكرا',14)]
words=[dict(t=t,a=a,b=a+.4) for t,a in speech]
media=[dict(id=0,name='Talk.mp4',path=str(Path('Talk.mp4').resolve()),fps='30000/1001',w=1080,h=1920,rotation=0,frames=480,seconds=float(480/Fraction(30000,1001)),ch=2,hz='48000')]
def fresh():
    state=dict(media=media,status='')
    with patch.object(performance,'transcribe',return_value=[[w['t'],w['a'],w['b'],True] for w in words]),patch.object(reel,'bursts',return_value=[]),patch.object(reel,'place',return_value=[dict(w) for w in words]):
        reel.listen(dict(id=0,client=dict(base,fixes='النقد=النقض'),cuts=True),state,planner,threading.Event())
    return state
good=dict(until=4,items=[dict(type='head',text='محكمة النقض',line=3,say='محكمة النقض'),dict(type='slip',text='تحكم في الدعوى',small='',icon='scales',line=3,say='بتحكم في الدعوى'),dict(type='stamp',text='لأول مرة',line=4,say='ولأول مرة')])
replies=[]
def planner():
    return type('E',(),dict(mode='local'))(),lambda text:(replies.pop(0))
def none():raise ValueError('Start local Ollama')
planner_ok=planner;planner=none
st=fresh();e=st['explainer']
assert e['lines'] and not e['graphics'] and 'timed transcript is ready' in e['notes'][0]   # AI offline keeps the transcript
texts=[x['text'] for x in e['lines']]
assert texts==['المادة 186 هنتكلم عنها','النهاردة','استنى تاني','محكمة النقض بتحكم في الدعوى','ولأول مرة','شكرا'],texts
planner=planner_ok
bad=dict(until=0,items=[dict(type='card',text='x',line=0,say='x')])
replies[:]=[dict(drop=[2,5],fixes=[dict(line=0,text='نص مختلف تماما عن الكلام')]),dict(graphics=[good,bad])]
st=fresh();e=st['explainer']
assert [x['keep'] for x in e['lines']]==[True,True,False,True,True,False] and e['lines'][0]['text']==texts[0]   # a rewrite is refused
assert len(e['graphics'])==1 and 'left out' in e['notes'][0]

crowd=dict(until=0,items=[dict(type='line',text='هنتكلم',line=0,say='هنتكلم')])
clash=dict(until=0,items=[dict(type='line',text='المادة',line=0,say='المادة')])
keep=st
replies[:]=[dict(drop=[],fixes=[]),dict(graphics=[clash,crowd])]
assert 'starts too soon' in fresh()['explainer']['notes'][0]   # clashes are reported at planning time
st=keep;e=st['explainer']
title=dict(until=0,items=[dict(type='line',text='المادة ١٨٦',line=0,say='المادة 186')])
f=Fraction(30000,1001)
def build(**k):
    d=dict(id=e['id'],client=base,name='Test: 1',reviewed=True,lines=[dict(keep=x['keep'],text=x['text']) for x in e['lines']],graphics=[title,good]);d.update(k)
    return reel.explain(d,st)
with tempfile.TemporaryDirectory() as home,patch.object(Path,'home',return_value=Path(home)):
    denied(lambda:build(reviewed=False),'wording');denied(lambda:build(id='x'));denied(lambda:build(lines=[]))
    cut=[dict(x) for x in [dict(keep=False,text=x['text']) for x in e['lines']]]
    denied(lambda:build(lines=cut),'at least one')
    lost=json.loads(json.dumps(good));lost['items'][1]['say']='كلام مش موجود خالص'
    denied(lambda:build(graphics=[lost]),'not in the kept transcript')
    away=json.loads(json.dumps(title));away['items'][0]['line']=2
    denied(lambda:build(graphics=[away]),'a line you cut')
    out=build()
    root=ET.parse(out['xml']).getroot();seq=root.find('sequence')
    clips=seq.findall('media/video/track/clipitem')
    spans=[[int(c.findtext(k)) for k in ('start','end','in','out')] for c in clips]
    assert len(spans)==2 and spans[0][0]==0 and spans[1][0]==spans[0][1],spans
    for s,x,a,b in spans:
        assert x-s==b-a
        for edge in (a/f,b/f):assert not any(w['a']<edge<w['b'] for w in words)   # never through a word
    assert int(seq.findtext('duration'))==spans[-1][1]==round(out['seconds']*f)
    data=json.loads(re.search(r'var DATA = (.*);\n',Path(out['jsx']).read_text()).group(1))
    assert data['duration']==float(Fraction(spans[-1][1])/f)
    def sequence(t):   # independent mapping from source time through the exported clips
        for s,x,a,b in spans:
            if a<=t*f<=b:return float((s+t*f-a)/f)
    g1,g2=data['graphics']
    assert abs(g1['start']+g1['items'][0]['words'][0]+reel.LEAD-sequence(.5))<.01
    assert abs(g1['start']+g1['items'][0]['words'][1]+reel.LEAD-sequence(1))<.01   # Arabic digits follow the spoken number
    for item,t in zip(g2['items'],(7,8.2,11)):assert abs(g2['start']+item['at']+reel.LEAD-sequence(t))<.01,(item,t)
    assert g1['start']+g1['dur']<=g2['start'] and g2['start']+g2['dur']<=data['duration']+.001
    assert [k.findtext('name') for k in seq.findall('marker')]==['المادة ١٨٦','محكمة النقض','تحكم في الدعوى','لأول مرة']
    subs=reel.read_srt(Path(out['srt']))
    assert [x[2] for x in subs]==[texts[i] for i in (0,1,3,4)] and all(a<b for a,b,_ in subs) and all(x[1]<=y[0] for x,y in zip(subs,subs[1:]))
    whole=build(lines=[dict(keep=True,text=t) for t in texts])   # a finished cut stays whole, so graphics line up with it
    assert ET.parse(whole['xml']).getroot().findtext('sequence/duration')=='480'
    tight=build(tighten=True,lines=[dict(keep=i in (0,1,3,4),text=t) for i,t in enumerate(texts)]);assert tight['seconds']<out['seconds']
    # Clients survive a round trip and imports are validated
    reel.clients(dict(op='save',client=dict(base,look=dict(accent='#5DE1FB'))))
    assert reel.clients({})['clients'][0]['look']['accent']=='#5DE1FB'
    p=Path(home,'c.json');p.write_text(json.dumps(dict(name='Client B',look=dict(accent='blue'))));denied(lambda:reel.clients(dict(op='import',path=str(p))),'#RRGGBB')
    p.write_text('[]');denied(lambda:reel.clients(dict(op='import',path=str(p))))
    reel.clients(dict(op='delete',name='Client A'));assert not reel.clients({})['clients']
    # The original motion template is still served on its own
    native=reel.script('native');assert '/*DATA*/null' in native and '/*PAPER*/' not in native
denied(lambda:app.explain_listen(dict(plan=True)),'Authorize')
print('Explainer timing, clients, cuts, graphics and handoff passed')
