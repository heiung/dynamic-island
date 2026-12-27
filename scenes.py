"""Vietnamese landscapes and procedural foreground animation. Static layers are rendered once per size and palette."""
from math import sin,cos,pi
from datetime import datetime
from pathlib import Path
from typing import NamedTuple
from functools import lru_cache
from PySide6.QtCore import QByteArray, Qt, QRectF, QPointF
from PySide6.QtGui import (QImage,QColor,QConicalGradient,QPainter,QPainterPath,QPen,QLinearGradient,
                           QRadialGradient,QPolygonF,QPixmap,QFont,QFontMetricsF)
R,P = QRectF,QPointF
APP_NAME = "Kenamic"
_FONT_CACHE = {}
_ICON_FONT_CACHE = {}
_FM_CACHE = {}
_VINYL_CACHE = {}

def clean_name(value):
    text = " ".join(str(value or "").split()).strip()
    return text[:24] if text else APP_NAME
def color(value, alpha=1):
    c=QColor(value)
    c.setAlphaF(max(0,min(1,alpha)))
    return c

def font(size, weight=600):
    key=(size,weight)
    f=_FONT_CACHE.get(key)
    if f is None:
        f=QFont("Segoe UI Variable Display")
        f.setPixelSize(round(size))
        f.setWeight(QFont.Weight(weight))
        _FONT_CACHE[key]=f
    return f

def icon_font(size):
    key=round(size)
    f=_ICON_FONT_CACHE.get(key)
    if f is None:
        f=QFont("Segoe Fluent Icons")
        f.setPixelSize(key)
        f.setWeight(QFont.Weight(400))
        f.setStyleStrategy(QFont.NoFontMerging)
        _ICON_FONT_CACHE[key]=f
    return f

def metrics(size, weight=600):
    key=(round(size),weight)
    fm=_FM_CACHE.get(key)
    if fm is None:
        fm=QFontMetricsF(font(key[0],weight))
        _FM_CACHE[key]=fm
    return fm

def label(p,rect,value,size=13,weight=600,ink="#ffffff",center=False):
    p.setFont(font(size,weight))
    p.setPen(QColor(ink))
    flags = Qt.AlignVCenter | (Qt.AlignHCenter if center else Qt.AlignLeft)
    p.drawText(rect,flags,metrics(size,weight).elidedText(value,Qt.ElideRight,int(rect.width())))

def rounded(r,rad):
    path=QPainterPath()
    path.addRoundedRect(r,rad,rad)
    return path

def spot(p,x,y,r,c,a):
    grad=QRadialGradient(P(x,y),r)
    grad.setColorAt(0,color(c,a))
    grad.setColorAt(1,color(c,0))
    p.setBrush(grad)
    p.setPen(Qt.NoPen)
    p.drawEllipse(P(x,y),r,r)


def ink(p,c):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(c))

