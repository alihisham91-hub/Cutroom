"""Offline selection and timeline mixing of user-authorized project assets."""
from timeline import run,export,ET,tag,rate,audioformat,Fraction,Path,json,math
import ears
import re,array,statistics,tempfile,wave,os,subprocess,sys,csv
FORMATS={'.wav','.flac','.mp3','.m4a','.aif','.aiff','.aac','.ogg'}
def level(x):return 20*math.log10(max(x,1)/32768)
def tokens(text):
    words=set(re.findall(r'[\w]+',text.lower().replace('_',' ')))
    for key,names in {'whoosh':'swoosh swish sweep ووش انتقال','click':'tap pop tick كليك نقرة','impact':'hit thud boom slam ضربة','calm':'warm soft هادي هادئة هاديه','upbeat':'energetic bright fun حماسي سريع','cinematic':'dramatic epic سينمائي','ambient':'ambience atmosphere محيط'}.items():
        if words.intersection(names.split()):words.add(key)
    return words-{'the','and','for','with','sfx','music','في','من','على','موسيقى'}
def measure(p):
    meta=json.loads(run('ffprobe','-v','error','-select_streams','a:0','-show_entries','format=duration:stream=channels,sample_rate','-of','json',str(p)))
    a=meta['streams'][0];length=float(meta['format']['duration'])
    if not math.isfinite(length) or length<.06 or a['channels'] not in (1,2):raise ValueError('Unsupported duration or channels')
    pcm=array.array('h',run('ffmpeg','-nostdin','-v','error','-i',str(p),'-t','600','-map','0:a:0','-ac','1','-ar','4000','-f','s16le','-'))
    if sys.byteorder!='little':pcm.byteswap()
    energy=[math.sqrt(sum(x*x for x in pcm[i:i+80])/80) for i in range(0,len(pcm),80)]
    peak=max(map(abs,pcm),default=0)
    if peak<10:raise ValueError('Silent asset')
    maxenergy=max(energy);hits=[];last=-10
    for i,x in enumerate(energy):
        before=energy[max(0,i-5):i]
        strength=x-(sum(before)/max(1,len(before)))
        if x>.12*maxenergy and strength>.10*maxenergy and i-last>=6:
            hits.append((i/50,strength/maxenergy));last=i
    loud=sorted(energy)[int(len(energy)*.8)]
    return dict(path=str(p),duration=min(length,600),channels=a['channels'],hz=a['sample_rate'],peak=level(peak),
        active=level(max(loud,maxenergy*.25)),hits=hits,accent=energy.index(maxenergy)/50,**ears.descriptors(pcm,energy))
def align(item,length,cuts):
    room=item['duration']-length
    hits=item['hits']
    if room<=.04 or not hits or not cuts:return 0.,0.
    best=(0.,0.)
    offsets={0.}
    for hit,weight in sorted(hits,key=lambda h:-h[1])[:25]:
        for t in cuts[:12]:
            if 0<=hit-t<=room:offsets.add(round(hit-t,3))
    from bisect import bisect_left
    for offset in offsets:
        score=0
        for t in cuts[:60]:
            j=bisect_left(hits,(t+offset,-1))
            score+=max([0]+[w*max(0,1-abs(x-t-offset)/.12) for x,w in hits[max(0,j-1):j+1]])
        best=max(best,(score,-offset))
    return -best[1],best[0]/len(cuts)
def pieces(a,b,holes):
    parts=[(a,b)]
    for x,y in holes:
        parts=[pair for l,r in parts for pair in [(l,min(x,r)),(max(y,l),r)] if pair[1]>pair[0]]
    return parts
