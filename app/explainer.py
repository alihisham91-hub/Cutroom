"""Explainer. One person talking to camera. Claude edits the take and designs graphics tied to the spoken words."""
import json,math,re,secrets,time,unicodedata
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from fractions import Fraction
from pathlib import Path
import timeline
from resilience import save
from timeline import canvas,export,tag

LOOK=dict(paper='#1E2328',dark='#0E1114',accent='#FFC94D',text='#FFF8EC',edge='#D9DCE0',
          fontBig='Jomhuria-Regular',fontSmall='IBMPlexSansArabic-Bold',edges='torn',position='lower',stepped=False)
EXPLAINER_ICONS=('scales','watch','gavel','book','list','hands','shield','person','court','bag')
LIMITS=dict(line=26,head=34,slip=36,card=26,stamp=20)
LEAD=.1

def srt_time(t):
    n=round(t*1000)
    return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'

def norm(t):
    s=unicodedata.normalize('NFKC',t).lower().translate(str.maketrans('أإآى٠١٢٣٤٥٦٧٨٩','اااي0123456789'))
    return re.sub(r'[\W_ـ\u064b-\u065f]+',' ',s).strip()

def client(d):
    """Validate one saved client. Unknown fields are dropped."""
    name=str(d.get('name','')).strip()
    if not 1<=len(name)<=60:raise ValueError('Enter a client name up to 60 characters.')
    look={**LOOK,**{k:v for k,v in (d.get('look') or {}).items() if k in LOOK}}
    for k in ('paper','dark','accent','text','edge'):
        if not re.fullmatch('#[a-fA-F0-9]{6}',str(look[k])):raise ValueError('Use #RRGGBB for the '+k+' color.')
    for k in ('fontBig','fontSmall'):
        if not re.fullmatch(r'[A-Za-z0-9._-]{1,80}',str(look[k])):raise ValueError('Use the PostScript font name, such as Jomhuria-Regular.')
    if look['edges'] not in ('torn','clean') or look['position'] not in ('lower','middle','upper'):raise ValueError('Check paper edges and position.')
    look['stepped']=look['stepped'] is True
    if d.get('lang','ar') not in ('ar','en','auto'):raise ValueError('Check the spoken language.')
    fixes=str(d.get('fixes','')).strip()[:4000]
    corrections(fixes)
    return dict(name=name,lang=d.get('lang','ar'),look=look,fixes=fixes,notes=str(d.get('notes','')).strip()[:1200])

def corrections(text):
    out=[]
    for row in text.splitlines():
        if not row.strip():continue
        heard,sep,right=row.partition('=')
        if not sep or not norm(heard) or not right.strip():raise ValueError('Write each correction as heard = correct. Check: '+row.strip()[:60])
        out.append((norm(heard).split(),right.strip()))
    return out

def correct(text,rules):
    words=text.split()
    for heard,right in rules:
        i=0
        while i<=len(words)-len(heard):
            if [norm(w) for w in words[i:i+len(heard)]]==heard:
                words[i:i+len(heard)]=right.split();i+=len(right.split())
            else:i+=1
    return ' '.join(words)

def spoken_lines(words):
    lines=[]
    for i,w in enumerate(words):
        last=lines[-1] if lines else None
        if not last or w['a']-words[i-1]['b']>=.3 or i-last['i']>=7 or w['b']-words[last['i']]['a']>3.4:
            lines.append(dict(i=i,n=1))
        else:last['n']+=1
    return [dict(i=x['i'],n=x['n'],a=words[x['i']]['a'],b=words[x['i']+x['n']-1]['b'],keep=True,
                 text=' '.join(w['t'] for w in words[x['i']:x['i']+x['n']])) for x in lines]

def retime(words,text):
    """Give edited wording the times of the words it replaces."""
    new=text.split();out=[]
    if not new:return []
    match=SequenceMatcher(None,[norm(w['t']) for w in words],[norm(x) for x in new],autojunk=False)
    for op,i,j,k,l in match.get_opcodes():
        if k==l:continue
        if j-i==l-k:out+=[dict(t=x,a=w['a'],b=w['b']) for x,w in zip(new[k:l],words[i:j])];continue
        a=words[i]['a'] if i<j else (words[i-1]['b'] if i else words[0]['a'])
        b=words[j-1]['b'] if i<j else (words[i]['a'] if i<len(words) else words[-1]['b'])
        step=max(0,b-a)/(l-k)
        out+=[dict(t=x,a=a+step*n,b=a+step*(n+1)) for n,x in enumerate(new[k:l])]
    return out

