"""Vietnamese landscapes and procedural foreground animation. Static layers are rendered once per size and palette."""
from math import sin,cos,pi
from datetime import datetime
from pathlib import Path
from typing import NamedTuple
from functools import lru_cache
from PySide6.QtCore import QByteArray, Qt, QRectF, QPointF
from PySide6.QtGui import (QImage,QColor,QPainter,QPainterPath,QPen,QLinearGradient,
                           QRadialGradient,QPolygonF,QPixmap,QFont,QFontMetricsF)
R,P = QRectF,QPointF
APP_NAME = "Kenamic"
_FONT_CACHE = {}
_ICON_FONT_CACHE = {}
_FM_CACHE = {}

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
    pill_width: int = 133

THEMES = (
    Scene("khue-van-cac","Khuê Văn Các","Hà Nội","#064343","#87e4c2","#087455",0,-7,-9),
    Scene("lang-bac","Lăng Bác","Hà Nội","#27243d","#ffbd9f","#a64321",0,-9,-9),
    Scene("cau-rong","Cầu Rồng","Đà Nẵng","#032463","#9dd7ff","#225ead",0,-10,-10),
    Scene("ben-thanh","Chợ Bến Thành","TP.HCM","#441732","#ffb298","#ae4036",-12,-13,-10),
    Scene("lung-cu","Cột cờ Lũng Cú","Hà Giang","#044654","#ace4dd","#087478",0,0,0),
    Scene("tet","Tết Nguyên Đán","Lễ hội","#60071a","#ffd38b","#a2480b",-16,-12,-16),
    Scene("bia-hoi","Bia hơi vỉa hè","Đời sống","#053c51","#ffc282","#99510d",-9,-17,-21),
    Scene("banh-dua","Banh đũa","Trò chơi dân gian","#1c3724","#d5e794","#526c13",-21,-18,-22),
    Scene("hoi-an","Hội An","Sông Hoài","#14104b","#ffbb6e","#af5310",0,-7,-13,118),
    Scene("hue","Huế","Ngọ Môn","#40142e","#ffd087","#9d4067",0,-7,-12,122),
    Scene("ha-long","Vịnh Hạ Long","Quảng Ninh","#034340","#9ae8df","#087478",0,-6,-11,120),
    Scene("mu-cang-chai","Mù Cang Chải","Mùa vàng","#04362b","#ffda76","#756310",0,-5,-9,119),
    Scene("da-lat","Đà Lạt","Hồ Xuân Hương","#033757","#ffbdd2","#805584",0,-6,-12,116),
    Scene("dong-thap","Đồng Tháp","Sen Tháp Mười","#044347","#ffb5ce","#a43161",0,-4,-9,117),
    Scene("trung-thu","Trung thu","Đêm hội trăng rằm","#06104a","#ffd66f","#83560f",0,-1,-2,108),
    Scene("ca-phe","Cà phê Việt Nam","Cà phê phin","#35160e","#ffcb92","#854321",-9,-5,-12,111),
    Scene("tay-nguyen","Tây Nguyên","Nhà rông","#49100b","#ffbb72","#a03c14",0,0,0,102),
    Scene("phu-quoc","Phú Quốc","Dinh Cậu","#072846","#ffaf97","#965229",0,-3,-8,112),
)

# Keep saved keys and the daily rotation independent of the gallery layout.
GROUPS = {
    "Di sản": ("khue-van-cac","lang-bac","hue","hoi-an"),
    "Danh thắng": ("lung-cu","ha-long","mu-cang-chai","da-lat","phu-quoc"),
    "Đời sống": ("cau-rong","ben-thanh","bia-hoi","ca-phe"),
    "Văn hóa": ("tet","trung-thu","banh-dua","dong-thap","tay-nguyen"),
}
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

def media_left(w):
    return 70 if w>=230 else 48 if w>145 else 39

