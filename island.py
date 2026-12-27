import os
import json
from urllib.parse import quote
from datetime import date
from collections import deque
from hashlib import sha256
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/".deps"))
import ctypes
import logging
from logging.handlers import RotatingFileHandler
from math import sin, exp
from time import monotonic as now

def startup_failure(kind, error, tb):
    logging.error("HeiuNG startup failed", exc_info=(kind, error, tb))
    if "--update-result" not in sys.argv:
        ctypes.windll.user32.MessageBoxW(None,
            f"HeiuNG chưa mở được.\n\n{kind.__name__}: {str(error)[:360]}\n\n"
            f"Nhật ký: {ROOT / 'HeiuNG.log'}", "HeiuNG", 0x10)

if __name__=="__main__":
    sys.excepthook=startup_failure
    logging.basicConfig(level=logging.WARNING,handlers=[RotatingFileHandler(
        ROOT/"HeiuNG.log",maxBytes=128000,backupCount=1,encoding="utf8")])
    logging.getLogger("startup").setLevel(logging.INFO)
    logging.getLogger("startup").info("Loading HeiuNG")

from PySide6.QtWidgets import QApplication,QWidget,QMenu,QSystemTrayIcon,QFileDialog,QMessageBox,QInputDialog
from PySide6.QtCore import Qt,QTimer,QSettings,QUrl,QPoint
from PySide6.QtGui import QIcon,QCursor,QDesktopServices,QImageReader
from scenes import *
from controls import player
from media import Media, Track, Sound, matching
from desktop import Dock,fullscreen,on_top,animations
from lyrics import Lyrics,FORMATS
from extras import Mixer,SleepTimer,anchor,pin,restore,limit
from hub import Hub

FLAGS=Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus
QImageReader.setAllocationLimit(32)

def layer(w,h,dpr):
    pix=QPixmap(round(w*dpr),round(h*dpr))
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.transparent)
    return pix

def smooth(p):
    p.setRenderHints(QPainter.Antialiasing|QPainter.TextAntialiasing|QPainter.SmoothPixmapTransform)

def cover(p,art,r,radius):
    p.save()
    p.setClipPath(rounded(r,radius),Qt.IntersectClip)
    s=min(art.width(),art.height())
    p.drawPixmap(r,art,R((art.width()-s)/2,(art.height()-s)/2,s,s))
    p.restore()

def draw_meter(p,x,y,t,power,play,idle):
    p.setPen(Qt.NoPen)
    p.setBrush(color("white",.98))
    for i,base in enumerate((4,9,14,8,5)):
        h=base + 1.6*sin(t*2.5+i*1.6) if idle else 3
        if play:
            h=3+(base*.47+power*13)*(.65+.35*sin(t*(9+i)+i*2))
        p.drawRoundedRect(R(x+i*4,y-h/2,2.55,h),1.25,1.25)

def progress(p,r,ratio,ink):
    p.setPen(Qt.NoPen)
    p.setBrush(color("white",.24))
    p.drawRoundedRect(r,2,2)
    if ratio>0:
        p.setBrush(QColor(ink))
        p.drawRoundedRect(R(r.x(),r.y(),max(r.height(),r.width()*min(1,ratio)),r.height()),2,2)