def similar(a,b):
    a,b=norm(a),norm(b)
    return 1 if a==b else SequenceMatcher(None,a,b,autojunk=False).ratio()

def find_phrase(say,line,flat):
    """Best match for a spoken phrase, closest to the line it was planned on. flat = [(line, word)]."""
    want=len(norm(say).split());best=None
    if not want:return None
    for i in range(len(flat)):
        text=' '.join(w['t'] for _,w in flat[i:i+want])
        score=similar(say,text)
        if score<.72:continue
        key=(round(score,1)-.05*min(6,abs(flat[i][0]-line)),-abs(flat[i][0]-line),-i)
        if best is None or key>best[0]:best=(key,i)
    return best[1] if best else None

def graphic(g,count):
    """One planned graphic: big lettering, a headline with one slip, or a headline with two cards."""
    items=[]
    for e in g['items']:
        kind=e['type'];text=' '.join(str(e.get('text','')).split());small=' '.join(str(e.get('small') or '').split())
        if kind not in LIMITS or not text:raise ValueError('Every piece needs a type and wording.')
        if len(text)>LIMITS[kind] or len(small)>32:raise ValueError('Shorten "'+text[:40]+'" to '+str(LIMITS[kind])+' characters.')
        line=e['line']
        if type(line)!=int or not 0<=line<count:raise ValueError('Unknown line for "'+text+'".')
        items.append(dict(type=kind,text=text,small=small if kind in ('slip','card') else '',line=line,say=' '.join(str(e.get('say','')).split())[:120],
                          icon=(e.get('icon') if e.get('icon') in EXPLAINER_ICONS else 'list') if kind in ('slip','card') else ''))
    n={k:sum(e['type']==k for e in items) for k in LIMITS}
    if n['stamp']>1 or (n['line'],n['head'],n['slip'],n['card']) not in ((1,0,0,0),(2,0,0,0),(0,1,1,0),(0,1,0,2)):
        raise ValueError('Use one or two big lines, a headline with one slip, or a headline with two cards. "'+(items[0]['text'] if items else 'Empty')+'"')
    until=g.get('until')
    until=until if type(until)==int and 0<=until<count else max(e['line'] for e in items)
    return dict(items=items,until=max([until]+[e['line'] for e in items]))

def cut_pieces(words,lines,m,tighten,trim=True):
    """Kept speech as whole source frames. Every cut lands in the pause between two words."""
    f=Fraction(m['fps']);kept=[i for x in lines if x['keep'] for i in range(x['i'],x['i']+x['n'])]
    if not kept:raise ValueError('Keep at least one line.')
    if len(kept)==len(words) and not tighten and not trim:return [(0,m['frames'],0)]
    groups=[]
    for i in kept:
        if groups and groups[-1][-1]==i-1 and not (tighten and words[i]['a']-words[i-1]['b']>1):groups[-1].append(i)
        else:groups.append([i])
    spans=[]
    for g in groups:
        a,b=words[g[0]]['a'],words[g[-1]]['b']
        before=(words[g[0]-1]['b']+a)/2 if g[0] else 0
        after=(b+words[g[-1]+1]['a'])/2 if g[-1]+1<len(words) else m['seconds']
        spans.append((math.floor(max(before,a-.15)*f),min(m['frames'],math.ceil(min(after,b+.2)*f))))
    if not trim:   # keep footage before the first word and after the last
        if kept[0]==0:spans[0]=(0,spans[0][1])
        if kept[-1]==len(words)-1:spans[-1]=(spans[-1][0],m['frames'])
    out=[];cursor=0
    for a,b in spans:
        if out and a<out[-1][1]:a=out[-1][1]
        if b<=a:continue
        if out and a==out[-1][1]:out[-1]=(out[-1][0],b,out[-1][2])
        else:out.append((a,b,cursor))
        cursor+=b-a
    return out

