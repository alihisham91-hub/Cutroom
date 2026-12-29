import json,math,re,os,subprocess,hashlib,time
from pathlib import Path
from fractions import Fraction
root=Path(__file__).resolve().parent
db=json.loads((root/'design.json').read_text())
kinds=['Kinetic','Prism','Orbit','Cascade','Signal','Editorial']
themes={'Kinetic':('kinetic sport loud urban beat dance','type music'),'Prism':('burst ray energy rays prism','image color'),'Orbit':('beauty skincare glow tropical serum organic skin light sun soft floral luxury orbit','image color'),'Cascade':('photo collage portfolio gallery cards layers album fashion music stack collection cascade','music image editorial'),'Signal':('dashboard tech glass app demo graph metric digital ui interface signal chart','screen systems'),'Editorial':('poster magazine documentary coffee typography word headline bold print editorial type','poster type editorial')}
def terms(s):return set(re.findall(r'\w+',s.lower()))
def direction(brief,kind='Auto',profile=''):
    words=terms(brief)
    if kind not in kinds:
        kind=max(kinds,key=lambda k:(len(terms(themes[k][0])&words),k=='Editorial'))
    want=terms(themes[kind][1])|words
    def score(p):
        return (int(profile.lower()==p['name'].lower()),len(want&set(p['tags']))+len(words&terms(p['idea'])),int(hashlib.sha256((brief+p['name']).encode()).hexdigest()[:6],16))
    p=max(db['profiles'],key=score)
    page=db['pages'][p['example']-1]
    return dict(kind=kind,reference=p['name'],page=p['example'],rule=p['rule'],idea=p['idea'],density=page['edges'],colors=page['palette'],axis=page['axis'])
def assets(d,brief):
    return '\n'.join(['SALMA / '+d['kind'],'Brief • '+brief,'Study • '+d['reference']+' / PDF '+str(d['page']),d['rule'],'Visual hypothesis • '+d['idea'],'Palette study • '+' '.join(d['colors']),'','Reference prompts for a separate image workflow. Use only approved supplied identities and assets.',
    '01  Identity • Isolate the subject of this brief on neutral gray. Match the provided face or product silhouette, label geometry and material. Soft key from camera left. '+brief,
    '02  Styling • Retain the approved subject from 01. Show full body and wardrobe, or the complete product and packaging. Maintain lens, lighting and proportions.',
    '03  Continuity • Six equal views of that same subject. Front, left three-quarter, profile, rear, right three-quarter, close detail. No typography overlays.',
    '04  Scene • Place the approved subject in context. '+d['rule']+' Keep the focal area clear. Separate foreground, hero and background for compositing.',
    '05  Motion • Establish a silhouette, reveal live type, hold it, then clear the picture. Inspect the first, middle and last frame and compare each label against the approved source.'])
def build(state,index,options=None):
    opt=options or {}
    reel=state['reels'][index];rows=reel['rows'];m=state['media'][rows[0]['id']]
    fps=float(Fraction(m['fps']))
    title=(opt.get('title') or reel['title']).strip()[:80]
    d=direction(state.get('brief','')+' '+title,opt.get('kind','Auto'),opt.get('profile',''))
    w,h=m['displayW'],m['displayH']
    if opt.get('uhd'):
        scale=3840/max(w,h);w,h=[max(2,round(x*scale/2)*2) for x in (w,h)]
    shots=[];frame=0
    for r in rows:
        src=state['media'][r['id']]
        f=Path(src['path']);sf=Fraction(src['fps'])
        n=max(1,round((min(round(r['b']*sf),src['frames'])-round(r['a']*sf))*Fraction(m['fps'])/sf))
        shots.append(dict(path=str(f),file=f.name,at=frame/fps,a=r['a'],len=n/fps));frame+=n
    total=frame/fps
    if frame<4:raise ValueError('Use at least four frames for motion.')
    cueList=[]
    for line in opt.get('cues','').splitlines():
        if not line.strip():continue
        parts=[x.strip() for x in line.split('|')]
        if len(parts)<3:raise ValueError('Use start | end | title | optional subtitle')
        a,b=[round(float(t)*fps)/fps for t in parts[:2]]
        if not (0<=a<b<=total+.001) or (cueList and a<cueList[-1][1]):raise ValueError('Cues must be ordered, inside the reel and non-overlapping')
        cueList.append((a,b,parts[2][:80],parts[3][:64] if len(parts)>3 else ''))
    if not cueList:cueList=[(0,min(total,round(fps*3.4)/fps),title,opt.get('caption','')[:64])]
    plans=[]
    defaults={'Kinetic':['#191923','#fffafa','#d6ff5c'],'Prism':['#231742','#fff8d1','#ff5350'],'Orbit':['#251843','#fff5df','#ffc262'],'Cascade':['#123e38','#e3fff1','#9eee86'],'Signal':['#10152d','#f5fbff','#5df2c5'],'Editorial':['#201c21','#fff6e8','#ff633b']}
    for a,b,t,caption in cueList:
        ink,paper,accent=defaults[d['kind']]
        if d['kind']=='Editorial':accent='#fb6339'
        if opt.get('profile'):
            palette=d['colors'];accent=max(palette,key=lambda x:max(bytes.fromhex(x[1:]))-min(bytes.fromhex(x[1:])))
        chosen=opt.get('accent','')
        if re.fullmatch('#[a-fA-F0-9]{6}',chosen):accent=chosen
        margin=min(.36,max(.18,303*min(w,h)/1080/h));y={'Top':margin,'Middle':.5,'Bottom':1-margin}.get(opt.get('position'),1-margin)
        plans.append(dict(kind=d['kind'],speed=max(.55,min(1.65,float(opt.get('speed',1)))),start=a,length=b-a,title=t,caption=caption,ink=ink,paper=paper,accent=accent,y=y,radius=30 if d['density']<.1 else 3,size=92,rule=d['reference']+' / PDF '+str(d['page'])+' • '+d['rule'],stagger=min(.06,d['density']*.3),axis=d['axis']))
    out=Path(state['out'])/'Salma';out.mkdir(exist_ok=True)
    name='Salma-'+str(index+1)+'-'+d['kind']+'-'+str(time.time_ns())
    plan=dict(width=w,height=h,fps=fps,duration=total,shots=shots,cues=plans,title=title,save=name)
    path=out/(name+'.jsx')
    path.write_text((root/'Salma.jsx').read_text(encoding='utf8').replace('/*PLAN*/null',json.dumps(plan,ensure_ascii=True)),encoding='utf-8-sig')
    path.with_suffix('.json').write_text(json.dumps(plan,indent=2,ensure_ascii=False),encoding='utf8')
    path.with_suffix('.txt').write_text(assets(d,state.get('brief','')),encoding='utf-8-sig')
    return dict(path=str(path),kind=d['kind'],reference=d['reference'],page=d['page'],rule=d['rule'])
def launch(path):
    ae=sorted((Path(os.environ['ProgramFiles'])/'Adobe').glob('Adobe After Effects */Support Files/AfterFX.exe'))
    if not ae:raise ValueError('Open the generated JSX from After Effects > File > Scripts > Run Script File.')
    subprocess.Popen([str(ae[-1]),'-r',str(path)])

