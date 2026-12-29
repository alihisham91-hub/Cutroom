"""Portfolio directory and local reference reels. Never treat links as video."""
from pathlib import Path
import re,urllib.parse,cv2,numpy as np
import timeline
DIRECTORY={
'BUCK':'https://buck.co/work',
'ManvsMachine':'https://mvsm.com/',
'Giant Ant':'https://www.giantant.ca/',
'Ordinary Folk':'https://www.ordinaryfolk.co/work',
'BUCK • Main titles':'https://buck.co/work/netflix-bass-x-machina',
'Ordinary Folk • Distance':'https://www.ordinaryfolk.co/project/distance',
'Giant Ant • OpenTable':'https://www.giantant.ca/opentable-find-a-restaurant',
'Ben Marriott':'https://www.benmarriott.com/',
'Andrew Kramer':'https://www.videocopilot.net/',
'Ash Thorp':'https://www.ashthorp.com/',
'GMUNK':'https://gmunk.com/',
'Beeple':'https://www.beeple-crap.com/',
'Behance':'https://www.behance.net/',
'Vimeo':'https://vimeo.com/',
'Instagram':'https://www.instagram.com/',
'TikTok':'https://www.tiktok.com/',
'YouTube':'https://www.youtube.com/',
'ArtStation':'https://www.artstation.com/',
'Pinterest':'https://www.pinterest.com/',
'Motionographer':'https://motionographer.com/'}
def candidates(history,brief):
    terms=set(re.findall(r'[a-z]{4,}',brief.lower()))
    def rank(x):
        return len(terms.intersection(re.findall(r'[a-z]{4,}',(x['title']+' '+x['url']).lower())))*10+min(24,len(x['samples']))/24
    picked=[];domains=set()
    for item in sorted(history,key=rank,reverse=True):
        domain=urllib.parse.urlsplit(item['url']).hostname
        if len(item['samples'])<6 or domain in domains:continue
        domains.add(domain);picked.append(item)
        if len(picked)==4:break
    return picked
def reel(home,items):
    if not items:raise ValueError('No sampled references yet. Run the portfolio scan or select a local film.')
    target=home/'Portfolio.mp4';frames=[]
    for item in items:
        usable=0;last=None
        for pic in item['samples']:
            path=home/'Research'/pic['file']
            if not path.is_file():continue
            image=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
            if image is None:continue
            height,width=image.shape[:2];s=min(640/width,480/height)
            img=cv2.resize(image,(max(1,round(width*s)),max(1,round(height*s))))
            h,w=img.shape[:2];frame=np.zeros((480,640,3),np.uint8)
            frame[(480-h)//2:(480-h)//2+h,(640-w)//2:(640-w)//2+w]=img
            if last is not None and cv2.absdiff(frame,last).mean()<.9:continue
            last=frame;frames.append(frame);usable+=1
        if usable<3:raise ValueError('Too little visual change in '+item['title']+'. Select another project.')
    p=timeline.tool(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','640x480','-r','5','-i','-','-vf','fps=30','-pix_fmt','yuv420p',str(target)],input=b''.join(f.tobytes() for f in frames),timeout=90)
    if p.returncode:raise ValueError('Cannot assemble portfolio evidence')
    return target
