"""Hand-drawn vector landscapes. Static layers are rendered once per size and palette."""
from math import sin,cos,pi
from random import Random
from PySide6.QtCore import Qt, QRectF, QPointF, QLineF
from PySide6.QtGui import (QBrush,QColor,QConicalGradient,QPainter,QPainterPath,QPen,QLinearGradient,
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


# Sky, horizon, water, shadow, flower, deep foliage.
THEMES = [
    ("Xuân · Hồ Gươm", "#ec91af","#ffe1c7","#529991","#351e42","#ffacc7","#214950"),
    ("Hạ · Hồ Tây", "#53bcdc","#fff2bf","#08979d","#092f47","#ff5439","#064958"),
    ("Thu · Cột Cờ", "#ff9957","#ffe4a1","#b56432","#3e2234","#ffb921","#79342c"),
    ("Đông · Long Biên", "#7396bf","#ffdcc3","#547598","#152238","#dbeeff","#284760")
]
ACCENTS = ("#ffc4d9","#81e5dd","#ffcc92","#a7ccff")
LIGHT_ACCENTS = ("#c43b6f","#0a807d","#c25b16","#2c64ab")
LIGHT_MIST = ("#f6f2f4","#f1f7f8","#f7f3ee","#f2f5fa")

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

def roof(p,x,y,r,c):
    poly(p,c,(x-r-2,y-3),(x-r+2,y-1),(x-r*.45,y-4),(x+r*.45,y-4),
         (x+r-2,y-1),(x+r+2,y-3),(x+r,y+1),(x-r,y+1))
    line(p,"#ffdb9a",.65,(x-r-1,y-3),(x-r+1,y-1),(x-r*.45,y-4),(x+r*.45,y-4))

def turtle(p):
    wall,shadow,light="#dab68d","#463140","#ffe3b7"
    oval(p,"#315655",87,112,44,5)
    for y,w,h,n in [(94,51,17,5),(81,43,13,5),(72,25,9,3)]:
        x=87-w/2
        rect(p,wall,x,y,w,h)
        rect(p,"#a97865",x+w*.73,y,w*.27,h)
        for i in range(n):
            mid=x+(i+.5)*w/n
            a=w/n*.30
            oval(p,shadow,mid,y+h*.51,a,a*1.28)
            rect(p,shadow,mid-a,y+h*.51,2*a,h*.50)
            line(p,light,.75,(mid-a-.9,y+h),(mid-a-.9,y+4))
        rect(p,shadow,x-2,y-1,w+4,2)
        rect(p,light,x-2,y-1,w+4,.8)
        if y!=72:
            for k in range(11):
                rect(p,shadow,x+k*(w-1)/10,y-4,1.5,4)
            rect(p,shadow,x-1,y-4,w+2,1)
    roof(p,87,71,16,shadow)
    rect(p,shadow,84,64,6,4)
    for x in [72,87,102]:
        line(p,shadow,.95,(x,68),(x,63 if x==87 else 66))
    for k in range(6):
        oval(p,"#214550",59+k*11,112,9,2.1)

def pagoda(p):
    for i in range(11):
        y=107-i*6.4
        a=12-i*.63
        rect(p,"#a93f29",89-a*.81,y-5,a*1.62,7)
        rect(p,"#652f30",89+2,y-5,a*.58,7)
        for d in (-.48,0,.48):
            oval(p,"#ffd899",89+a*d,y-2,1.03,1.7)
        roof(p,89,y-5,a,"#5d2730")
    poly(p,"#74352b",(84,36),(89,25),(94,36))
    for i in range(4):
        oval(p,"#ffc56b",89,32-i*2,2-i*.25,.75)
    line(p,"#6c3829",1,(89,28),(89,21))
    for x in (49,129):
        rect(p,"#db8e55",x-18,99,36,11)
        roof(p,x,98,21,"#802e25")
        for j in range(5):
            rect(p,"#592e2a",x-14+j*6,101,4,9)
    rect(p,"#263f3e",25,110,129,4)
    rect(p,"#ffd897",25,110,129,1)

def flagtower(p):
    for i in range(3):
        x,y,w=49+9*i,103-i*8,77-i*18
        rect(p,"#793e2c",x,y,w,10)
        rect(p,"#b96b3d",x,y,w*.65,10)
        rect(p,"#ffe398",x-1,y,w+2,1.6)
        for j in range(1,int(w/8)):
            rect(p,"#532d26",x+j*8-2,y+3,2.2,5)
    poly(p,"#c37445",(78,87),(82,44),(94,44),(98,87))
    poly(p,"#633134",(90,45),(94,45),(98,87),(91,87))
    for i in range(7):
        for x in (84,88,92):
            oval(p,"#692f28",x,48+i*5,.8,1.2)
    rect(p,"#9e4f2e",80,34,16,10)
    for x in [82,86,90,94]:
        rect(p,"#542634",x,36,2,6)
    rect(p,"#703328",78,42,20,3)
    rect(p,"#ffa457",78,42,20,1)
    roof(p,88,34,10,"#5e2b2b")
    line(p,"#67363b",1,(88,31),(88,8))
    poly(p,"#e2222a",(88,8),(97,10),(104,8),(110,9),(110,22),(104,21),(97,23),(88,21))
    poly(p,"#fff376",*[(98+sin(j*pi/5)*(1.45 if j%2 else 3.8),15.8-cos(j*pi/5)*(1.45 if j%2 else 3.8)) for j in range(10)])

def bridge(p):
    dark="#293348"
    for x in (-20,72,164):
        rect(p,"#38465a",x-5,91,10,24)
        rect(p,dark,x-7,88,14,8)
        pts=[(x,82),(x+12,57),(x+22,56),(x+46,72),(x+70,56),(x+80,57),(x+92,82)]
        for shift,c in ((-5,"#748598"),(0,dark)):
            line(p,c,2,*[(a+shift,b) for a,b in pts])
            for (a,b),(e,f) in zip(pts,pts[1:]):
                n=round((e-a)/6)
                for j in range(n):
                    xx=a+(e-a)*j/n+shift
                    yy=b+(f-b)*j/n
                    line(p,c,1.15,(xx,yy),(xx,87),(xx+(e-a)/n,yy+(f-b)/n))
                    line(p,c,.72,(xx,yy),(xx+(e-a)/n,87))
        for a,b in pts:
            line(p,dark,.89,(a-5,b),(a,b))
    rect(p,dark,0,85,254,6)
    rect(p,"#fccd9c",0,85,254,1)
    for i in range(15):
        x=i*16
        line(p,dark,.75,(x,87),(x,76),(x+3,76))
        spot(p,x+3,76,5,"#ffd481",.75)
        oval(p,"#ffe2bb",x+3,76,1,.9)
    poly(p,dark,(83,122),(114,122),(109,125),(88,125))
    poly(p,"#b36144",(90,122),(94,118),(104,118),(107,122))
    line(p,dark,.84,(94,121),(94,110))

def branch(p,season,rng):
    _,_,_,_,base,bloom,deep=THEMES[season]
    for a,b,w in [((-5,60),(17,14),7),((9,30),(49,11),4),((33,18),(69,22),1.7),
                   ((15,21),(24,-5),4),((38,15),(76,-3),2),((3,52),(41,39),2),
                   ((38,39),(53,47),1),((48,10),(70,4),1),((22,45),(39,25),1)]:
        line(p,base,w,a,b)
        if season==3:
            for j in range(4):
                xx,yy=rng.uniform(a[0],b[0]),rng.uniform(a[1],b[1])
                line(p,base,.62,a,(xx,yy),(xx+3,yy-9))
            continue
        for j in range(12 if season==0 else 20):
            k=rng.random()
            x=a[0]+(b[0]-a[0])*k+rng.gauss(0,5)
            y=a[1]+(b[1]-a[1])*k+rng.gauss(0,6)
            if season==0:
                r=rng.uniform(1,3.5)
                c=rng.choice(["#eb5989","#ff8bb2","#fff3df","#ffb2cb"])
                for d in range(5):
                    oval(p,c,x+r*.65*sin(1.257*d),y+r*.65*cos(1.257*d),r*.55,r*.55)
                oval(p,"#ffd463",x,y,.65,.65)
            elif season==1:
                c=rng.choice([deep,"#358268","#f13827",bloom,"#ff7c39"])
                oval(p,c,x,y,rng.uniform(2,5),rng.uniform(1,3))
            else:
                c=rng.choice(["#f38122","#ffde58",bloom,"#b3421d"])
                poly(p,c,(x-3,y-1),(x,y+3),(x+5,y-1),(x,y-2))

def panorama(p,season,compact=False,light=False):
    rng=Random(91+season)
    name,sky,glow,water,base,bloom,deep=THEMES[season]
    p.fillRect(R(0,0,440,192),gradient(0,0,0,116,sky,glow))
    spot(p,117,53,58,glow,.96)
    oval(p,"#fff5d9",119,53,17,17)
    for j in range(20):
        x,y=rng.randrange(225),rng.uniform(29,83)
        oval(p,color("white",.18),x,y,rng.uniform(6,35),rng.uniform(.55,1.6))
    for i in range(9):
        x=58+i*13
        y=39+sin(i*1.2)*10+i
        if abs(x-89)>16:
            line(p,color(base,.61),.8,(x-2,y),(x,y+1.45),(x+2.4,y-.5))
    for i in range(3):
        for j in range(62):
            x=rng.uniform(-3,236)
            h=rng.uniform(7,32) - i*5
            if 60<x<110: h*=.44
            if i==0:
                rect(p,color(deep,.19),x,110-h,rng.randrange(3,10),h)
            else:
                oval(p,color(deep,.24+.18*i),x,109-h*.37,rng.uniform(4,16),abs(h)*.64)
    p.fillRect(R(0,109,440,83),gradient(0,109,0,177,water,base))
    for i in range(240):
        x=rng.uniform(0,220)
        y=rng.uniform(110,158)
        bright=abs(x-120)<rng.uniform(5,22)
        rect(p,color(glow,.59 if bright else .17),x,y,rng.uniform(1,12),rng.uniform(.3,1))
    if season==2:
        for j in range(65):
            oval(p,rng.choice(["#a3482f","#e47621","#fab234","#72382a"]),rng.uniform(0,203),rng.uniform(103,132),rng.uniform(5,14),rng.uniform(4,10))
    (turtle,pagoda,flagtower,bridge)[season](p)
    if season==1:
        for x,y in [(24,129),(52,136),(152,123)]:
            line(p,deep,1,(x-1,y),(x,y+18))
            oval(p,"#397861",x-7,y+5,17,3)
            for j in range(-2,3):
                poly(p,"#fda1ae" if j%2 else "#fff3db",(x,y+1),(x+j*4-2,y-3),(x+j*5,y-11+abs(j)*2),(x+j*4+2,y-3))
    branch(p,season,rng)
    if season==3:
        for y in (83,101,119):
            oval(p,color("#d6f0ff",.11),70,y,130,4)
    if light:
        mist=LIGHT_MIST[season]
        p.fillRect(R(0,0,440,192),gradient(0,134,0,192,color(mist,0),color(mist,.52),color(mist,.90)))
        p.fillRect(R(0,0,440,192),gradient(124,0,218,0,color(mist,0),color(mist,.55),mist))
    else:
        p.fillRect(R(0,0,440,192),gradient(0,116,0,192,color(base,0),color(base,.79),base))
        p.fillRect(R(0,0,440,192),gradient(114,0,214,0,color(base,0),color(base,.50),base))
    if not compact:
        spot(p,391,0,240,sky,.29)


def landscape(p,w,h,theme,panel=False):
    if panel:
        panorama(p,theme)
        return
    _,sky,_,_,base,_,_=THEMES[theme]
    p.fillRect(R(0,0,w,h),QColor(base))
    p.save()
    s=h/148
    p.scale(s,s)
    panorama(p,theme,True)
    # Cover the antialiased right edge of the scaled illustration before tinting.
    p.fillRect(R(217,0,w/s+4,154),QColor(base))
    p.restore()
    p.fillRect(R(0,0,w,h),gradient(0,0,w,0,color(base,0),color(base,.48),color(base,0)))
    p.fillRect(R(0,0,w,h),gradient(w*.27,0,w,0,color(sky,0),color(sky,.10),color(sky,.25)))

def soft_blur(pix, factor=0.52, passes=2):
    """Pure-Qt frosted glass blur preserving DPR and physical dimensions."""
    dpr=pix.devicePixelRatio()
    pw,ph=pix.width(),pix.height()
    img=pix.toImage()
    for _ in range(passes):
        dw=max(2,round(pw*factor))
        dh=max(2,round(ph*factor))
        img=img.scaled(dw,dh,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        img=img.scaled(pw,ph,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    out=QPixmap.fromImage(img)
    out.setDevicePixelRatio(dpr)
    return out

def _make_layer(w,h,dpr):
    pix=QPixmap(round(w*dpr),round(h*dpr))
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.transparent)
    return pix

def dissolved_panorama(p,w,h,theme,dpr=1.0,base_alpha=0.92,scale_h=None,fade_bottom=False,light=False):
    """Draw Hanoi panorama smoothly dissolved horizontally (and optionally vertically) over glass."""
    art=_make_layer(w,h,dpr)
    q=QPainter(art)
    q.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    s=(scale_h or h)/192.0
    q.save()
    q.scale(s,s)
    panorama(q,theme,True,light=light)
    q.restore()
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    hm=QLinearGradient(0,0,w,0)
    hm.setColorAt(0.0,QColor(0,0,0,round(255*base_alpha)))
    max_x=min(w*0.60,418.0*s)
    start_x=min(max_x*0.45,w*0.25)
    hm.setColorAt(max(0.001,start_x/w),QColor(0,0,0,round(255*base_alpha)))
    for i in range(1,9):
        t=i/8.0
        e=1.0-(3*t*t-2*t*t*t)
        pos=(start_x+(max_x-start_x)*t)/w
        hm.setColorAt(max(0.002,min(0.999,pos)),QColor(0,0,0,round(255*base_alpha*e)))
    hm.setColorAt(1.0,QColor(0,0,0,0))
    q.fillRect(R(0,0,w,h),hm)
    q.end()
    if fade_bottom:
        art2=_make_layer(w,h,dpr)
        q2=QPainter(art2)
        q2.drawPixmap(0,0,art)
        q2.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        vm=QLinearGradient(0,0,0,h)
        vm.setColorAt(0.0,QColor(0,0,0,255))
        vm.setColorAt(0.58,QColor(0,0,0,220))
        vm.setColorAt(1.0,QColor(0,0,0,0))
        q2.fillRect(R(0,0,w,h),vm)
        q2.end()
        p.drawPixmap(0,0,art2)
    else:
        p.drawPixmap(0,0,art)

def taskbar_backdrop(p,w,h,theme,dpr=1.0,docked=True,playing=False,light=False):
    """Dissolving frosted-glass Hanoi backdrop for docked taskbar and floating modes."""
    if docked:
        veil=_make_layer(w,h,dpr)
        vq=QPainter(veil)
        g_veil=QLinearGradient(0,0,0,h)
        if light:
            g_veil.setColorAt(0.0,color("white",.36))
            g_veil.setColorAt(0.55,color("#f4f6fa",.24))
            g_veil.setColorAt(1.0,color("#e6ebf4",.14))
        else:
            g_veil.setColorAt(0.0,color("white",.055))
            g_veil.setColorAt(0.55,color("white",.02))
            g_veil.setColorAt(1.0,color("black",.05))
        vq.fillRect(R(0,0,w,h),g_veil)
        vq.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        vmask=QLinearGradient(0,0,w,0)
        if light:
            vmask.setColorAt(0.0,QColor(0,0,0,255))
            vmask.setColorAt(0.50,QColor(0,0,0,175))
            for i in range(1,9):
                t=i/8.0
                e=1.0-(3*t*t-2*t*t*t)
                vmask.setColorAt(min(0.999,0.50+0.50*t),QColor(0,0,0,round(175*e)))
            vmask.setColorAt(1.0,QColor(0,0,0,0))
        else:
            vmask.setColorAt(0.0,QColor(0,0,0,255))
            vmask.setColorAt(0.58,QColor(0,0,0,180))
            vmask.setColorAt(0.92,QColor(0,0,0,20))
            vmask.setColorAt(1.0,QColor(0,0,0,0))
        vq.fillRect(R(0,0,w,h),vmask)
        vq.end()
        p.drawPixmap(0,0,veil)
    else:
        p.save()
        p.setClipPath(rounded(R(0,0,w,h),h/2))
        if light:
            p.fillRect(R(0,0,w,h),color("#f5f7fb",.90))
            spec=QLinearGradient(0,0,0,h*.52)
            spec.setColorAt(0.0,color("white",.65))
            spec.setColorAt(0.55,color("white",.20))
            spec.setColorAt(1.0,color("white",0))
            p.fillRect(R(0,0,w,h*.52),spec)
        else:
            p.fillRect(R(0,0,w,h),color("#101216",.56))
            p.fillRect(R(0,0,w,h),color("white",.06))
            spec=QLinearGradient(0,0,0,h*.52)
            spec.setColorAt(0.0,color("white",.14))
            spec.setColorAt(0.55,color("white",.04))
            spec.setColorAt(1.0,color("white",0))
            p.fillRect(R(0,0,w,h*.52),spec)
        p.restore()

    sharp=_make_layer(w,h,dpr)
    q=QPainter(sharp)
    q.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    s=h/128.0
    q.save()
    q.scale(s,s)
    panorama(q,theme,True,light=light)
    q.restore()
    q.end()

    art=_make_layer(w,h,dpr)
    q=QPainter(art)
    q.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    q.drawPixmap(0,0,sharp)
    if light:
        blur_mix=(.28 if playing else .14)
    else:
        blur_mix=(.45 if playing else .18) if docked else (.42 if playing else .16)
    blurred=soft_blur(sharp,factor=.52,passes=2)
    q.setOpacity(blur_mix)
    q.drawPixmap(0,0,blurred)
    q.setOpacity(1.0)
    if light:
        q.fillRect(R(0,0,w,h),color("#f6f8fc",.16 if playing else .08))
    else:
        dim=(.34 if playing else .22) if docked else (.36 if playing else .26)
        q.fillRect(R(0,0,w,h),color("#1b1c1f",dim))
    sheen=QLinearGradient(0,0,0,h)
    if light:
        sheen.setColorAt(0.0,color("white",.20))
        sheen.setColorAt(0.45,color("white",.05))
        sheen.setColorAt(1.0,color("#0f172a",.04))
    else:
        sheen.setColorAt(0.0,color("white",.08))
        sheen.setColorAt(0.45,color("white",.02))
        sheen.setColorAt(1.0,color("black",.12))
    q.fillRect(R(0,0,w,h),sheen)

    if light and docked:
        end_ratio=.58 if playing else .66
        start_ratio=.16
        max_x=min(w*end_ratio,320.0*s)
        start_x=min(max_x*.42,max(w*start_ratio,128.0*s))
    elif light:
        max_x=min(w*.60,310.0*s)
        start_x=min(max_x*.42,max(w*.18,128.0*s))
    else:
        end_ratio=(.80 if playing else .85) if docked else .68
        start_ratio=(.22 if playing else .30) if docked else .22
        max_x=min(w*end_ratio,418.0*s)
        start_x=min(max_x*.45,max(w*start_ratio,185.0*s))
    q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    fx=QLinearGradient(0,0,w,0)
    fx.setColorAt(0.0,QColor(0,0,0,245))
    for i in range(1,9):
        t=i/8.0
        e=1.0-(3*t*t-2*t*t*t)
        pos=(start_x+(max_x-start_x)*t)/w
        fx.setColorAt(max(0.001,min(0.999,pos)),QColor(0,0,0,round(245*e)))
    fx.setColorAt(1.0,QColor(0,0,0,0))
    q.fillRect(R(0,0,w,h),fx)
    q.end()

    if not docked:
        p.save()
        p.setClipPath(rounded(R(0,0,w,h),h/2))
        p.drawPixmap(0,0,art)
        p.restore()
    else:
        p.drawPixmap(0,0,art)

# Reuse the pen for fully visible drops. Only the few near the right
# edge need a different opacity, and both endpoints stay subpixel precise.
_RAIN_PEN=QPen(color("#e3f6ff",.48),.68,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin)
_RAIN_PEN_LIGHT=QPen(color("#466996",.42),.72,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin)

def live(p,w,h,theme,t,power,panel=False,docked=False,light=False):
    p.save()
    if not panel:
        p.scale(h/128.0,h/128.0)
    span=177 if panel else 145
    if theme==3:
        base_pen=_RAIN_PEN_LIGHT if light else _RAIN_PEN
        rain=QPen(base_pen)
        ink_rain=rain.color()
        base_alpha=.42 if light else .48
        p.setPen(base_pen)
        fading=False
    elif theme!=1:
        p.setPen(Qt.NoPen)
        if light:
            petals=(QColor("#f29bb8") if theme==0 else QColor("#e88d3c"),QColor(THEMES[theme][5]))
        else:
            petals=(QColor("#fff6cf"),QColor(THEMES[theme][5]))
        for c in petals:
            c.setAlphaF(.84)
    glint=QColor("#e09b18" if light else "#fff3d7")
    for j in range(13):
        x=(j*43.63+15*sin(t*.5+j)+12)%span
        y=(j*37+t*(11+j%5))%(145 if panel else 128)
        fade=1.0 if panel or x<=span-38 else (span-x)/38.0
        if theme==3:
            if fade!=1:
                ink_rain.setAlphaF(base_alpha*fade)
                rain.setColor(ink_rain)
                p.setPen(rain)
                fading=True
            elif fading:
                p.setPen(base_pen)
                fading=False
            p.drawLine(QLineF(x,y,x-2,y+6))
        elif theme==1:
            if light:
                spot(p,x,y,4.2,"#e09b18",(.38+.30*sin(j+t*2))*fade)
                oval(p,color("#c87f0a",.78*fade),x,y,.92,.92)
            else:
                spot(p,x,y,4.2,"#fffab1",(.4+.36*sin(j+t*2))*fade)
                oval(p,color("#fffed6",.76*fade),x,y,.88,.88)
        else:
            p.save()
            p.translate(x,y)
            p.rotate(t*60+j*11)
            petal=petals[bool(j%3)]
            if fade!=1:
                petal=QColor(petal)
                petal.setAlphaF(.84*fade)
            p.setBrush(petal)
            p.drawEllipse(P(0,0),2.5,1.24)
            p.restore()
    for j in range(6):
        x=90+j*9+6*sin(t+j)
        glint.setAlphaF(.34+.24*sin(t*2+j))
        p.fillRect(R(x,(116 if panel else 102)+j*3,6+j%4,.74),glint)
    p.restore()
    if panel:
        spot(p,w*.86,h*.15,h*.89,THEMES[theme][1],(.05+.08*power) if light else (.06+.11*power))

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
