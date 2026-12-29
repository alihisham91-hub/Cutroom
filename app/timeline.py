import math, json, subprocess
from pathlib import Path
from fractions import Fraction
import xml.etree.ElementTree as ET

# Bind cancellation to the current job only. The HTTP server and updater remain usable.
import threading,time
job_context=threading.local()

def tool(args,timeout=120,input=None,**kwargs):
    stop=getattr(job_context,'stop',None)
    deadline=time.monotonic()+timeout
    if stop and stop.is_set():raise ValueError('Stopped by editor')
    with subprocess.Popen(args,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kwargs) as proc:
        try:
            while True:
                if stop and stop.is_set():raise ValueError('Stopped by editor')
                remaining=deadline-time.monotonic()
                if remaining<=0:raise ValueError(Path(args[0]).name+' timed out after '+str(timeout)+'s')
                try:
                    out,err=proc.communicate(input,timeout=min(remaining,1))
                    return subprocess.CompletedProcess(args,proc.returncode,out,err)
                except subprocess.TimeoutExpired:input=None
        except BaseException:
            if proc.poll() is None:proc.kill()
            raise

def run(*args):
    if args[0]=='ffmpeg':
        def threads():return 4
        n=str(threads())
        args=['ffmpeg','-filter_threads',n,'-filter_complex_threads',n,*args[1:]]
        for i in reversed([i for i,v in enumerate(args) if v=='-i']):
            args[i:i]=['-threads',n]
        args[-1:-1]=['-threads',n]
    p=tool(args,timeout=40 if args[0]=="ffprobe" else 240)
    if p.returncode: raise ValueError(p.stderr.decode(errors='replace')[-500:] or 'Media command failed')
    return p.stdout