class Surface(QWidget):
    def __init__(self):
        super().__init__(None, FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.cache_id=None

    def backdrop(self,p,index,panel=False):
        key=(index,self.width(),self.height(),self.devicePixelRatioF())
        if self.cache_id!=key:
            self.background=layer(*key[1:])
            q=QPainter(self.background)
            smooth(q)
            landscape(q,self.width(),self.height(),index,panel)
            q.end()
            self.cache_id=key
        p.drawPixmap(0,0,self.background)

class Card(Surface):
    def __init__(self,bar):
        super().__init__()
        self.bar=bar
        self.resize(440,192)
        self.drag=None
        self.title_start=now()
        self.amount=0
        self.target=0
        self.hit={}
        self.hover=""
        self.setAccessibleName("HeiuNG · Điều khiển nhạc")

    def show_card(self):
        self.target=1
        if not self.isVisible():
            self.title_start=now()
            self.move(anchor(self,self.bar))
            self.show()
            on_top(self)

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            smooth(p)
            self.draw(p)
        finally:
            p.end()

    def draw(self,p):
        b=self.bar
        tr=b.track
        self.hit={}
        w,h=self.width(),self.height()
        if not b.reduce:
            p.translate(0,h)
            p.scale(.95+.05*self.amount,.95+.05*self.amount)
            p.translate(0,-h)
        edge=rounded(R(.5,.5,w-1,h-1),28)
        p.setClipPath(edge)
        self.backdrop(p,b.theme,True)
        live(p,w,h,b.theme,b.phase,b.power,True)
        tint(p,w,h,b.accent)
        if tr.title:
            vinyl(p,165,65,31,b.angle,b.art,b.accent or THEMES[b.theme][5])
            player(self,p)
        else:
            label(p,R(210,24,211,34),"HeiuNG",24,700)
            label(p,R(211,58,211,22),"Chưa phát nhạc",14,500,color("white",.80))
            for i,name in enumerate(("YouTube","Spotify")):
                x=209+i*109
                r=R(x,91,102,35)
                self.hit[name]=r
                p.setPen(QPen(color("white",.20),1))
                p.setBrush(color("white",.22 if self.hover==name else .105))
                p.drawRoundedRect(r,14,14)
                label(p,r,name,13,600,"white",True)
            label(p,R(18,148,167,30),THEMES[b.theme][0],13,500,color("white",.86))
            for i,theme in enumerate(THEMES):
                x=292+39*i
                self.hit[str(i)]=R(x-16,146,32,32)
                g=QLinearGradient(x-7,155,x+7,169)
                g.setColorAt(0,QColor(theme[1]))
                g.setColorAt(1,QColor(theme[3]))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                p.drawEllipse(P(x,162),9,9)
                if i==b.theme or self.hover==str(i):
                    p.setPen(QPen(color("white",1 if i==b.theme else .55),1.25))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(P(x,162),12,12)
        p.setClipping(False)
        p.setPen(QPen(color("white",.22),1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(edge)

    def item(self,pt):
        return next((k for k,v in self.hit.items() if v.contains(pt)),"")

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton and self.item(e.position())=="seek":
            self.drag=max(0,min(1,(e.position().x()-19)/402))
            self.update()

    def mouseMoveEvent(self,e):
        if self.drag is not None:
            self.drag=max(0,min(1,(e.position().x()-19)/402))
        self.hover=self.item(e.position())
        self.setCursor(Qt.PointingHandCursor if self.hover else Qt.ArrowCursor)
        self.update()

    def mouseReleaseEvent(self,e):
        if e.button()!=Qt.LeftButton:
            return
        if self.drag is not None:
            self.drag=None
            self.bar.send("seek",min(1,max(0,(e.position().x()-19)/402))*self.bar.track.duration)
            self.update()
            return
        k=self.item(e.position())
        if k.isdigit():
            self.bar.choose(int(k))
        elif k in ("YouTube","Spotify"):
            QDesktopServices.openUrl(QUrl("https://www.youtube.com/" if k=="YouTube" else "https://open.spotify.com/"))
        elif k=="heart":
            self.bar.toggle_favorite()
        elif k=="search":
            self.bar.search(self.bar.entry())
        elif k in ("prev","next") and not getattr(self.bar.track,k):
            tr=self.bar.track
            self.bar.send("seek",max(0,min(tr.duration,tr.elapsed()+(-10 if k=="prev" else 10))))
        elif k in ("prev","next","toggle"):
            self.bar.send(k)

    def wheelEvent(self,e):
        self.bar.wheelEvent(e)


class Island(Surface):
    def __init__(self):
        super().__init__()
        self.setAccessibleName("HeiuNG · Nhạc trên thanh tác vụ")
        self.settings=QSettings(str(ROOT/"preferences.ini"),QSettings.IniFormat)
        self.favorites=json.loads(self.settings.value("favorites","[]"))
        self.theme=self.settings.value("theme",0,type=int)%4
        self.seasonal=self.settings.value("seasonal",True,type=bool)
        if self.seasonal:
            self.theme=((date.today().month-2)%12)//3
        self.auto_color=self.settings.value("color",True,type=bool)
        self.accent=None
        self.angle=0
        self.floating=self.settings.value("floating",False,type=bool)
        self.press=None
        self.moving=False
        self.dock_rect=None
        self.last_layout=None
        self.layout_watch=QTimer(self)
        self.layout_watch.setInterval(1800)
        self.layout_watch.timeout.connect(self.check_layout)
        self.mixer=None
        self.sleep=SleepTimer(self)
        self.lyrics=Lyrics(ROOT/"lyrics")
        self.lyric_key=None
        self.queued_file=None
        self.highlight=None
        self.delay=0
        self.buffer=deque(maxlen=600)
        self.setAcceptDrops(True)
        self.reduce=self.settings.value("reduce",False,type=bool) or not animations()
        self.phase=self.power=self.leave_at=self.enter_at=self.notice_end=0
        self.info=self.line=self.old=""
        self.changed=self.last=now()
        self.art=QPixmap()
        self.track=Track()
        self.media=Media()
        self.media.update.connect(self.receive)
        self.media.message.connect(self.notify)
        self.sound=Sound()
        self.card=Card(self)
        self.dock=Dock()
        self.dock.layout.connect(self.place)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.frame)
        self.resize(176,38)
        self.tray=None
        self.hub=Hub(self)

    def start(self):
        self.tray=QSystemTrayIcon(QIcon(str(ROOT/"HeiuNG.ico")),self)
        self.tray.setToolTip("HeiuNG · Nhấp để mở Tiện ích")
        self.tray.activated.connect(lambda reason: self.menu() if reason==QSystemTrayIcon.Context
                                   else self.hub.show() if reason==QSystemTrayIcon.Trigger else None)
        self.tray.show()
        self.media.start()
        self.hub.start()
        self.dock.start()
        self.layout_watch.start()
        self.timer.start(45)

    def check_layout(self):
        # Explorer can be late, unavailable or blocked in UI Automation.
        if self.last_layout is None or now()-self.last_layout>4:
            self.place(0,0,0)

    def reveal(self):
        if self.hub.panel and self.hub.panel.isVisible():
            self.hub.panel.raise_()
            self.hub.panel.activateWindow()
            return
        self.place(*(self.dock_rect or (0,0,0)))
        self.hub.show()

    def apply_width(self):
        if getattr(self,"room",176)<56 or self.moving:
            return
        wanted=334 if self.track.title or self.hub.event else 176
        self.resize(min(wanted,getattr(self,"room",176)),self.height())
        if self.floating and self.press is None:
            restore(self)

    def place(self,top,height,start):
        self.dock_rect=(top,height,start)
        self.last_layout=now()
        if self.seasonal:
            self.theme=((date.today().month-2)%12)//3
        if self.press is not None:
            return
        if self.floating:
            self.room=334
            self.resize(334 if self.track.title or self.hub.event else 176,38)
            screen=restore(self)
            if screen==QApplication.primaryScreen() and fullscreen():
                self.hide()
                self.card.hide()
                return
            if not self.isVisible():
                self.show()
            on_top(self)
            return
        screen=QApplication.primaryScreen()
        dpr=screen.devicePixelRatio()
        self.room=int(start/dpr)-22
        if fullscreen():
            self.hide()
            self.card.hide()
            return
        h=min(38,round(height/dpr)-8)
        if self.room<56 or h<24 or top<=0 or top/dpr>=screen.geometry().height():
            # Temporary fallback, preserve the user's docking preference.
            self.room=334
            self.resize(334 if self.track.title or self.hub.event else 176,38)
            area=screen.availableGeometry()
            self.move(area.left()+11,area.bottom()-self.height()-10)
        else:
            self.resize(min(334 if self.track.title or self.hub.event else 176,self.room),h)
            self.move(11,round((top+height/2)/dpr-h/2))
        if not self.isVisible():
            self.show()
        on_top(self)

    def choose(self,i):
        self.seasonal=i<0
        if self.seasonal:
            i=((date.today().month-2)%12)//3
        self.settings.setValue("seasonal",self.seasonal)
        self.theme=i
        self.settings.setValue("theme",i)
        self.settings.sync()
        self.update()
        self.card.update()

    def entry(self):
        spotify="spotify" in (self.source()+self.track.source).lower()
        return [self.track.title,self.track.artist,spotify]

    def is_favorite(self):
        return any(row[:2]==[self.track.title,self.track.artist] for row in self.favorites)

    def toggle_favorite(self):
        item=self.entry()
        if self.is_favorite():
            self.favorites=[row for row in self.favorites if row[:2]!=item[:2]]
        else:
            self.favorites.insert(0,item)
        self.settings.setValue("favorites",json.dumps(self.favorites,ensure_ascii=False))
        self.settings.sync()
        self.card.update()

    def search(self,item):
        home="https://open.spotify.com/search/" if item[2] else "https://www.youtube.com/results?search_query="
        QDesktopServices.openUrl(QUrl(home+quote(" ".join(item[:2]).strip(),safe="")))

    def send(self,action,value=None):
        name={"toggle":"toggle_play_pause","prev":"skip_previous","next":"skip_next"}.get(action,action)
        self.media.commands.put((name,value))

    def notify(self,text):
        self.info=text
        self.notice_end=now()+1.3
        self.frame()

    def receive(self,track):
        key=(track.title,track.artist)
        if self.lyric_key!=key:
            self.lyric_key=key
            self.buffer.clear()
            self.angle=0
            self.lyrics.reset()
            self.delay=self.settings.value(self.song_setting("delay"),0,type=int)
            self.reload_lyrics()
        if self.track.title!=track.title:
            self.card.title_start=now()
            self.card.drag=None
        if self.track.art!=track.art:
            self.art=QPixmap()
            if track.art:
                self.art.loadFromData(track.art)
            self.accent=palette(self.art) if self.auto_color else None
        changed=bool(track.title)!=bool(self.track.title)
        self.track=track
        if changed:
            self.apply_width()
        self.frame()

    def source(self):
        stamp,title,line,site,artist=self.media.caption
        if now()-stamp<5 and matching(title,self.track.title):
            return site
        return "Spotify" if "spotify" in self.track.source.lower() else "Đang phát trên Windows"

    def text(self):
        self.highlight=None
        if now()<self.notice_end:
            return self.info
        if self.lyrics.path:
            line,self.highlight=self.lyrics.at(self.track.elapsed()-self.delay/1000)
            return line or self.track.title or "HeiuNG"
        stamp,title,line,site,artist=self.media.caption
        if matching(title,self.track.title):
            if not self.buffer or stamp>self.buffer[-1][0]:
                self.buffer.append((stamp,line))
            target=now()-max(0,self.delay)/1000
            for ts,caption in reversed(self.buffer):
                if ts<=target:
                    if caption and target-ts<4:
                        return caption
                    break
        return self.track.title or "HeiuNG"

    def frame(self):
        t=now()
        dt=min(.14,t-self.last)
        self.last=t
        if not self.isVisible():
            self.timer.setInterval(220)
            return
        card=self.card
        if card.isVisible() and self.dock_rect and not self.moving:
            new_pos=anchor(card,self)
            if card.pos()!=new_pos:
                card.move(new_pos)
        pt=QCursor.pos()
        inside=self.geometry().contains(pt)
        blocked=self.hub.event or (self.hub.panel and self.hub.panel.isVisible())
        if inside and not blocked and self.press is None and not QApplication.activePopupWidget() and not QApplication.activeModalWidget():
            if not self.enter_at:
                self.enter_at=t
            if t-self.enter_at>.25:
                card.show_card()
        else:
            self.enter_at=0
        if card.drag is not None or inside or (card.isVisible() and card.geometry().contains(pt)):
            self.leave_at=t
        elif t-self.leave_at>.28:
            card.target=0
        if card.isVisible():
            card.amount=card.target+(card.amount-card.target)*exp(-24*dt)
            if abs(card.amount-card.target)<.012:
                card.amount=card.target
            card.setWindowOpacity(card.amount)
            if card.amount==0:
                card.hide()
            else:
                card.update()
        value=self.text()
        if value!=self.line:
            self.old,self.line,self.changed=self.line,value,t
        if not self.reduce:
            self.phase+=dt
            if self.track.playing:
                self.angle=(self.angle+dt*42)%360
            lvl=self.sound.level() if self.track.playing else 0
            self.power=max(lvl,self.power*exp(-8*dt))
        quick=((self.track.playing or self.hub.event) and not self.reduce) or t-self.changed<.3 or card.amount!=card.target
        self.timer.setInterval(31 if quick else (110 if self.reduce else 68))
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            smooth(p)
            self.draw(p)
        finally:
            p.end()

    def draw(self,p):
        w,h=self.width(),self.height()
        tr=self.track
        edge=rounded(R(.5,.5,w-1,h-1),h/2)
        p.setClipPath(edge)
        self.backdrop(p,self.theme)
        live(p,w,h,self.theme,self.phase,self.power)
        tint(p,w,h,self.accent)
        if self.hub.event:
            self.hub.draw(p,w,h)
            return
        focused=self.hub.focus.active() and w>152
        hovering=self.underMouse()
        if tr.title:
            vinyl(p,h/2+2,h/2,h/2-2,self.angle,self.art,self.accent or THEMES[self.theme][5])
        if focused:
            label(p,R(w-55,0,50,h),self.hub.focus.text(),13,700,"#91f1d6" if self.hub.focus.end else "#ffd5a2",True)
        elif hovering and w>103:
            p.setPen(Qt.NoPen)
            p.setBrush(Qt.white)
            for i in range(4):
                p.drawRoundedRect(R(w-31+8*(i%2),h/2-7+8*(i//2),5.6,5.6),1.6,1.6)
        elif w>103:
            draw_meter(p,w-33,h/2,self.phase,self.power,tr.playing,not tr.title)
        left=(h+7 if tr.title else (53 if focused else 65)) if w>145 else 39
        right=w-(57 if focused else 43 if w>103 else 9)
        if right-left>25:
            p.save()
            p.setClipRect(R(left,1,right-left,h-2),Qt.IntersectClip)
            elapsed=now()-self.changed
            u=max(0,1-elapsed/.21)**3
            active=bool(tr.title) or now()<self.notice_end
            p.setFont(font(14 if active else 16,600 if active else 700))
            fm=QFontMetricsF(p.font())
            cy=h/2-(2 if tr.duration else 0)
            for text,shift,alpha in ((self.old,u-1,u),(self.line,u,1-u)):
                if not text or alpha<.005:
                    continue
                diff=fm.horizontalAdvance(text)-(right-left)
                scroll=0
                karaoke=self.highlight if text==self.line else None
                if diff>0 and karaoke is not None:
                    scroll=max(0,min(diff,fm.horizontalAdvance(text[:karaoke])-(right-left)*.75))
                elif diff>0 and not self.reduce:
                    speed=48 if text!=tr.title else 31
                    scroll=min(diff,max(0,(elapsed%(diff/speed+3)-1.15)*speed))
                elif diff>0:
                    text=fm.elidedText(text,Qt.ElideRight,right-left)
                y=cy+(fm.ascent()-fm.descent())*.5+(0 if self.reduce else 12*shift)
                p.setPen(color("white",alpha*(.45 if karaoke is not None else 1)))
                p.drawText(P(left-scroll,y),text)
                if karaoke is not None:
                    p.setPen(color("#fffad9",alpha))
                    p.drawText(P(left-scroll,y),text[:karaoke])
            if tr.duration:
                progress(p,R(left,h-7,right-left,2.25),tr.elapsed()/tr.duration,"#fff4ef")
            p.restore()
        p.setClipping(False)
        p.setPen(QPen(color("white",.22),1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(edge)

    def song_setting(self,prop):
        key=json.dumps(self.lyric_key,ensure_ascii=False).encode()
        return "tracks/"+sha256(key).hexdigest()+"/"+prop

    def reload_lyrics(self):
        if not self.lyric_key or not self.lyric_key[0]:
            return
        saved=self.settings.value(self.song_setting("path"),"")
        try:
            if self.queued_file:
                path=self.queued_file
                self.queued_file=None
                self.lyrics.load(path)
                self.settings.setValue(self.song_setting("path"),str(path))
                self.settings.sync()
            elif saved=="-":
                return
            elif saved and Path(saved).is_file():
                self.lyrics.load(saved)
            else:
                self.lyrics.find(*self.lyric_key)
        except (OSError,ValueError):
            self.lyrics.reset()
            self.notify("Lỗi tệp lời")

    def import_lyrics(self,path=None):
        key=self.lyric_key
        if not path:
            path,_=QFileDialog.getOpenFileName(None,"Chọn tệp lời",str(self.lyrics.folder),
                                               "Lời và phụ đề (*.lrc *.srt *.vtt)")
        if not path:
            return
        if key!=self.lyric_key:
            self.notify("Bài đã đổi. Chọn lại")
            return
        try:
            self.lyrics.load(path)
        except (OSError,ValueError) as err:
            QMessageBox.warning(None,"HeiuNG · Không đọc được tệp",str(err))
            return
        if not self.track.title:
            self.queued_file=path
            self.lyrics.reset()
            self.notify("Cho bài tới")
        else:
            self.settings.setValue(self.song_setting("path"),str(path))
            self.settings.sync()
            self.notify("Đã gắn lời")

    def clear_lyrics(self):
        self.queued_file=None
        self.lyrics.reset()
        if self.track.title:
            self.settings.setValue(self.song_setting("path"),"-")
            self.set_delay(0)

    def set_delay(self,ms):
        self.delay=max(-30000 if self.lyrics.path else 0,min(ms,30000))
        self.settings.setValue(self.song_setting("delay"),self.delay)
        self.settings.sync()
        self.notify("Lời %+.2f s"%(self.delay/1000))

    def custom_delay(self):
        key=self.lyric_key
        value,ok=QInputDialog.getInt(None,"HeiuNG · Căn lời","Mili giây (âm là sớm, dương là trễ)" if self.lyrics.path
                                     else "Độ trễ dòng trực tiếp (mili giây)",self.delay,-30000 if self.lyrics.path else 0,30000,100)
        if ok and key==self.lyric_key:
            self.set_delay(value)

    def dragEnterEvent(self,e):
        urls=e.mimeData().urls()
        if urls and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).suffix.lower() in FORMATS:
            e.acceptProposedAction()

    def dropEvent(self,e):
        self.import_lyrics(e.mimeData().urls()[0].toLocalFile())
        e.acceptProposedAction()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.press=e.globalPosition().toPoint(),e.position().toPoint()
            self.moving=False

    def mouseMoveEvent(self,e):
        if not self.press:
            return
        pos=e.globalPosition().toPoint()
        start,offset=self.press
        if not self.moving and (pos-start).manhattanLength()<QApplication.startDragDistance():
            return
        self.moving=True
        self.card.hide()
        self.setCursor(Qt.ClosedHandCursor)
        screen=QApplication.screenAt(pos) or self.screen()
        self.move(limit(pos-offset,self.size(),screen))

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.RightButton:
            self.menu()
        elif e.button()==Qt.MiddleButton:
            self.hub.show()
        elif e.button()==Qt.LeftButton:
            self.press=None
            if self.moving:
                self.moving=False
                self.setCursor(Qt.PointingHandCursor)
                screen=QApplication.screenAt(e.globalPosition().toPoint()) or self.screen()
                pin(self,self.pos(),screen)
                return
            if self.hub.event:
                self.hub.activate()
            elif self.width()>103 and e.position().x()>=self.width()-(57 if self.hub.focus.active() else 41):
                self.hub.show(1 if self.hub.focus.active() else 0)
            elif self.track.title:
                self.send("toggle")
            else:
                self.card.show_card()

    def wheelEvent(self,e):
        try:
            if e.angleDelta().y():
                self.notify("Âm lượng  %d%%"%self.sound.change(.02*e.angleDelta().y()/120))
        except Exception:
            self.notify("Không có loa")

    def reset_position(self):
        self.floating=False
        self.settings.setValue("floating",False)
        self.settings.sync()
        if self.dock_rect:
            self.place(*self.dock_rect)

    def show_mixer(self):
        if self.mixer is None:
            self.mixer=Mixer()
        self.mixer.populate()
        self.mixer.move(limit(anchor(self.mixer,self),self.mixer.size(),self.screen()))
        self.mixer.show()
        self.mixer.raise_()
        self.mixer.activateWindow()

    def set_color(self,enabled):
        self.auto_color=enabled
        self.accent=palette(self.art) if enabled else None
        self.settings.setValue("color",enabled)
        self.settings.sync()

    def menu(self):
        self.card.hide()
        self.card.target=self.card.amount=0
        m=QMenu()
        m.setStyleSheet("""QMenu{background:#211f31;color:white;padding:6px;border:1px solid #49435c;border-radius:10px;}
        QMenu::item{padding:7px 21px;border-radius:5px;}QMenu::item:selected{background:#544873;}
        QMenu::separator{height:1px;background:#443d56;margin:5px;}""")
        m.addAction("Tiện ích · Thiết bị",lambda:self.hub.show(0))
        m.addAction("Pomodoro",lambda:self.hub.show(1))
        m.addAction("Lịch sử Clipboard",lambda:self.hub.show(2))
        m.addAction("Cập nhật HeiuNG",lambda:self.hub.show(3))
        m.addSeparator()
        backgrounds=m.addMenu("Hà Nội · "+THEMES[self.theme][0])
        for i,name in [(-1,"Tự đổi theo mùa")]+[(i,theme[0]) for i,theme in enumerate(THEMES)]:
            a=backgrounds.addAction(name)
            a.setCheckable(True)
            a.setChecked(i==(-1 if self.seasonal else self.theme))
            a.triggered.connect(lambda checked=False,i=i:self.choose(i))
        backgrounds.addSeparator()
        accent=backgrounds.addAction("Hòa màu ảnh bìa")
        accent.setCheckable(True)
        accent.setChecked(self.auto_color)
        accent.triggered.connect(self.set_color)
        words=m.addMenu("Lời và phụ đề")
        words.addAction("Chọn tệp cho bài này…" if self.track.title else "Chọn tệp cho bài sắp phát…",
                        lambda:self.import_lyrics())
        words.addAction("Mở thư mục lời",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.lyrics.folder))))
        if self.lyrics.path or self.queued_file:
            words.addAction("Bỏ gắn · "+Path(self.lyrics.path or self.queued_file).name,self.clear_lyrics)
        if self.track.title:
            words.addSeparator()
            words.addAction("Căn lời · %+.2f s…"%(self.delay/1000),self.custom_delay)
            words.addAction("Sớm hơn 0,2 giây",lambda:self.set_delay(self.delay-200)).setEnabled(bool(self.lyrics.path or self.delay>0))
            words.addAction("Trễ hơn 0,2 giây",lambda:self.set_delay(self.delay+200))
            words.addAction("Đặt lại",lambda:self.set_delay(0))
        m.addAction("Âm lượng từng ứng dụng…",self.show_mixer)
        seconds=self.sleep.remaining()
        sleep=m.addMenu("Hẹn dừng nhạc"+(" · %d:%02d"%divmod(seconds,60) if seconds else ""))
        for minutes in (15,30,60):
            sleep.addAction(str(minutes)+" phút",lambda checked=False,n=minutes:self.sleep.start(n))
        if seconds:
            sleep.addAction("Hủy hẹn",lambda:self.sleep.start(0))
        where=m.addMenu("Vị trí")
        where.addAction("Về góc trái Taskbar",self.reset_position)
        for i,screen in enumerate(QApplication.screens(),1):
            where.addAction(f"Màn hình {i} · {screen.name()}",lambda checked=False,s=screen:
                            pin(self,s.availableGeometry().topLeft()+QPoint(18,18),s))
        m.addSeparator()
        if self.favorites:
            saved=m.addMenu("Yêu thích · Tìm lại")
            for item in self.favorites:
                action=saved.addAction(item[0][:60].replace("&","&&"))
                action.triggered.connect(lambda checked=False,item=item:self.search(item))
            m.addSeparator()
        reduce=m.addAction("Giảm chuyển động")
        reduce.setCheckable(True)
        reduce.setChecked(self.reduce)
        startup=m.addAction("Mở cùng Windows")
        startup.setCheckable(True)
        startup.setChecked(start_file().exists())
        m.addSeparator()
        quit_action=m.addAction("Thoát HeiuNG")
        result=m.exec(QCursor.pos())
        if result==quit_action:
            QApplication.quit()
        elif result==reduce:
            self.reduce=reduce.isChecked()
            self.settings.setValue("reduce",self.reduce)
            self.settings.sync()
        elif result==startup:
            autorun(startup.isChecked())

def start_file():
    return Path(os.environ["APPDATA"])/"Microsoft/Windows/Start Menu/Programs/Startup/HeiuNG.lnk"

def autorun(enabled):
    file=start_file()
    if enabled:
        import shutil
        shutil.copyfile(ROOT/"HeiuNG.lnk",file)
    else:
        file.unlink(missing_ok=True)

def main():
    k=ctypes.windll.kernel32
    k.CreateMutexW.restype=ctypes.c_void_p
    k.CreateEventW.restype=ctypes.c_void_p
    event=ctypes.c_void_p(k.CreateEventW(None,False,False,"Local\\HeiuNGIslandShow_V1"))
    handle=k.CreateMutexW(None,False,"Local\\HeiuNGIslandPlayer_V1")
    if not handle:
        raise ctypes.WinError()
    if k.GetLastError()==183:
        if event and "--update-result" not in sys.argv:
            k.SetEvent(event)
        return
    app=QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("HeiuNG")
    app.setWindowIcon(QIcon(str(ROOT/"HeiuNG.ico")))
    bar=Island()
    bar.start()
    if event:
        show_timer=QTimer(bar)
        show_timer.timeout.connect(lambda: bar.reveal() if k.WaitForSingleObject(event,0)==0 else None)
        show_timer.start(450)
    logging.getLogger("startup").info("HeiuNG ready, tray available: %s",QSystemTrayIcon.isSystemTrayAvailable())
    sys.excepthook=lambda *args: logging.error("HeiuNG exception",exc_info=args)
    app.exec()
    bar.hub.stop()
    bar.dock.stopping=bar.media.stopping=True
    bar.tray.hide()

if __name__=="__main__":
    try:
        main()
    except Exception:
        startup_failure(*sys.exc_info())
        sys.exit(76)