def on_cut(t,pieces,f):
    """Source seconds to sequence seconds."""
    x=t*f
    for a,b,start in pieces:
        if x<=b:return float((start+max(0,x-a))/f)
    a,b,start=pieces[-1]
    return float((start+b-a)/f)

def schedule(graphics,lines,flat,pieces,f,total):
    """Turn spoken phrases into sequence times. Reports every problem at once."""
    out=[];problems=[]
    ends={}
    for n,w in flat:ends[n]=w['b']
    for number,g in enumerate(graphics,1):
        items=[]
        for e in g['items']:
            if not lines[e['line']]['keep']:
                problems.append(f'Graphic {number}: "{e["text"]}" is tied to a line you cut.');continue
            at=find_phrase(e['say'],e['line'],flat)
            if at is None:
                problems.append(f'Graphic {number}: "{e["say"]}" is not in the kept transcript. Copy the words from the transcript.');continue
            t=on_cut(flat[at][1]['a'],pieces,f);x=dict(e,at=t)
            if e['type']=='line':
                x['words']=[t];cursor=at
                for token in e['text'].split()[1:]:
                    follow=next((k for k in range(cursor+1,min(len(flat),cursor+4)) if similar(token,flat[k][1]['t'])>=.6),None)
                    if follow is not None and on_cut(flat[follow][1]['a'],pieces,f)-x['words'][-1]<3:
                        cursor=follow;x['words'].append(on_cut(flat[follow][1]['a'],pieces,f))
                    else:x['words'].append(x['words'][-1]+.2)
            items.append(x)
        if len(items)<len(g['items']):continue
        lead=[e for e in items if e['type'] in ('head','line')]
        first=min(e['at'] for e in items)
        if lead[0]['at']>first:   # the headline carries the rest, so it never arrives late
            shift=lead[0]['at']-first;lead[0]['at']=first
            if 'words' in lead[0]:lead[0]['words']=[t-shift for t in lead[0]['words']]
        cards=[e for e in items if e['type']=='card'];cards.sort(key=lambda e:e['at'])
        items=[e for e in items if e['type']!='card']+cards
        hold=max(k for k in ends if k<=g['until']) if any(k<=g['until'] for k in ends) else None
        out.append(dict(number=number,start=max(0,first-LEAD-.1),items=items,last=max(max(e.get('words',[e['at']])) for e in items),
                        until=on_cut(ends[hold],pieces,f)+.4 if hold is not None else 0))
    out.sort(key=lambda g:g['start'])
    for i,g in enumerate(out):
        end=min(total,max(g['until'],g['last']+2.2))
        if i+1<len(out):end=min(end,out[i+1]['start']-.05)
        if end-g['last']<1:
            problems.append(f"Graphic {g['number']}: under a second on screen after its last piece."+(f" Graphic {out[i+1]['number']} starts too soon." if i+1<len(out) else ''))
        g['end']=end
    if problems:raise ValueError('\n'.join(problems[:12]))
    plan=[]
    for i,g in enumerate(out,1):
        items=[]
        for e in g['items']:
            local=lambda t:round(max(0,t-LEAD-g['start']),3)
            items.append(dict({k:e[k] for k in ('type','text','small','icon')},at=local(e['at']),**({'words':[local(t) for t in e['words']]} if 'words' in e else {})))
        plan.append(dict(name=f"G{i:02} {g['items'][0]['text']}",start=round(g['start'],3),dur=round(g['end']-g['start'],3),items=items,
                         marks=[[e['at'],e['text']] for e in g['items']]))
    return plan

def captions(lines,timed,pieces,f,total):
    rows=[]
    for x,words in zip(lines,timed):
        if x['keep'] and words:rows.append([on_cut(words[0]['a'],pieces,f),on_cut(words[-1]['b'],pieces,f),x['text']])
    out=[]
    for i,(a,b,text) in enumerate(rows):
        end=min(total,max(b,a+.6),rows[i+1][0] if i+1<len(rows) else total)
        if end-a>.05:out.append(f'{len(out)+1}\n{srt_time(a)} --> {srt_time(end)}\n{text}\n')
    return '\n'.join(out)