def line(p,c,d,*points):
    p.setPen(QPen(QColor(c),d,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    p.drawPolyline(QPolygonF([P(*v) for v in points]))

def poly(p,c,*points):
    ink(p,c)
    p.drawPolygon(QPolygonF([P(*v) for v in points]))

def oval(p,c,x,y,w,h):
    ink(p,c)
    p.drawEllipse(P(x,y),w,h)

def rect(p,c,x,y,w,h):
    p.fillRect(R(x,y,w,h),QColor(c))

def gradient(x,y,a,b,*colors):
    g=QLinearGradient(x,y,a,b)
    for i,c in enumerate(colors):
        g.setColorAt(i/(len(colors)-1),QColor(c))
    return g

# All animation landmarks use the same 440 x 192 coordinates as the player.
class Scene(NamedTuple):
    key: str
    title: str
    subtitle: str
    base: str
    accent: str
    light_accent: str
    card_y: int
    pill_y: int
    header_y: int

THEMES = (
    Scene("khue-van-cac","Khuê Văn Các","Hà Nội","#064343","#87e4c2","#087455",0,-7,-9),
    Scene("lang-bac","Lăng Bác","Hà Nội","#27243d","#ffbd9f","#a64321",0,-9,-9),
    Scene("cau-rong","Cầu Rồng","Đà Nẵng","#032463","#9dd7ff","#225ead",0,-10,-10),
    Scene("ben-thanh","Chợ Bến Thành","TP.HCM","#441732","#ffb298","#ae4036",-12,-13,-10),
    Scene("lung-cu","Cột cờ Lũng Cú","Hà Giang","#044654","#ace4dd","#087478",0,0,0),
    Scene("tet","Tết Nguyên Đán","Lễ hội","#60071a","#ffd38b","#a2480b",-16,-12,-16),
    Scene("bia-hoi","Bia hơi vỉa hè","Đời sống","#053c51","#ffc282","#99510d",-9,-17,-21),
    Scene("banh-dua","Banh đũa","Trò chơi dân gian","#1c3724","#d5e794","#526c13",-21,-18,-22),
)
ACCENTS = tuple(s.accent for s in THEMES)
LIGHT_ACCENTS = tuple(s.light_accent for s in THEMES)

@lru_cache(maxsize=3)
def illustration(theme):
    name=THEMES[theme].key
    path=Path(__file__).parent/"assets"/"scenes"/(name+".png")
    if path.is_file():
        img=QImage(str(path))
    else:
        # Release packages carry the same art as embedded Qt image data.
        from wallpaper_data import IMAGES
        img=QImage.fromData(QByteArray.fromBase64(IMAGES[name]))
    if img.isNull():
        raise ValueError(f"Unreadable wallpaper: {name}")
    return QPixmap.fromImage(img.scaled(880,384,Qt.IgnoreAspectRatio,Qt.SmoothTransformation))

@lru_cache(maxsize=len(THEMES))
def thumbnail(theme):
    return illustration(theme).copy(0,0,428,384).scaled(98,88,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)

def _art(p,theme,target):
    img=illustration(theme)
    p.drawPixmap(target,img,R(img.rect()))

def panorama(p,theme,light=False):
    scene=THEMES[theme]
    bounds=R(0,0,440,192)
    p.fillRect(bounds,QColor(scene.base))
    _art(p,theme,R(0,scene.card_y,440,192))
    if light:
        veil=QLinearGradient(124,0,253,0)
        veil.setColorAt(0,color("#f4f6fa",0))
        veil.setColorAt(.7,color("#f4f6fa",.87))
        veil.setColorAt(1,color("#f4f6fa",.97))
        p.fillRect(bounds,veil)
    else:
        p.fillRect(bounds,gradient(150,0,270,0,color("black",0),color("#03080f",.21),color("black",0)))
    # Keep the scrubber legible even over the highlights on water and pavement.
    shade="#f4f6fa" if light else "#050913"
    p.fillRect(R(0,128,440,64),gradient(0,128,0,177,color(shade,0),color(shade,.28),color(shade,.93)))

def _make_layer(w,h,dpr):
    pix=QPixmap(round(w*dpr),round(h*dpr))
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.transparent)
    return pix

def dissolved_panorama(p,w,h,theme,dpr=1.0,base_alpha=.94,scale_h=142,fade_bottom=True,light=False):
    art=_make_layer(w,h,dpr)
    q=QPainter(art)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    scale=scale_h/142
    _art(q,theme,R(0,THEMES[theme].header_y*scale,269*scale,117*scale))
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    bounds=R(0,0,w,h)
    q.fillRect(bounds,gradient(50*scale,0,183*scale,0,color("black",base_alpha),
                               color("black",base_alpha*.85),color("black",0)))
    if fade_bottom:
        q.fillRect(bounds,gradient(0,h*.36,0,h*.8,color("black"),color("black",.75),color("black",0)))
    q.end()
    p.drawPixmap(0,0,art)

def _pill_geometry(theme,h,playing):
    # Reserve a consistent horizontal slot even when the taskbar is taller.
    height=(58 if playing else 51)+max(0,h-38)
    return R(0,THEMES[theme].pill_y*(1 if playing else .74),133 if playing else 117,height)

def taskbar_backdrop(p,w,h,theme,dpr=1.0,docked=True,playing=False,light=False):
    scene=THEMES[theme]
    bounds=R(0,0,w,h)
    p.save()
    if not docked:
        p.setClipPath(rounded(bounds,h/2),Qt.IntersectClip)
        p.fillRect(bounds,color("#f5f7fb" if light else scene.base,.97))
    else:
        p.fillRect(bounds,gradient(0,0,w,0,color("#f5f7fb" if light else scene.base,.36),
                                    color("white" if light else scene.base,0)))
    target=_pill_geometry(theme,h,playing)
    art=_make_layer(min(w,round(target.width())),h,dpr)
    q=QPainter(art)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    _art(q,theme,target)
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    q.fillRect(bounds,gradient(48 if playing else 36,0,96 if playing else 73,0,
                               color("black"),color("black",.65),color("black",0)))
    q.end()
    p.drawPixmap(0,0,art)
    p.restore()

def landscape(p,w,h,theme):
    taskbar_backdrop(p,w,h,theme)

def _leaves(p,t,petals):
    for i in range(7):
        u=(t/(5+i*.6)+i*.37)%1
        x=14+(i*53)%142+9*sin(u*9+i)
        y=9+138*u
        p.save()
        p.translate(x,y)
        p.rotate(58*sin(8*u+i)+i*38)
        p.setOpacity(.93*sin(pi*u)**.6)
        oval(p,("#ffb4bf" if i%2 else "#fff2db") if petals else
             ("#f9cb57" if i%2 else "#8cc668"),0,0,2.8,1.45)
        p.restore()

def _water(p,t,bridge):
    for i in range(14):
        wave=sin(i*7.3+t*1.9)
        x=12+(37*i)%175+3*wave
        y=(125 if bridge else 146)+(i*11)%(23 if bridge else 12)+.7*wave
        rect(p,color("#ffde76" if i%3 else "#a1fffa",.38+.32*wave),x,y,5+3*wave,.84)

def _flag(p,t,mountain):
    # Procedural cloth with a fixed hoist, a travelling fold and a five-point star.
    p.save()
    if mountain:
        p.translate(96.5,7.8)
        p.shear(0,.235)
        p.scale(1.87,1.58)
    else:
        p.translate(46.5,34.6)
        p.scale(1.02,1.22)
    edge=23.9+.45*sin(t*2)
    def flutter(x):
        return x*.045*sin(x*.29-3.1*t)
    path=QPainterPath()
    for j in range(13):
        x=edge*j/12
        y=flutter(x)-.5
        if j: path.lineTo(x,y)
        else: path.moveTo(x,y)
    for j in range(12,-1,-1):
        x=edge*j/12
        path.lineTo(x,15.6+flutter(x))
    path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ed2224"))
    p.drawPath(path)
    p.save()
    p.translate(11.6,7.6+flutter(11.6))
    if mountain:
        p.shear(0,-.278)
        p.scale(.9,1.07)
    else:
        p.scale(1.08,.93)
    star=[]
    for k in range(10):
        radius=1.85 if k%2 else 4.8
        star.append((radius*sin(k*pi/5),-radius*cos(k*pi/5)))
    poly(p,"#ffda31",*star)
    p.restore()
    p.setClipPath(path,Qt.IntersectClip)
    fold=5+4*sin(t*3.1)
    p.fillRect(R(0,-3,26,24),gradient(fold-8,0,fold+15,-4,
               color("#9b0815",.32),color("#ffb960",.24),color("#850014",.36),
               color("#ffe19a",.16),color("#840018",.25)))
    p.restore()

def _clouds(p,t,mountain):
    for j in range(3):
        x=(t*(3.8+j)+82*j)%260-44
        y=(76 if mountain else 21)+j*7
        p.save()
        p.translate(x,y)
        p.scale(1,.18)
        spot(p,0,0,40,"#fffdeb",.34 if mountain else .5)
        p.restore()

def _bridge(p,t):
    for i in range(11):
        x=48+13.4*i
        y=105+.055*(x-48)
        hue=(t*.07+i*.048)%1
        c=QColor.fromHsvF(hue,.8,1.)
        spot(p,x,y,7,c,.8)
        oval(p,c,x,y,1.35,.9)
        rect(p,color(c,.7),x-2,132+5*sin(t*1.7+i),6,1.2)
    spot(p,55.5,60.1,9,"#fff389",.5+.35*sin(2*t))
    _water(p,t,True)

def _market(p,t,clock):
    # The tower tracks local time, independent of the animation clock.
    p.save()
    p.translate(104,88.8)
    oval(p,"#fff7de",0,0,7.1,7.1)
    for k in range(12):
        p.rotate(30)
        rect(p,"#42283a",-.32,-6.9,.64,1.25)
    for angle,length in (((clock.hour%12)*30+clock.minute*.5,3.7),(clock.minute*6,5.6)):
        p.save()
        p.rotate(angle)
        line(p,"#35212a",1,(0,0),(0,-length))
        p.restore()
    p.restore()
    if t is None:
        return
    # A passing scooter crosses the street in front of the market.
    p.save()
    x=(t*38)%250-17
    p.setOpacity(min(1,max(0,(207-x)/30)))
    p.translate(x,159)
    oval(p,color("#27162c",.38),0,2.7,11,1)
    for dx in (-6,6):
        oval(p,"#20182a",dx,0,2.6,2.6)
        oval(p,"#d19a7a",dx,0,1.15,1.15)
    line(p,"#b62e27",2.7,(-8,-3),(-3,-4),(1,-1),(6,-2),(4,-7))
    line(p,"#34233b",1.9,(-3,-5),(1,-5),(2,-2))
    line(p,"#ffba60",3,(-3,-5),(-2,-9))
    line(p,"#ffba60",1.4,(-2,-9),(1,-6),(4,-7))
    oval(p,"#472332",-1,-11,2.3,2.2)
    oval(p,"#fdf4ce",5,-6,.95,.8)
    p.restore()

def _tet(p,t):
    _leaves(p,t,True)
    for j,(x,y) in enumerate(((167,36),(52,67),(184,63))):
        u=(t*.32+j*.39)%1
        radius=21*(1-(1-u)**3)
        for k in range(12):
            a=k*pi/6+.37*j
            dx,dy=cos(a)*radius,sin(a)*radius
            line(p,color("#fff1a2",sin(pi*u)**2),1.25,(x+dx*.75,y+dy*.75+5*u*u),
                 (x+dx,y+dy+5*u*u))

def _beer(p,t):
    spot(p,97,55,18,"#ffca54",.42+.11*sin(3*t)+.06*sin(8*t))
    oval(p,color("#fffec6",.78+.22*sin(4*t)),97,55,2.7,3.5)
    for j in range(12):
        u=(t*(.42+.05*(j%5))+j*.618)%1
        x=(68 if j%2 else 92)+(j*7%17)-8+sin(u*6+j)
        y=(144 if j%2 else 138)-25*u
        oval(p,color("#fffadf",sin(pi*u)*.94),x,y,.54+j%3*.21,.64+j%3*.24)

def _village(p,t):
    # The ball returns to the hand along a constant-acceleration arc.
    u=(t/1.55)%1
    x=105-3*sin(pi*u)
    y=95-4*30*u*(1-u)
    # Hide the still ball in the foliage while its animated counterpart is airborne.
    oval(p,"#596415",106,87.5,4.7,4.7)
    oval(p,"#566317",108,88,3.8,2.3)
    oval(p,"#778222",104,85,2.6,1.4)
    oval(p,"#a6a908",x,y,4,4)
    oval(p,"#d1d813",x-.4,y-.6,3.4,3.2)
    oval(p,"#fffecd",x-1.3,y-2,.95,.55)
    for j in range(8):
        p.save()
        p.translate(11+j*19,6+((j*13)%24))
        p.rotate(20+12*sin(t*1.7+j*.48))
        oval(p,("#486617","#6e8b14","#a5aa24")[j%3],0,4,2.4,6)
        p.restore()

def live(p,w,h,theme,t,*,panel=False,playing=False,reduce=False):
    key=THEMES[theme].key
    if reduce and key!="ben-thanh":
        return
    p.save()
    if panel:
        p.translate(0,THEMES[theme].card_y)
        p.setClipRect(R(0,0,207,174),Qt.IntersectClip)
    else:
        target=_pill_geometry(theme,h,playing)
        # The idle fast path draws effects over the cached text layer.
        p.setClipRect(R(0,0,min(56,w),h),Qt.IntersectClip)
        p.translate(0,target.y())
        p.scale(target.width()/440,target.height()/192)
    if key=="khue-van-cac":
        _leaves(p,t,False)
        _water(p,t,False)
    elif key in ("lang-bac","lung-cu"):
        _clouds(p,t,key=="lung-cu")
        _flag(p,t,key=="lung-cu")
    elif key=="cau-rong":
        _bridge(p,t)
    elif key=="ben-thanh":
        _market(p,None if reduce else t,datetime.now())
    elif key=="tet":
        _tet(p,t)
    elif key=="bia-hoi":
        _beer(p,t)
    elif key=="banh-dua":
        _village(p,t)
    p.restore()

def palette(art):
    """Cluster the saturated mid-tones of a tiny thumbnail into hue bins."""
    if art.isNull():
        return None
    img=art.toImage().scaled(24,24,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    buckets={}
    for x in range(24):
        for y in range(24):
            c=img.pixelColor(x,y)
            hue,sat,val,_=c.getHsv()
            if hue<0 or sat<37 or val<36 or c.alpha()<160:
                continue
            key=(hue+10)%360//20
            buckets[key]=buckets.get(key,0)+sat*(255-abs(val-170))
    if not buckets:
        return None
    return QColor.fromHsv(max(buckets,key=buckets.get)*20,175,233).name()

def tint(p,w,h,accent,light=False):
    if not accent:
        return
    if light:
        p.fillRect(R(0,0,w,h),gradient(w*.28,0,w,0,color(accent,0),color(accent,.12),color(accent,.20)))
        spot(p,w*.69,0,h*1.15,accent,.14)
        p.fillRect(R(0,0,w,h),gradient(0,0,0,h,color("#0f172a",0),color("#0f172a",.03)))
    else:
        p.fillRect(R(0,0,w,h),gradient(w*.28,0,w,0,color(accent,0),color(accent,.30),color(accent,.50)))
        spot(p,w*.69,0,h*1.15,accent,.30)
        p.fillRect(R(0,0,w,h),gradient(0,0,0,h,color("#050819",.09),color("#050819",.32)))

def vinyl(p,x,y,r,angle,art,accent):
    dev=p.device()
    dpr=dev.devicePixelRatioF() if dev is not None and hasattr(dev,"devicePixelRatioF") else 1.0
    vkey=(round(r,1),round(dpr,2))
    disc=_VINYL_CACHE.get(vkey)
    if disc is None:
        pad=3
        side=round((r+pad)*2*dpr)
        disc=QPixmap(side,side)
        disc.setDevicePixelRatio(dpr)
        disc.fill(Qt.transparent)
        q=QPainter(disc)
        q.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        q.translate(r+pad,r+pad)
        q.scale(r/50,r/50)
        oval(q,color("#070313",.35),0,3,51,51)
        metal=QConicalGradient(P(),0)
        for i,c in [(0,"#131321"),(.09,"#10101a"),(.17,"#575466"),(.24,"#171729"),(.47,"#070812"),
                    (.60,"#131323"),(.68,"#5e606c"),(.76,"#11101d"),(1,"#131321")]:
            metal.setColorAt(i,QColor(c))
        q.setBrush(metal)
        q.setPen(QPen(color("white",.48),1.2))
        q.drawEllipse(P(),50,50)
        q.setBrush(Qt.NoBrush)
        for radius in range(31,49,3):
            q.setPen(QPen(color("white",.17),.8))
            q.drawEllipse(P(),radius,radius)
        q.end()
        if len(_VINYL_CACHE)>=4:
            _VINYL_CACHE.pop(next(iter(_VINYL_CACHE)))
        _VINYL_CACHE[vkey]=disc
    pad=3
    p.drawPixmap(R(x-r-pad,y-r-pad,(r+pad)*2,(r+pad)*2),disc,R(0,0,disc.width(),disc.height()))
    p.save()
    p.translate(x,y)
    p.scale(r/50,r/50)
    p.rotate(angle)
    oval(p,accent,0,0,29,29)
    if not art.isNull():
        p.save()
        mask=QPainterPath()
        mask.addEllipse(P(),29,29)
        p.setClipPath(mask,Qt.IntersectClip)
        size=min(art.width(),art.height())
        p.drawPixmap(R(-29,-29,58,58),art,R((art.width()-size)/2,(art.height()-size)/2,size,size))
        p.restore()
    else:
        poly(p,color("#ffffee",.84),(-24,-15),(0,-29),(22,-18),(3,-15),(-9,-7))
        line(p,color("white",.82),2.4,(-13,12),(10,12))
        line(p,color("white",.82),1.5,(-10,17),(7,17))
    oval(p,"#161421",0,0,3.6,3.6)
    oval(p,"#e5decb",0,0,1.8,1.8)
    p.restore()