def _pill_geometry(theme,h,playing):
    # Reserve a consistent horizontal slot even when the taskbar is taller.
    scene=THEMES[theme]
    width=scene.pill_width if playing else round(scene.pill_width*.88)
    height=round(width*192/440)+max(0,h-38)
    return R(0,scene.pill_y*(1 if playing else .74),width,height)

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
    fade = media_left(w)-2 if playing else 73
    q.fillRect(bounds,gradient(fade*.5 if playing else 36,0,fade,0,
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

def _hoi_an(p,t):
    # Warm pools of light at the silk lanterns, then paper lights on the river.
    for i,(x,y) in enumerate(((13,50),(71,70),(90,72),(114,73),(67,105),(97,107),(133,111))):
        spot(p,x,y,17 if i else 29,"#ffdc65",.37+.22*sin(t*2.1+i*2))
    p.save()
    p.translate(141,10)
    p.rotate(8*sin(t*1.65))
    line(p,"#392039",.75,(0,0),(0,19))
    oval(p,"#bc2a26",0,25,5.8,7.6)
    oval(p,"#ff8737",0,25,4,6.4)
    spot(p,0,25,13,"#ffdb5f",.65+.12*sin(2*t))
    line(p,"#ffb351",1.2,(0,32),(0,37))
    p.restore()
    for i in range(2):
        u=(t/12+i*.5)%1
        x,y=8+69*u,142+i*4+sin(12*u+i)
        p.save()
        p.setOpacity(min(1,10*u,10*(1-u)))
        spot(p,x,y,7,"#ff9617",.78)
        poly(p,"#ff7d25",(x-5,y-2),(x,y),(x+5,y-2),(x+3,y+2),(x-3,y+2))
        oval(p,"#fffbbd",x,y-2,1.3,2+.4*sin(t*5+i))
        rect(p,color("#ffda62",.64),x-3,y+4,6,1)
        p.restore()

def _hue(p,t):
    # Violet petals drifting down from the crape myrtle at the top left.
    for i in range(10):
        u=(t/(5+i*.3)+i*.37)%1
        p.save()
        p.translate(9+(i*43)%95+68*u+9*sin(11*u+i),12+139*u)
        p.rotate(250*u+55*sin(10*u+i))
        p.setOpacity(sin(pi*u)**.5)
        oval(p,"#bb49ae",0,0,3.1,1.6)
        oval(p,"#ffbbec",.7,.4,2.4,1.1)
        p.restore()
    spot(p,140,43,37,"#ffdd98",.2+.12*sin(t*1.3))

def _bay(p,t):
    _water(p,t,False)
    # A distant sail crosses the sunlit channel.
    u=(t/22)%1
    p.save()
    p.translate(138+66*u,132+.9*sin(t*2))
    p.setOpacity(min(1,9*u,9*(1-u)))
    line(p,color("white",.6),.8,(-15,2),(-6,1))
    poly(p,"#582d21",(-9,-1),(9,-1),(5,2),(-6,2))
    poly(p,"#fff3c4",(-7,-2),(0,-17),(0,-2))
    poly(p,"#ffb561",(1,-13),(7,-2),(1,-2))
    p.restore()
    for i in range(3):
        u=(t/13+i*.085)%1
        x,y=185-167*u,38+9*sin(5*u)+i*5
        wing=2.3*sin(t*5+i)
        line(p,color("#264657",.84*sin(pi*u)),1.1,(x-4,y-wing),(x,y+1),(x+4,y-wing))

def _rice(p,t):
    # A travelling sunlit patch follows the contour of each terrace.
    for row,(cx,cy,rx,ry) in enumerate(((88,76,40,10),(88,79,57,16),(91,83,76,21),(94,88,87,25))):
        a=1.52+.94*sin(.91*t-.36*row)
        for j in range(9):
            b=a+(j-4)*.078
            x,y=cx+rx*cos(b),cy+ry*sin(b)
            line(p,color("#ffec89",.72*(1-abs(j-4)/5)),1.6,(x,y),(x+4,y-ry*cos(b)*4/rx))
    for i in range(6):
        p.save()
        p.translate(-6+i*3,151-i%3*4)
        p.rotate(18+i*7+7*sin(t*1.65-i*.36))
        line(p,"#c89d26",.8,(0,0),(0,-20),(4,-30))
        for j in range(5):
            oval(p,"#ffe37b",j*.87+(-1 if j%2 else 1),-21-j*2,1.1,2.1)
        p.restore()

def _da_lat(p,t):
    # Low clouds drift over the lake and the pine-covered ridge.
    for i in range(4):
        p.save()
        p.translate(120+28*sin(.35*t+1.7*i),62+9*i+2*sin(t*.53+i))
        p.scale(1,.16)
        spot(p,0,0,57,"#f5e2ff",.36)
        p.restore()
    for i in range(7):
        u=(t/6.5+i*.43)%1
        oval(p,color("#ffbad5",sin(pi*u)),13+i*13+9*sin(u*10+i),8+130*u,2.2,1.3)
    for i in range(8):
        x=39+i*16+4*sin(t*1.5+i)
        rect(p,color("#ffcee6",.55+.32*cos(t*2+i)),x,139+i%4*4,8,1)

def _lotus(p,t):
    # Translucent wing highlights rotate about the dragonfly's thorax.
    p.save()
    p.translate(107,32)
    p.rotate(-32)
    for side in (-1,1):
        for j in (-1,1):
            p.save()
            p.rotate(side*(90+j*(14+8*sin(t*8))))
            oval(p,color("#fff9cc",.4+.24*sin(t*8)),8,0,7.6,1.55)
            p.restore()
    p.restore()
    for i in range(3):
        u=(t/3.1+i*.34)%1
        p.setPen(QPen(color("#fffac2",.85*(1-u)),.95))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(P(185,111),1+17*u,1+4*u)
    spot(p,81,83,25,"#ffed94",.25+.15*sin(t*1.8))

def _moon(p,t):
    spot(p,155,99,37,"#ffaf20",.43+.23*sin(t*2.7))
    spot(p,130,35,42,"#fff6ab",.17+.12*sin(t*1.4))
    for i in range(8):
        x,y=72+(i*41)%121,6+(i*17)%70
        glow=(.5+.5*sin(t*2+i*3.7))**3
        c=color("#fffac6",glow)
        line(p,c,1,(x-2.6,y),(x+2.6,y))
        line(p,c,1,(x,y-3.5),(x,y+3.5))
    spot(p,74,86,5,"#fff0b4",.66+.27*sin(t*3))

def _coffee(p,t):
    # Match the amber glass behind the painted drop. A bead grows, falls
    # under gravity, and sends a fading elliptical ripple across the coffee.
    p.fillRect(R(89,90,8,11),gradient(89,90,97,90,"#e79b3e","#ffbc55","#ef9c37"))
    u=(t/2.3)%1
    fall=max(0,(u-.61)/.16)
    if fall<1:
        y=90.5+3*min(1,u/.61)+11*fall*fall
        r=1+1.7*min(1,u/.61)
        if fall==0:
            line(p,"#58200a",1.8,(93,90),(93,y))
        oval(p,"#602008",93,y,r,r*1.28)
        oval(p,"#ffcc56",92,y+.4,.58,.9)
    else:
        v=(u-.77)/.23
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(color("#ffde91",1-v),1))
        p.drawEllipse(P(93,106),2+19*v,1+3.8*v)
    for j in range(8):
        v=(t/6.3+j*.39)%1
        oval(p,color("#ffedb6",.86*sin(pi*v)),13+j*6+4*sin(v*7+j),107-89*v,1,1)

def _highlands(p,t):
    # Dust motes in the sun and a breeze carrying coffee leaves past the hall.
    spot(p,149,51,39,"#ffc75d",.24+.18*sin(t*1.17))
    for j in range(13):
        u=(t/5+j*.37)%1
        x,y=10+(j*53)%170+9*sin(5*u+j),155-u*(50+13*(j%4))
        oval(p,color("#ffe290",.91*sin(pi*u)),x,y,1,1)
    for j in range(4):
        u=(t/(7+j)+j*.29)%1
        p.save()
        p.translate(14+12*j+67*u+15*sin(8*u+j),21+j*10+109*u)
        p.rotate(180*u+50*sin(9*u))
        p.setOpacity(sin(pi*u)**.6)
        poly(p,"#84a52e",(-5,0),(-1,-2),(4,0),(1,2))
        line(p,"#e1bc53",.64,(-5,0),(3,0))
        p.restore()

def _island(p,t):
    # The beam sweeps across the sea from Dinh Cậu's lighthouse.
    a=t*1.24
    reach=78*sin(a)
    p.save()
    p.translate(116,76)
    p.setBrush(gradient(0,0,reach or .1,0,color("#fffbc6",.67),color("#ffe093",0)))
    p.setPen(Qt.NoPen)
    p.drawPolygon(QPolygonF([P(0,0),P(reach,-15),P(reach,9)]))
    p.restore()
    spot(p,116,76,16,"#fff59c",.46+.4*cos(a))
    oval(p,"#fffde2",116,76,1.9,1.7)
    for i in range(12):
        u=(t*.4+i*.39)%1
        x=59+(i*23)%124-11*u
        y=138+i%4*4-4*u
        line(p,color("#e4ffff",.8*sin(pi*u)),1.15,(x,y),(x+5,y-1),(x+10,y))

_EFFECTS={
    "hoi-an":_hoi_an, "hue":_hue, "ha-long":_bay, "mu-cang-chai":_rice,
    "da-lat":_da_lat, "dong-thap":_lotus, "trung-thu":_moon, "ca-phe":_coffee,
    "tay-nguyen":_highlands, "phu-quoc":_island,
}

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
        limit=min(56,media_left(w)-2) if playing else 56
        p.setClipRect(R(0,0,min(w,limit),h),Qt.IntersectClip)
        p.translate(0,target.y())
        p.scale(target.width()/440,target.height()/192)
    if key in _EFFECTS:
        if panel:
            # Keep accents and moving reflections clear of the scrubber.
            p.setClipRect(R(0,0,207,151-THEMES[theme].card_y),Qt.IntersectClip)
        _EFFECTS[key](p,t)
    elif key=="khue-van-cac":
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