def assemble(words,lines,graphics,m,tighten=False,trim=True):
    f=Fraction(m['fps']);pieces=cut_pieces(words,lines,m,tighten,trim)
    total=float((pieces[-1][2]+pieces[-1][1]-pieces[-1][0])/f)
    timed=[retime(words[x['i']:x['i']+x['n']],x['text']) for x in lines]
    flat=[(i,w) for i,x in enumerate(lines) if x['keep'] for w in timed[i]]
    return f,pieces,total,timed,schedule(graphics,lines,flat,pieces,f,total)

PROMPT="""You are the editor and motion designer of this talking-head explainer, and your decisions go straight into the finished cut. The frames show the raw take. The numbered lines are its transcript, timed word by word. Recognition can mishear words.

CUT. "drop" lists line numbers to remove: false starts, repeated attempts (keep the best complete one, usually the last), talk to the crew, dead ends, filler and anything off topic. Use the frames to tell a real take from a rehearsal. A kept line must still make sense and the argument must stay complete and accurate. Keep an opening greeting only if it is short and part of the delivery. "trim" removes the footage before the first kept word and after the last one. Set it to false only when the frames show something worth keeping there.
FIX. "fixes" rewrites lines that contain misheard words. Change only the misheard words. Keep the dialect and the word order.
DESIGN. "graphics" are the few points a viewer must remember, about one per 10 to 15 seconds of kept speech, in spoken order. Leave the speaker alone on screen between them. A graphic earns its place by making the point faster to grasp than speech alone. Each uses one layout:
- title: one or two "line" pieces. Big lettering for a topic, a number or a section name, in the exact spoken words.
- point: one "head" and one "slip".
- pair: one "head" and two "card" pieces, for a contrast or two steps.
Any layout can add one "stamp", a label of one to three words.
Every piece has "line" (transcript line number) and "say" (words copied exactly from that line, after your fixes, at the moment the piece should land). The head or first line comes first. "until" is the last line number the graphic stays for, and it stays up at least a second after its last piece. Graphics never overlap and never use a dropped line.
Wording is short, natural and correctly spelled, in the speaker's language. State only what the speaker says. Never add facts, numbers or legal claims.
Limits in characters: line 26, head 34, slip 36, card 26, stamp 20, small 32. "small" is an optional second line for slip and card. "icon" for slip and card is one of ICONS.

Return {"summary":"two sentences on the edit, for the owner","doubts":["anything a person should check, with its line number"],"drop":[3],"trim":true,"fixes":[{"line":2,"text":"corrected line"}],"graphics":[{"until":4,"items":[{"type":"head","text":"...","line":2,"say":"..."},{"type":"slip","text":"...","small":"","icon":"list","line":3,"say":"..."}]}]}."""

def read(path,default=None):
    try:return json.loads(path.read_text(encoding='utf8'))
    except (OSError,ValueError):return default

def folder(home,uid):
    if not re.fullmatch('[0-9a-f]{16}',str(uid)):raise ValueError('Invalid project')
    return home/'Explainer'/uid

def clients(home,d):
    path=home/'Explainer'/'clients.json'
    items=read(path)
    if items is None:
        if path.exists():raise ValueError('Client profiles are unreadable. Check '+str(path))
        items={}
        for name,c in (read(Path.home()/'.cutroom-selects'/'clients.json') or {}).items():   # profiles saved in Cutroom 3
            try:items[name]=client(c)
            except (ValueError,AttributeError,TypeError):pass
    what=d.get('do','list');saved=None
    if what=='import':
        source=Path(str(d.get('path','')).strip().strip('"'))
        if source.suffix.lower()!='.json' or not source.is_file() or source.stat().st_size>100000:raise ValueError('Choose a client .json file.')
        try:raw=json.loads(source.read_text(encoding='utf-8-sig'))
        except ValueError:raw=None
        if not isinstance(raw,dict):raise ValueError('That file is not a client profile.')
        d=dict(client=raw);what='save'
    if what=='save':
        c=client(d['client']);items[c['name']]=c;saved=c['name']
    elif what=='delete':
        if items.pop(d.get('name'),None) is None:raise ValueError('Choose a saved client.')
    elif what!='list':raise ValueError('Unknown client action')
    path.parent.mkdir(exist_ok=True);save(path,items)
    return dict(clients=[items[k] for k in sorted(items)],default=dict(name='',lang='ar',look=LOOK,fixes='',notes=''),saved=saved)