def keyframes(n,fps,db,duck,kind):
    fade=max(1,min(n//3,round(fps*(.25 if kind=='music' else .025))))
    spans=[]
    for a,b in sorted(duck):
        a=max(0,a);b=min(n,b)
        if b<=a:continue
        if spans and a-spans[-1][1]<fps*.5:spans[-1][1]=max(b,spans[-1][1])
        else:spans.append([a,b])
    points={0,n,fade,n-fade}
    for a,b in spans:points.update((max(0,a-round(fps*.12)),a,b,min(n,b+round(fps*.32))))
    def gain(t):
        pressure=max([0]+[min(1,1+(t-a)/(fps*.12),1+(b-t)/(fps*.32)) for a,b in spans])
        return round(min(1,t/fade,(n-t)/fade)*10**((db-pressure*8)/20),7)
    return [[x,gain(x)] for x in sorted(points)]
def plan(book,assets,fps,total,settings,warnings,listener=None):
    audio=next((x for x in book.get('cues',[]) if x['role'].startswith('Music')),{'plan':'','items':[]})
    pts=book['points'];items=audio['items'];events=[];used=set()
    frame=lambda t:min(total,max(0,round(t*fps)))
    silence=[(frame(x['start']),frame(x['end'])) for x in items if x['kind']=='silence']
    speech=[(frame(x['start']),frame(x['end'])) for x in items if x['kind']=='dialogue']
    speech.extend((frame(x['start']),frame(x['end'])) for x in pts if x['text'])
    if not speech:
        levels={s[0]:s[1] for s in book.get('audio',[]) if len(s)>1 and isinstance(s[1],dict)}
        speech=[(frame(x['start']),frame(x['end'])) for x in pts if float(levels.get(x['shot'],{}).get('mean_volume',-100))>-48]
    music=[];sfx=[]
    for x in items:
        if x['kind']=='music':music.append((frame(x['start']),frame(x['end']),x))
        if x['kind']=='sfx':sfx.append((frame(x['start']),frame(x['end']),x))
    locked=book.get('music')
    if locked:
        found=[i for i in assets['music'] if i['digest']==locked['digest']]
        if not found:raise ValueError('Locked music missing or excluded. Restore the original recording or rerun the team.')
        assets['music']=found
        playable=math.floor(found[0]['duration']*fps)-round(locked['offset']*fps)
        if playable<total:warnings.append('Picture exceeds the chosen recording. Music ends early.')
        music=[(0,min(total,playable),{'action':locked['reason'],'tags':locked['tags']})]
    if not music and settings.get('bed'):music=[(0,total,{'action':'Continuous music bed'})]
    def insert(kind,start,end,x):
        length=(end-start)/fps
        if length<.06:return
        candidates=[]
        nearby=[p for p in pts if start/fps<=p['start']<end/fps]
        pacing=len(nearby)/max(.1,length)
        pace='energetic rhythmic' if pacing>.65 else 'relaxed sustained' if pacing<.3 else 'midtempo'
        words=' '.join([x.get('tags',''),settings.get('tags','') if kind=='music' else '',x['action']])
        wanted=tokens(words)
        english=' '.join(sorted(w for w in wanted if w.isascii()))
        query=('instrumental music, '+(pace if not english else '') if kind=='music' else 'sound effect of ')+ ' '+english
        if not english:query+=' '+words
        for item in assets[kind]:
            if kind=='music' and item['duration']+.0001<length:continue
            labels=item.get('semantic',[])+item['tags']
            overlap=wanted & tokens(' '.join(labels))
            similarity=listener.match(item,query) if listener else None
            score=(similarity*75 if listener else 0)+len(overlap)*(1 if listener else 3)
            if kind=='music':
                score+=.4*len(tokens(pace)&tokens(' '.join(labels)))
                if item['bpm'] and pacing>0:
                    beat=60/item['bpm']
                    score+=.6*max(0,1-min(abs(1/pacing-n*beat) for n in (1,2,4,8))/beat)
                if speech and any('vocals' in t for t in labels[:1]):score-=2
            if kind=='music':
                cuts=[p['start']-start/fps for p in pts if start/fps+.05<p['start']<end/fps]
                offset,fit=align(item,length,cuts)
                score+=fit*3
            else:
                offset=0;score-=abs(min(5,item['duration'])-min(5,length))*.15
                if item['path'] in used:score-=.35
            candidates.append((score,item,offset,sorted(overlap),similarity))
        if not candidates:
            warnings.append(f'No suitable {kind} at {start/fps:.2f}s. Check folder and duration.');return
        score,item,offset,matches,similarity=max(candidates,key=lambda v:v[0])
        shortlist=[dict(label=q[1]['label'],score=round(q[0],3)) for q in sorted(candidates,key=lambda v:-v[0])[:3]]
        used.add(item['path']);target=start
        source=min(max(0,round(offset*fps)),max(0,math.floor(item['duration']*fps)-(end-start)))
        if locked and kind=='music':
            source=round(locked['offset']*fps)+start
            matches=['Locked before V1']
        if not matches and not listener:warnings.append('Acoustic match only for '+item['label']+'. Audition this pick.')
        if kind=='sfx':
            peak=round(item['accent']*fps);pre=min(peak,start,round(fps*.65))
            start-=pre;source=max(0,peak-pre)
            if any(l<=target<r for l,r in silence):return
            for l,r in silence:
                if r<=target and r>start:source+=r-start;start=r
                if target<l<end:end=l
        end=min(total,end,start+math.floor(item['duration']*fps)-source)
        if end-start<2:return
        requested=float(settings.get(kind,-23 if kind=='music' else -16))
        if not -48<=requested<=-8:raise ValueError('Mix targets must be between -48 and -8 dBFS')
        db=min(10,requested-item['active'],-7-item['peak'])
        spans=[(a-start,b-start) for a,b in speech] if kind=='music' else []
        events.append(dict(kind=kind,start=start,end=end,target=target,source=source,path=item['path'],label=item['label'],hz=item['hz'],
           evidence=item.get('semantic',[])+item['tags'],bpm=item['bpm'],similarity=similarity,shortlist=shortlist,
           channels=item['channels'],duration=item['duration'],action=x['action'],matches=matches,db=round(db,2),
           keys=keyframes(end-start,fps,db,spans,kind)))
    occupied=list(silence)
    for a,b,x in sorted(music,key=lambda p:p[0]):
        for l,r in pieces(a,b,occupied):
            insert('music',l,r,x);occupied.append((l,r))
    for a,b,x in sfx:insert('sfx',a,b,x)
    if not sfx:warnings.append('No effects requested by the sound designer.')
    return events

def audio_xml(media,cut,name,events,rendered=False):
    root=ET.fromstring(export(media,cut,name))
    audio=root.find('sequence/media/audio');fps=Fraction(media[cut[0]['id']]['fps'])
    for kind in ['music','sfx']:
        pairs=[]
        for i,x in sorted(enumerate(events),key=lambda pair:pair[1]['start']):
            if x['kind']!=kind:continue
            pair=next((p for p in pairs if p['end']<=x['start']),None)
            if not pair:
                pair={'tracks':[],'base':len(audio.findall('track'))+1};pairs.append(pair)
                for ch in range(2):
                    tr=tag(audio,'track');tag(tr,'name',kind.upper()+' '+str(len(pairs))+' '+('L' if ch==0 else 'R'));pair['tracks'].append(tr)
            pair['end']=x['end']
            path=Path(x['render'] if rendered else x['path'])
            start=x['start'];end=x['end'];source=0 if rendered else x['source']
            length=end-start if rendered else round(x['duration']*fps)
            channels=2 if rendered else x['channels']
            ids=[f'added-{i}-{ch}' for ch in range(channels)]
            counts=[len(tr.findall('clipitem'))+1 for tr in pair['tracks']]
            for ch,ident in enumerate(ids):
                tr=pair['tracks'][ch];ci=tag(tr,'clipitem',id=ident)
                tag(ci,'name',kind.upper()+' · '+path.name);tag(ci,'enabled','TRUE');tag(ci,'duration',length);rate(ci,fps)
                for k,v in [('start',start),('end',end),('in',source),('out',source+end-start)]:tag(ci,k,v)
                f=tag(ci,'file',id=f'sound-{i}')
                if not ch:
                    tag(f,'name',path.name);tag(f,'pathurl',path.resolve().as_uri().replace('file:///','file://localhost/'))
                    rate(f,fps);tag(f,'duration',length)
                    au=tag(tag(f,'media'),'audio');audioformat(au,48000 if rendered else x['hz']);tag(au,'channelcount',channels)
                src=tag(ci,'sourcetrack');tag(src,'mediatype','audio');tag(src,'trackindex',ch+1)
                def effect(label,code,param,value):
                    e=tag(tag(ci,'filter'),'effect')
                    for k,v in [('name',label),('effectid',code),('effectcategory',label),('effecttype','audiolevels'),('mediatype','audio')]:tag(e,k,v)
                    p=tag(e,'parameter');tag(p,'parameterid',param);tag(p,'name',param.title());tag(p,'value',value)
                    return p
                if not rendered:
                    p=effect('Audio Levels','audiolevels','level',10**(x['db']/20))
                    for at,val in x['keys']:
                        key=tag(p,'keyframe');tag(key,'when',source+at);tag(key,'value',val)
                if channels==2:
                    effect('Audio Pan','audiopan','pan',-1 if not ch else 1)
                    for j,ref in enumerate(ids):
                        link=tag(ci,'link');tag(link,'linkclipref',ref);tag(link,'mediatype','audio')
                        tag(link,'trackindex',pair['base']+j);tag(link,'clipindex',counts[j]);tag(link,'groupindex',1)
    ET.indent(root)
    return b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+ET.tostring(root,encoding='utf-8')

def decode(p,offset,frames):
    raw=run('ffmpeg','-nostdin','-v','error','-ss',str(offset),'-i',str(p),'-t',str(frames/48000),'-map','0:a:0','-ac','2','-ar','48000','-f','s16le','-')
    result=array.array('h',raw[:frames*4].ljust(frames*4,b'\0'))
    if sys.byteorder!='little':result.byteswap()
    return result
def write_wave(p,data):
    with wave.open(str(p),'wb') as w:
        w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000)
        if sys.byteorder!='little':data.byteswap()
        w.writeframes(data.tobytes())
        if sys.byteorder!='little':data.byteswap()

def render(folder,media,cut,events,fps,total,stop):
    rate0=Fraction(media[cut[0]['id']]['fps'])
    samples=lambda f:round(f*48000/rate0)
    mix=array.array('i',[0])*(2*samples(total))
    cursor=0
    for s in cut:
        if stop.is_set():raise ValueError('Stopped')
        m=media[s['id']];f=Fraction(m['fps']);base=round(s['a']*f)
        nxt=cursor+round((min(round(s['b']*f),m['frames'])-base)*rate0/f)
        if m['ch']:
            pcm=decode(m['path'],float(base/f),samples(nxt)-samples(cursor))
            start=samples(cursor)*2
            mix[start:start+len(pcm)]=array.array('i',pcm)
        cursor=nxt
    if cursor!=total:raise ValueError('Picture and audio lengths disagree. Rebuild the cut.')
    for i,x in enumerate(events,1):
        if stop.is_set():raise ValueError('Stopped')
        start=samples(x['start'])
        pcm=decode(x['path'],x['source']/fps,samples(x['end'])-start)
        for (a,ga),(b,gb) in zip(x['keys'],x['keys'][1:]):
            left=samples(x['start']+a)-start;right=samples(x['start']+b)-start
            delta=(gb-ga)/max(1,right-left)
            for j in range(left,right):
                factor=ga+(j-left)*delta
                for k in (2*j,2*j+1):
                    value=round(pcm[k]*factor)
                    mix[2*start+k]+=value
                    pcm[k]=max(-32768,min(32767,value))
        path=folder/f"{i:02d}-{x['kind']}.wav"
        write_wave(path,pcm);x['render']=str(path)
    peak=max(map(abs,mix),default=0)
    factor=min(1,29204/max(1,peak))
    write_wave(folder/'Preview.wav',array.array('h',(round(x*factor) for x in mix)))
    return round(20*math.log10(factor),2)

def build(state,opts,stop):
    state['mix']=None
    if not opts.get('authorized'):raise ValueError('Confirm project rights before mixing.')
    raw=opts.get('folder','').strip().strip('"')
    if not raw:raise ValueError('Choose a project audio folder.')
    root=Path(raw).expanduser().resolve()
    if not root.is_dir():raise ValueError('Audio folder not found.')
    b=state.get('production')
    if not b or not b.get('selected'):raise ValueError('Run full team edit first.')
    media=state['media'];cut=b['versions'][b['selected']]
    fps=float(Fraction(media[cut[0]['id']]['fps']))
    total=int(ET.fromstring(export(media,cut,'Check')).findtext('sequence/duration'))
    assets,listener=ears.index(state,opts,stop)
    warnings=state['catalog']['warnings'][:20]
    if not any(assets.values()):raise ValueError('No usable audio. Scan and check categories.')
    events=plan(b,assets,fps,total,opts,warnings,listener)
    ears.perf.drop_audio()
    del listener
    if not events:raise ValueError('No matching cues. Check clip lengths or enable the continuous bed option. '+' '.join(warnings[:2]))
    if stop.is_set():raise ValueError('Stopped')
    folder=Path(tempfile.mkdtemp(prefix='Cutroom-Mix-',dir=root))
    state['status']='Rendering stereo clips and listening preview…'
    atten=render(folder,media,cut,events,fps,total,stop)
    for baked in (False,True):
        label='Rendered-levels' if baked else 'Editable'
        (folder/(label+'.xml')).write_bytes(audio_xml(media,cut,b['name']+' '+b['selected']+' '+label,events,baked))
    report=dict(folder=str(folder),version=b['selected'],fps=fps,preview_db=atten,events=events,warnings=warnings)
    (folder/'Placement.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    state.update(mix=report,status='Audio handoff ready · '+str(len(events))+' clips')
    if state.get('active') is not None:state['_runs'][state['active']]['mix']=report
