"""Preselect an authorized local bed and conform flexible visual cuts to its accents."""
import math,json,statistics
from fractions import Fraction
import sound,ears,reel

def tempo(item):
    estimate=item['bpm']
    strong=[t for t,w in item['hits'] if w>=.20]
    intervals=[b-a for a,b in zip(strong,strong[1:])]
    if len(intervals)>=5:
        median=statistics.median(intervals)
        matches=sum(abs(i-median)<=.045 for i in intervals)
        if .315<=median<=1.09 and matches>=.72*len(intervals):
            direct=60/statistics.mean(i for i in intervals if abs(i-median)<=.045)
            if not estimate or min(abs(direct-estimate*q) for q in (.5,1,2))<6:return round(direct)
    return estimate

def grid(item,offset,length):
    hits=[(t-offset,w) for t,w in item['hits'] if offset<=t<offset+length]
    bpm=tempo(item)
    if bpm and len(hits)>=4:
        period=60/bpm
        strong=[t for t,w in hits if w>=.2]
        if len(strong)>5 and abs((strong[-1]-strong[0])/(len(strong)-1)-period)<.01:
            period=(strong[-1]-strong[0])/(len(strong)-1)
        # Phase from measured attacks. Follow nearby hits instead of forcing perfectly steady tempo.
        bins=[sum(w for t,w in hits if abs((t-q*period/48+period/2)%period-period/2)<.055) for q in range(48)]
        phase=bins.index(max(bins))*period/48
        if max(bins)>=.32*sum(w for _,w in hits):
            result=[];j=0
            while phase<length:
                while j<len(hits) and hits[j][0]<phase-.065:j+=1
                nearby=[p for p in hits[j:j+3] if abs(p[0]-phase)<.065]
                t,w=max(nearby,key=lambda p:p[1]) if nearby else (phase,0.)
                result.append([round(t,4),round(w,3)])
                phase+=period
            return 'pulse',result
    return 'accents',[[round(t,4),round(w,3)] for t,w in hits if w>=.18]

def choose(book,data,call,state,stop):
    opts=data.get('mixOptions') or {}
    target=book['target']
    if target>600:raise ValueError('Music-first supports edits up to 10 minutes.')
    if not opts.get('authorized'):raise ValueError('Choose a licensed project audio folder in step 06.')
    request=call('Sound Designer · choosing before V1',"""MUSIC FIRST. As Music & Sound Designer, specify an achievable instrumental bed for this approved treatment. Give short English descriptors for audio matching, desired tempo from 55 to 190, desired pacing of visual cuts in beats and a reason in the brief language. Preserve speech. Return JSON {"tags":"warm soft piano","bpm":90,"beats":4,"reason":"why this supports the story"}.""")
    assets,listener=ears.index(state,opts,stop)
    candidates=[m for m in assets['music'] if m['duration']>=target]
    if not candidates:raise ValueError('No music classified long enough for the target. Check step 06 categories and track duration.')
    tags=str(request['tags'])+' '+opts.get('tags','')
    desired=max(55,min(190,int(request['bpm'])))
    interval=min((1,2,4,8),key=lambda x:abs(x-int(request['beats'])))
    top=[]
    for m in candidates:
        m['bpm']=tempo(m)
        words=set(sound.tokens(' '.join(m['tags']+m.get('semantic',[]))))
        semantic=listener.match(m,'instrumental music '+tags) if listener else 0
        score=75*semantic+len(words & sound.tokens(tags))*(1 if listener else 3)
        if m['bpm']:score+=max(0,2-abs(m['bpm']-desired)/25)
        score+=min(1,m['pulse']*2)
        if book.get('egypt') and 'vocals' in words:score-=2
        top.append((score,m))
    top.sort(key=lambda v:-v[0]);item=top[0][1]
    # Prefer a musically active passage while retaining an ending handle.
    room=max(0,item['duration']-target-1)
    options=[0]+[max(0,t-.025) for t,w in sorted(item['hits'],key=lambda p:-p[1])[:40] if t<room]
    def score(x):
        return sum(w for t,w in item['hits'] if x<=t<x+target)+sum(w for t,w in item['hits'] if x<=t<x+.12)
    offset=round(max(options,key=score),4)
    kind,marks=grid(item,offset,item['duration']-offset)
    plan=dict(digest=item['digest'],label=item['label'],offset=offset,bpm=item['bpm'],method=kind,marks=marks,beats=interval,
        reason=str(request['reason']),tags=tags,shortlist=[m['label'] for _,m in top[:3]],duration=item['duration']-offset,
        tolerance={'gentle':.08,'balanced':.16,'tight':.25}.get(opts.get('strength'),.16))
    ears.perf.drop_audio()
    book['music']=plan
    return plan

def describe(m,target):
    marks=[v for v in m['marks'] if v[0]<=target+1]
    step=m['beats'] if m['method']=='pulse' else 1
    return ('Music is locked before picture. Senior Editor: build both passes around this timeline. '
        'Use the preferred beat spacing for visual pacing, vary holds with the story, plan reveals on strong accents. '
        'Do not shorten spoken lines. Treat times as guidance, not mandatory cuts. '+json.dumps({
        'style':m['tags'],'estimatedBPM':m['bpm'] or 'unknown','method':m['method'],'beatsPerVisual':m['beats'],
        'preferredBoundarySeconds':[t for t,w in marks[::step]][:160],
        'strongestAccentsSeconds':sorted(t for t,w in sorted(marks,key=lambda v:-v[1])[:20])},ensure_ascii=False))
def snap(rows,media,m):
    # Prefer two-sided trims. Allow a small cumulative shortening if no spare handles exist.
    out=[dict(r) for r in rows];changes=[]
    rate=Fraction(media[out[0]['id']]['fps'])
    tick=lambda v:round(v*rate)
    cursor=0;lost=0
    for i,r in enumerate(out[:-1]):
        s=out[i+1]
        f=Fraction(media[r['id']]['fps'])
        cursor+=round((round(r['b']*f)-round(r['a']*f))*rate/f)
        if r.get('spoken') or s.get('spoken') or f!=rate or Fraction(media[s['id']]['fps'])!=rate:continue
        if r['id']==s['id'] and abs(r['b']-s['a'])<.05:continue
        for t,w in sorted(m['marks'],key=lambda p:abs(tick(p[0])-cursor)-p[1]*.6):
            delta=tick(t)-cursor
            if abs(delta)>tick(m['tolerance']):continue
            if delta==0:break
            newend=tick(r['b'])+delta;newstart=tick(s['a'])+delta
            if newend>media[r['id']]['frames']:continue
            shortage=max(0,tick(s.get('limitIn',s['a']))-newstart)
            if lost+shortage>tick(.4):continue
            newstart+=shortage
            if newend-tick(r['a'])<max(3,tick(.25)) or tick(s['b'])-newstart<max(3,tick(.25)):continue
            if any(k!=i and x['id']==r['id'] and tick(x['a'])<newend and tick(x['b'])>tick(r['a']) for k,x in enumerate(out)):continue
            if any(k!=i+1 and x['id']==s['id'] and tick(x['a'])<tick(s['b']) and tick(x['b'])>newstart for k,x in enumerate(out)):continue
            # Do not extend into rejected takes. Use only the original logged select.
            if newend>tick(r.get('limitOut',r['b'])) or newstart<tick(s.get('limitIn',s['a'])):continue
            r['b']=round(float(newend/rate),6);s['a']=round(float(newstart/rate),6)
            changes.append(dict(afterShot=r['shot'],before=cursor,after=cursor+delta,accent=t))
            lost+=shortage
            cursor+=delta
            break
    return out,changes