def shifted(reply):
    """Lines are numbered from 1 for Claude and on the page, and from 0 in saved projects."""
    def down(o,*keys):return dict(o,**{k:o[k]-1 for k in keys if type(o.get(k))==int}) if isinstance(o,dict) else o
    out=dict(reply)
    if isinstance(reply.get('drop'),list):out['drop']=[i-1 if type(i)==int else i for i in reply['drop']]
    if isinstance(reply.get('fixes'),list):out['fixes']=[down(f,'line') for f in reply['fixes']]
    if isinstance(reply.get('graphics'),list):
        out['graphics']=[dict(down(g,'until'),items=[down(i,'line') for i in g['items']]) if isinstance(g,dict) and isinstance(g.get('items'),list) else g for g in reply['graphics']]
    return out

def adopt(reply,base,rules):
    """Apply Claude's edit to a copy of the transcript. Returns lines, graphics and everything that was wrong."""
    reply=shifted(reply);lines=[dict(x) for x in base];wrong=[];graphics=[];numbers=[]
    drop=reply.get('drop')
    if not isinstance(drop,list) or any(type(i)!=int or not 0<=i<len(lines) for i in drop) or len(set(drop))>=len(lines):wrong.append('"drop" must list valid line numbers and leave some lines.')
    else:
        for i in drop:lines[i]['keep']=False
    for f in reply.get('fixes') or []:
        ok=isinstance(f,dict) and type(f.get('line'))==int and 0<=f['line']<len(lines) and isinstance(f.get('text'),str) and f['text'].strip()
        if ok:
            old=lines[f['line']]['text'];new=' '.join(f['text'].split())
            # A fix may swap misheard words. It may not rewrite what was said.
            ok=similar(old,new)>=.6 and abs(len(new.split())-len(old.split()))<=2
            if ok:lines[f['line']]['text']=new
        if not ok:wrong.append('Fix for line '+str(f['line']+1 if isinstance(f,dict) and type(f.get('line'))==int else '?')+' changes more than misheard words. The original line stays, so copy "say" from it.')
    for x in lines:x['text']=correct(x['text'],rules)
    for n,g in enumerate((reply.get('graphics') or [])[:60],1):
        try:graphics.append(graphic(g,len(lines)));numbers.append(n)
        except (ValueError,KeyError,TypeError,AttributeError) as exc:wrong.append('Graphic '+str(n)+' was left out. '+(str(exc) if isinstance(exc,ValueError) else 'A field is missing.')[:160])
    return lines,graphics,wrong,numbers

def settle(words,lines,graphics,m,tighten,trim,numbers):
    """Keep the graphics that can be timed. Returns them with the reasons others were removed."""
    lost=[]
    while graphics:
        try:assemble(words,lines,graphics,m,tighten,trim);break
        except ValueError as exc:
            bad={int(n) for n in re.findall(r'^Graphic (\d+):',str(exc),re.M)}
            if not bad:raise
            lost+=[re.sub(r'^Graphic (\d+):',lambda k:'Graphic '+str(numbers[int(k[1])-1])+':',s) for s in str(exc).splitlines()]
            keep=[i for i in range(len(graphics)) if i+1 not in bad];graphics=[graphics[i] for i in keep];numbers=[numbers[i] for i in keep]
    return graphics,lost

