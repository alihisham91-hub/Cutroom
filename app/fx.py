"""Reusable textures, source mattes and easing functions for Salma."""
import numpy as np,cv2,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
cv2.setNumThreads(1)
fonts={'display':'bebas-neue/BebasNeue_400Regular','roman':'playfair-display/PlayfairDisplay_400Regular','italic':'playfair-display/PlayfairDisplay_400Regular_Italic','clean':'montserrat/Montserrat_400Regular','heavy':'montserrat/Montserrat_700Bold'}
types=('mesh','glass','flare','petal','silk','shadow','photo','wave','spark','halo')
easing=('smooth','out','in','linear','snap','sine','spring')
def curve(z,style):
    if style=='out':return 1-(1-z)**4
    if style=='in':return z**4
    if style=='linear':return z
    if style=='snap':return 1-(1-z)**7
    if style=='sine':return .5-.5*math.cos(math.pi*z)
    if style=='spring':return 1-(1-z)**3*math.cos(5*z)
    return z*z*(3-2*z)
def rgb(s):return np.array(list(bytes.fromhex(s[1:])),np.float32)
def make(a,w,h,p):
    kind=a['type'];n=max(3,round(w*a['size']));c=rgb(a['color'])
    if kind=='text':
        font=ImageFont.truetype(str(Path(__file__).parent/'fonts'/(fonts[a['font']]+'.ttf')),n)
        t=a['text'];st=round(a.get('outline',0)*n)
        l,y,r,b=font.getbbox(t,stroke_width=st)
        if (r-l)*(b-y)>7000000:raise ValueError('Text too large')
        im=Image.new('RGBA',(r-l+8,b-y+8))
        ImageDraw.Draw(im).text((4-l,4-y),t,font=font,fill=a['color'] if not st else (0,0,0,0),stroke_width=st,stroke_fill=a['color'])
        return im
    if kind=='photo':
        cap=cv2.VideoCapture(str(p))
        try:
            cap.set(cv2.CAP_PROP_POS_MSEC,a.get('second',0)*1000);ok,im=cap.read()
            if not ok:raise ValueError('Source matte time is outside clip')
        finally:cap.release()
        H,W=im.shape[:2]
        pts=np.int32([[round(x*W),round(y*H)] for x,y in a['mask']])
        alpha=np.zeros((H,W),np.uint8);cv2.fillPoly(alpha,[pts],255,lineType=cv2.LINE_AA)
        alpha=cv2.GaussianBlur(alpha,(5,5),.95)
        x,y,b,d=cv2.boundingRect(pts)
        if min(b,d)<3 or d/b>6:raise ValueError('Degenerate source mask')
        r=cv2.cvtColor(im[y:y+d,x:x+b],cv2.COLOR_BGR2RGBA);r[:,:,3]=alpha[y:y+d,x:x+b]
        return Image.fromarray(cv2.resize(r,(n,round(n*d/b)),interpolation=cv2.INTER_AREA))
    H=max(3,round(a.get('height',n/h)*h))
    if n*H>4200000:raise ValueError('Texture too large')
    y,x=np.ogrid[-1:1:H*1j,-1:1:n*1j];y=y.astype('f');x=x.astype('f')
    r=np.sqrt(x*x+y*y);q=rgb(a.get('accent','#FFFFFF'));e=np.exp
    def mix(t):return c+(q-c)*np.clip(t,0,1)[...,None]
    def spot(x0,y0,b):return e(-((x-x0)**2+(y-y0)**2)*b)
    if kind=='mesh':
        g=.87*spot(.25,-.19,1.65)+.22*spot(-.86,.68,8)+.10*np.sin(3*x+5*y)
        col=mix(g)+np.random.default_rng(13).normal(0,1.6,(H,n,1));alpha=np.ones_like(r)
    elif kind=='glass':
        rim=e(-((r-.953)/.028)**2); spec=spot(-.43,-.61,63)+.66*spot(.38,.62,32)
        shine=e(-((r-.82)/.065)**2)*np.clip(.7-x*y,0,1)*(.5+.5*np.cos(6*np.arctan2(y,x)))
        alpha=(.075+.24*r**3+.68*rim+.62*shine+spec)*np.clip((1-r)*70,0,1)
        col=mix(.32+.42*y+rim*.66+spec+shine)
    elif kind=='petal':
        D=x-.24*np.sin(3*y)
        edge=np.sqrt(np.maximum(0,1-y*y))*(.65-.3*y)
        alpha=np.clip((edge-abs(D))*70,0,1)*np.clip((1-abs(y))*80,0,1)
        col=mix(.44-.34*y+.23*np.sin(D*6+y*3)+.2*D+.035*np.cos(58*D/(1.7-y))+ .38*e(-((edge-abs(D))*18)**2))
    elif kind=='silk':
        f=y-.33*np.sin(3.2*x+.7)-.13*np.cos(6*x)
        t=f/(.34+.18*np.cos(3*x))
        alpha=np.clip((1-abs(t))*60,0,1)*np.clip((1-abs(x))*7,0,1)
        col=mix(.52+.38*np.sin(7*t+5*x)+.12*np.cos(t*23)+.2*np.sin(6*x))
    elif kind=='wave':
        v=y-.39*np.sin(4*x+.4)-.11*np.cos(9*x)
        alpha=(.42*e(-v*v*9)+.55*e(-v*v*1500)+.35*e(-((v+.17*np.sin(x*6))**2)*2000))*np.clip((1-abs(x))*9,0,1)
        col=mix(.4+.6*e(-v*v*450))
    elif kind=='halo':
        alpha=.8*e(-((r-.69)*4)**2)+.25*e(-((r-.71)*55)**2);col=mix(1-r)
    else:
        alpha=e(-r*r*(5 if kind=='shadow' else 9))
        if kind=='spark':alpha=.42*alpha+e(-abs(x*y)*340-r*3)*2.8
        col=mix(alpha) if kind!='shadow' else c
    result=np.empty((H,n,4),np.uint8);result[:,:,:3]=np.clip(col,0,255);result[:,:,3]=np.clip(alpha*255,0,255)
    return Image.fromarray(result)
def draw(frame,im,x,y,s,o,r):
    h,w=frame.shape[:2];ih,iw=im.shape[:2]
    M=cv2.getRotationMatrix2D((iw/2,ih/2),-r,s)
    M[:,2]+=[x*w-iw/2,y*h-ih/2]
    dx,dy=abs(M[:,:2])@np.array([iw/2,ih/2])
    l=max(0,int(x*w-dx)-1);u=max(0,int(y*h-dy)-1);b=min(h,math.ceil(y*h+dy)+1);right=min(w,math.ceil(x*w+dx)+1)
    if l>=right or u>=b:return
    M[:,2]-=[l,u]
    v=cv2.warpAffine(im,M,(right-l,b-u))
    dst=frame[u:b,l:right]
    if o>=.999 and v[:,:,3].min()==255:dst[:]=v[:,:,:3];return
    alpha=v[:,:,3:4].astype('f')*(o/255.)
    dst[:]=dst+(v[:,:,:3].astype('f')-dst)*alpha
