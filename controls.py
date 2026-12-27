"""Expanded player's vector controls and timeline."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor,QPainterPath,QPen,QFontMetricsF
from scenes import P,R,label,font,color

def icon(p,key,x,y,enabled,hover,liked,playing):
    p.save()
    p.translate(x,y)
    p.setPen(Qt.NoPen)
    if hover and enabled:
        p.setBrush(color("white",.13))
        p.drawEllipse(P(),17,17)
    ink=color("#ffffff",1 if enabled else .34)
    p.setBrush(ink)
    if key=="toggle" and playing:
        for offset in (-10.4,2.5):
            p.drawRoundedRect(R(offset,-13.5,7.9,27),2.8,2.8)
    elif key in ("prev","next","toggle"):
        if key=="prev":
            p.scale(-1,1)
        if key=="toggle":
            p.scale(1.42,1.42)
        p.setPen(QPen(ink,1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        for offset in ((-5,) if key=="toggle" else (-11,0)):
            path=QPainterPath(P(offset,-8))
            path.lineTo(offset+10,0)
            path.lineTo(offset,8)
            path.closeSubpath()
            p.drawPath(path)
    elif key=="heart":
        p.setBrush(QColor("#ff678e") if liked else Qt.NoBrush)
        p.setPen(QPen(QColor("#ff8fa9") if liked else color("white",.9),1.25,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        path=QPainterPath(P(0,7.2))
        path.cubicTo(-1,6,-8.4,.9,-8.4,-3)
        path.cubicTo(-8.4,-7.8,-2.8,-9,0,-5)
        path.cubicTo(2.8,-9,8.4,-7.8,8.4,-3)
        path.cubicTo(8.4,.9,1,6,0,7.2)
        p.drawPath(path)
    elif key=="search":
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(color("white",.85),1.25,Qt.SolidLine,Qt.RoundCap))
        p.drawEllipse(P(-1.7,-1.7),5.7,5.7)
        p.drawLine(P(2.4,2.4),P(7,7))
    p.restore()

def clock_text(seconds):
    t=int(max(0,seconds))
    return (str(t//3600)+":"+str(t//60%60).zfill(2) if t>=3600 else str(t//60))+":%02d"%(t%60)

def player(card,p):
    b=card.bar
    tr=b.track
    remaining=b.sleep.remaining()
    if remaining:
        label(p,R(211,10,205,22),"Hẹn dừng  ·  "+clock_text(remaining),12,600,color("white",.88))
    # Long titles scroll only after a brief reading pause.
    p.save()
    p.setClipRect(R(210,33,216,35),Qt.IntersectClip)
    p.setFont(font(20,700))
    fm=QFontMetricsF(p.font())
    overflow=fm.horizontalAdvance(tr.title)-212
    if overflow>0 and not b.reduce:
        from time import monotonic
        offset=max(0,min(overflow,((monotonic()-card.title_start)%(overflow/32+3)-1.5)*32))
        p.setPen(Qt.white)
        p.drawText(P(210-offset,60),tr.title)
    else:
        label(p,R(210,37,214,29),tr.title,20,700)
    p.restore()
    label(p,R(211,65,211,23),tr.artist or b.source(),15,500,color("white",.79))
    seekable=tr.seek and tr.duration>0
    actions=(("heart",219,True),("prev",262,tr.prev or seekable),("toggle",316,tr.native),
             ("next",369,tr.next or seekable),("search",411,True))
    liked=b.is_favorite()
    for key,x,enabled in actions:
        if enabled:
            card.hit[key]=R(x-19,90,38,47)
        icon(p,key,x,113,enabled,key==card.hover,liked,tr.playing)
    pos=card.drag*tr.duration if card.drag is not None else tr.elapsed()
    ratio=min(1,pos/tr.duration) if tr.duration else 0
    p.setPen(Qt.NoPen)
    p.setBrush(color("white",.29))
    p.drawRoundedRect(R(19,153,402,3.5),1.75,1.75)
    p.setBrush(Qt.white)
    if ratio:
        p.drawRoundedRect(R(19,153,max(3.5,402*ratio),3.5),1.75,1.75)
    if seekable:
        card.hit["seek"]=R(13,141,414,25)
        if card.hover=="seek" or card.drag is not None:
            p.drawEllipse(P(19+402*ratio,154.75),5,5)
    label(p,R(19,161,135,23),clock_text(pos),13,500,color("white",.83))
    p.setPen(color("white",.83))
    p.drawText(R(290,161,131,23),Qt.AlignRight|Qt.AlignVCenter,clock_text(tr.duration) if tr.duration else "–:––")