def design(e,p,words,m,path,d):
    """Claude's edit, checked against the clip. One correction round, then unusable pieces are dropped."""
    import eyes
    c=p['client'];rules=corrections(c['fixes']);base=spoken_lines(words)
    for x in base:x['text']=correct(x['text'],rules)
    p.update(words=words,lines=base,graphics=[],notes=[])
    prompt=PROMPT.replace('ICONS',', '.join(EXPLAINER_ICONS))
    if d.get('cuts') is False:prompt+='\nDo not cut anything. "drop" must be empty.'
    elif p['target']:prompt+=f"\nAim for about {p['target']} seconds after cutting. Never lose a needed point only to reach it."
    if c['notes']:prompt+='\nAbout this client: '+c['notes']
    if d.get('brief','').strip():prompt+='\nBrief for this video: '+d['brief'].strip()[:2000]
    prompt+='\nLines [number, start, end, text]: '+json.dumps([[i,round(x['a'],1),round(x['b'],1),x['text']] for i,x in enumerate(base,1)],ensure_ascii=False)
    media=eyes.show(path,None,max(12,min(40,round(m['seconds']/5))))
    best=None;extra=''
    for attempt in range(2):
        e.meter.phase('Claude • '+('edit and design' if not attempt else 'corrections'),45+attempt*25)
        reply=e.ai(d.get('model','auto'),prompt+extra,path,media)
        if e.stop.is_set():raise ValueError('Stopped')
        lines,graphics,wrong,numbers=adopt(reply,base,rules)
        trim=reply.get('trim') is not False
        if d.get('cuts') is False:
            trim=False
            for x in lines:x['keep']=True
        graphics,lost=settle(words,lines,graphics,m,p['tighten'],trim,numbers);wrong+=lost
        if best is None or len(graphics)>=len(best[1]):best=(lines,graphics,wrong,reply,trim)
        if not wrong:break
        extra='\nYour previous answer: '+json.dumps(reply,ensure_ascii=False)+'\nIt had these problems. Return the whole answer again with them fixed:\n'+'\n'.join(wrong[:20])
    lines,graphics,wrong,reply,trim=best
    def text(v):return ' '.join(str(v or '').split())[:600]
    p.update(lines=lines,graphics=graphics,trim=trim,summary=text(reply.get('summary')),notes=[text(x) for x in (reply.get('doubts') or [])[:12] if text(x)] if isinstance(reply.get('doubts'),list) else [],dropped=wrong[:12])

def run(e,d):
    """Edit one or more takes. Finished clips are skipped when a job resumes."""
    import eyes,cloud,requests7
    if not re.fullmatch('[0-9a-f]{12}',str(d.get('batch',''))):raise ValueError('Invalid request')
    paths=[x.strip().strip('"') for x in str(d.get('paths','')).splitlines() if x.strip()]
    if not 1<=len(paths)<=12:raise ValueError('Add 1 to 12 clips, one path per line.')
    target=str(d.get('target') or '').strip()
    if target and not (target.isdecimal() and 5<=int(target)<=900):raise ValueError('Enter a target of 5 to 900 seconds, or leave it empty.')
    c=client(d['client']);(e.home/'Explainer').mkdir(exist_ok=True)
    e.meter.phase('Check account',2)
    if not e.live_models:e.account(False)
    if not e.live_models:raise ValueError(e.auth)
    failed=[]
    for n,name in enumerate(paths):
        dest=folder(e.home,d['batch']+f'{n:04x}')
        if (read(dest/'plan.json') or {}).get('result'):continue
        label=f'Clip {n+1} of {len(paths)} • ' if len(paths)>1 else ''
        try:
            path=Path(name)
            if not path.is_file():raise ValueError('File not found: '+name[-120:])
            m=timeline.probe(path);shape=canvas(m)
            if not m['ch']:raise ValueError('This clip has no sound.')
            if m['seconds']>900:raise ValueError('Use a clip up to 15 minutes.')
            if shape['h']<shape['w']*1.5:raise ValueError('Explainer graphics are designed for vertical video. Use Director for this clip.')
            dest.mkdir(exist_ok=True)
            p=dict(uid=dest.name,rev=1,name=path.stem[:60],media=m,client=c,target=int(target or 0),tighten=d.get('tighten') is True,made=time.time())
            e.meter.phase(label+'timing every word',10);e.note(label+'Timing every word on this computer')
            words=eyes.words(path,e.home,c['lang'],e.meter.render)
            if not words:raise ValueError('No speech was found in this clip.')
            design(e,p,words,m,path,d)
            e.meter.phase(label+'writing files',92)
            build(dest,p);save(dest/'plan.json',p)
        except (cloud.QuotaWait,cloud.LaunchFailed,requests7.Uncertain):raise
        except Exception as exc:
            if e.stop.is_set() or len(paths)==1:raise
            failed.append(f'{Path(name).name}: {str(exc)[:160]}');e.note('Skipped '+failed[-1])
    if failed:
        save(e.home/'Explainer'/'failed.json',failed)
        if len(failed)==len(paths):raise ValueError('No clip could be edited. '+failed[0])