rates=[Fraction(i) for i in (24,25,30,48,50,60)]+[Fraction(i*1000,1001) for i in (24,30,60)]
def probe(p):
    meta=json.loads(run('ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)))
    v=next(x for x in meta['streams'] if x['codec_type']=='video' and not x.get('disposition',{}).get('attached_pic'))
    a=next((x for x in meta['streams'] if x['codec_type']=='audio'),{})
    fps=Fraction(v['r_frame_rate'])
    if fps not in rates or abs(float(Fraction(v['avg_frame_rate'])-fps))>.01:
        raise ValueError('Unsupported or variable fps. Convert to constant frame rate first.')
    length=float(v.get('duration') or meta['format']['duration'])
    frames=int(v.get('nb_frames') or round(length*fps))
    notes=[]
    raw=next((x['rotation'] for x in v.get('side_data_list',[]) if x.get('rotation') is not None),None)
    rot=float(raw) if raw is not None else -float(v.get('tags',{}).get('rotate',0) or 0)
    angle=orientation(dict(rotation=rot,name=p.name))
    dw,dh=(v['height'],v['width']) if abs(angle)==90 else (v['width'],v['height'])
    if angle:notes.append(f'Display {rot:g}° · XML {angle:+d}°')
    if v.get('tags',{}).get('timecode') or meta['format'].get('tags',{}).get('timecode'):notes.append('Verify camera timecode')
    if a.get('channels',0)>2 or sum(x['codec_type']=='audio' for x in meta['streams'])>1:
        notes.append('Only first two channels of first stream')
    return dict(name=p.name,path=str(p),fps=str(fps),w=v['width'],h=v['height'],frames=frames,rotation=rot,displayW=dw,displayH=dh,pixelRatio=v.get('sample_aspect_ratio','1:1'),
        seconds=float(frames/fps),ch=min(a.get('channels',0),2),hz=a.get('sample_rate','48000'),note=' · '.join(notes))

def tag(parent,key,val=None,**attrs):
    child=ET.SubElement(parent,key,attrs)
    if val is not None:child.text=str(val)
    return child

def rate(parent,f):
    r=tag(parent,'rate')
    tag(r,'timebase',round(f));tag(r,'ntsc','TRUE' if f.denominator!=1 else 'FALSE')

def geometry(parent,m):
    c=tag(parent,'samplecharacteristics')
    rate(c,Fraction(m['fps']))
    for k,v in [('width',m['w']),('height',m['h']),('anamorphic','FALSE'),('pixelaspectratio','square'),('fielddominance','none')]:tag(c,k,v)

def audioformat(parent,hz):
    c=tag(parent,'samplecharacteristics')
    tag(c,'depth',16);tag(c,'samplerate',hz)

def orientation(m):
    if 'rotation' not in m and m.get('path'):
        m['rotation']=probe(Path(m['path']))['rotation']
    rot=float(m.get('rotation',0))
    if not math.isfinite(rot) or abs(rot-round(rot/90)*90)>.1:
        raise ValueError('Unsupported display rotation in '+m.get('name','clip'))
    return (-round(rot/90)*90+180)%360-180

def canvas(m):
    return dict(m,w=m['h'],h=m['w']) if abs(orientation(m))==90 else dict(m)

def preview_size(m):
    c=canvas(m)
    w,h=c['w'],c['h']
    scale=768/max(w,h)
    return max(2,2*round(w*scale/2)),max(2,2*round(h*scale/2))

def motion(item,angle,scale):
    effect=tag(tag(item,'filter'),'effect')
    for k,v in [('name','Basic Motion'),('effectid','basic'),('effectcategory','motion'),('effecttype','motion'),('mediatype','video'),('pproBypass','false')]:tag(effect,k,v)
    if abs(scale-100)>.0001:
        scaleparam=tag(effect,'parameter',authoringApp='PremierePro')
        for k,v in [('parameterid','scale'),('name','Scale'),('valuemin',0),('valuemax',1000),('value',round(scale,6))]:tag(scaleparam,k,v)
    if not angle:return
    param=tag(effect,'parameter',authoringApp='PremierePro')
    for k,v in [('parameterid','rotation'),('name','Rotation'),('valuemin',-8640),('valuemax',8640),('value',angle)]:tag(param,k,v)

def export(media,rows,name):
    if not rows:raise ValueError('Select at least one range.')
    base=media[rows[0]['id']]
    fps=Fraction(base['fps'])
    root=ET.Element('xmeml',version='5')
    seq=tag(root,'sequence',id='sequence-1')
    tag(seq,'name',name or 'Rough cut')
    duration=tag(seq,'duration');rate(seq,fps)
    streams=tag(seq,'media')
    size0=canvas(base)
    video=tag(streams,'video');geometry(tag(video,'format'),size0)
    vt=tag(video,'track')
    sound=tag(streams,'audio');audioformat(tag(sound,'format'),48000)
    tracks=[vt]+[tag(sound,'track') for _ in range(max(media[r['id']]['ch'] for r in rows))]
    counters=[0]*len(tracks);seen=set();cursor=0
    for i,r in enumerate(rows):
        m=media[r['id']];f=Fraction(m['fps'])
        start,end=float(r['a']),float(r['b'])
        if not 0<=start<end<=m['seconds']+.001:raise ValueError('Invalid range for '+m['name'])
        a,b=round(start*f),min(round(end*f),m['frames'])
        size=round((b-a)*fps/f)
        if size<1:raise ValueError('Range shorter than one frame')
        ids=[f'clipitem-{i*3+j+1}' for j in range(m['ch']+1)]
        for j in range(len(ids)):counters[j]+=1
        for j,cid in enumerate(ids):
            item=tag(tracks[j],'clipitem',id=cid)
            tag(item,'name',Path(m['path']).name);tag(item,'enabled','TRUE');tag(item,'duration',m['frames']);rate(item,f)
            for key,val in [('start',cursor),('end',cursor+size),('in',a),('out',b)]:tag(item,key,val)
            file=tag(item,'file',id='file-'+str(r['id']+1))
            if r['id'] not in seen:
                seen.add(r['id'])
                tag(file,'name',Path(m['path']).name);tag(file,'pathurl',Path(m['path']).as_uri().replace('file:///','file://localhost/'))
                rate(file,f);tag(file,'duration',m['frames'])
                src=tag(file,'media');geometry(tag(src,'video'),m)
                if m['ch']:
                    au=tag(src,'audio');audioformat(au,m['hz']);tag(au,'channelcount',m['ch'])
            if not j:
                angle=orientation(m);shown=canvas(m)
                scale=min(1000,100*min(size0['w']/shown['w'],size0['h']/shown['h']))
                if angle or abs(scale-100)>.0001:motion(item,angle,scale)
            if j:
                source=tag(item,'sourcetrack');tag(source,'mediatype','audio');tag(source,'trackindex',j)
            if m['ch']:
                for k,other in enumerate(ids):
                    link=tag(item,'link');tag(link,'linkclipref',other);tag(link,'mediatype','audio' if k else 'video')
                    tag(link,'trackindex',k or 1);tag(link,'clipindex',counters[k])
                    if k:tag(link,'groupindex',1)
        cursor+=size
    duration.text=str(cursor)
    ET.indent(root)
    return b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+ET.tostring(root,encoding='utf-8')