def build(dest,p):
    """Write the Premiere cut, the After Effects script and the captions."""
    m=p['media'];lines=p['lines']
    graphics=[graphic(g,len(lines)) for g in p['graphics']]
    f,pieces,total,timed,plan=assemble(p['words'],lines,graphics,m,p['tighten'],p.get('trim',False))
    out=dest/('Build-'+secrets.token_hex(3));out.mkdir(parents=True)
    name=re.sub(r'[^\w -]+','',p['name']).strip()[:60] or 'Explainer'
    root=ET.fromstring(export([m],[dict(id=0,a=float(a/f),b=float(b/f)) for a,b,_ in pieces],name))
    seq=root.find('sequence')
    for g in plan:
        for at,text in g.pop('marks'):
            k=tag(seq,'marker');tag(k,'comment',g['name']);tag(k,'name',text);tag(k,'in',round(at*f));tag(k,'out',-1)
    ET.indent(root)
    (out/'Cut.xml').write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+ET.tostring(root,encoding='utf-8'))
    (out/'Captions.srt').write_text(captions(lines,timed,pieces,f,total),encoding='utf-8-sig')
    if plan:
        size=canvas(m)
        data=dict(name=name,w=size['w'],h=size['h'],fps=float(f),duration=total,look=p['client']['look'],graphics=plan)
        text=Path(__file__).with_name('paper81.jsx').read_text(encoding='utf8').replace('/*PAPER*/null',json.dumps(data,ensure_ascii=True))
        (out/'Graphics.jsx').write_bytes(text.encode('ascii'))
    p['result']=dict(folder=out.name,seconds=round(total,2),clips=len(pieces),graphics=bool(plan),starts=[[g['start'],g['name']] for g in plan])

def action(home,d,bridge=None):
    op=d['op'];root=home/'Explainer'
    if op=='clients':return clients(home,d)
    if op=='list':
        rows=[]
        for f in sorted(root.glob('*/plan.json'),key=lambda f:f.stat().st_mtime,reverse=True)[:60]:
            p=read(f)
            if p:rows.append(dict(uid=p['uid'],name=p['name'],client=p['client']['name'],seconds=p['result']['seconds']))
        return rows
    dest=folder(home,d['uid']);p=read(dest/'plan.json')
    if not p:raise ValueError('That project is missing.')
    if op=='load':return {k:v for k,v in p.items() if k!='words'}
    out=dest/p['result']['folder']
    if op=='build':
        if p['rev']!=d['rev']:raise ValueError('This project changed in another window. Open it again.')
        edits=d['lines']
        if not isinstance(edits,list) or len(edits)!=len(p['lines']):raise ValueError('Open the project again.')
        p['lines']=[dict(x,keep=y.get('keep') is True,text=' '.join(str(y.get('text','')).split())) for x,y in zip(p['lines'],edits)]
        p.update(graphics=d['graphics'],tighten=d.get('tighten') is True,trim=d.get('trim') is True,name=str(d.get('name') or p['name'])[:60],rev=p['rev']+1)
        if d.get('client'):p['client']=client(d['client'])
        build(dest,p);save(dest/'plan.json',p)
        return {k:v for k,v in p.items() if k!='words'}
    if op=='folder':
        import os
        os.startfile(out);return {}
    if op=='ae':
        import salma
        if not (out/'Graphics.jsx').is_file():raise ValueError('This video has no graphics.')
        salma.launch(out/'Graphics.jsx');return {}
    if op=='premiere':
        import link
        bridge.sync()
        if not bridge.online or not bridge.project or bridge.project!=d.get('target') or bridge.current():raise ValueError('Check the Premiere connection, open project and import queue.')
        uid=secrets.token_hex(8)
        tree=ET.fromstring((out/'Cut.xml').read_bytes())
        title=(re.sub(r'[\x00-\x1f\\/:*?"<>|]',' ',p['name']).strip() or 'Explainer')+' [CR-'+uid[:8]+'-1]';tree.find('sequence/name').text=title
        (bridge.root/(uid+'-1.xml')).write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+ET.tostring(tree,encoding='utf-8'))
        link.write(bridge.job,dict(id=uid,target=bridge.project,items=[dict(name=title,file=uid+'-1.xml',clips=p['result']['clips'],overlay=False)],approved=True))
        return {}
    raise ValueError('Unknown action')
