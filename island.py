import os
from dataclasses import replace
from datetime import date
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
    logging.error("Kenamic startup failed", exc_info=(kind, error, tb))
    if "--update-result" not in sys.argv:
        ctypes.windll.user32.MessageBoxW(None,
            f"Kenamic chưa mở được.\n\n{kind.__name__}: {str(error)[:360]}\n\n"
            f"Nhật ký: {ROOT / 'Kenamic.log'}", "Kenamic", 0x10)

if __name__=="__main__":
    sys.excepthook=startup_failure
    logging.basicConfig(level=logging.WARNING,handlers=[RotatingFileHandler(
        ROOT/"Kenamic.log",maxBytes=128000,backupCount=1,encoding="utf8")])
    logging.getLogger("startup").setLevel(logging.INFO)
    logging.getLogger("startup").info("Loading Kenamic")

from PySide6.QtWidgets import QApplication,QWidget,QSystemTrayIcon
from PySide6.QtCore import Qt,QTimer,QSettings,QPoint
from PySide6.QtGui import QIcon,QCursor,QImageReader,QImage,QPixmapCache
from scenes import *
from controls import player
from media import Media, Track, Sound, matching
from desktop import Dock,TrayWatch,fullscreen,on_top,above_tray,animations,taskbar_light
from extras import Mixer,SleepTimer,ContextMenu,anchor,pin,restore,limit
from hub import Hub
from air import draw_weather_icon, aqi_meta
import wincom

FLAGS=Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus
QImageReader.setAllocationLimit(16)

def layer(w,h,dpr):
    pix=QPixmap(round(w*dpr),round(h*dpr))
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.transparent)
    return pix

_SMOOTH=QPainter.Antialiasing|QPainter.TextAntialiasing|QPainter.SmoothPixmapTransform
_IDLE_INK=color("white",.64)
_IDLE_INK_LIGHT=color("#141923",.56)
_NO_PEN=Qt.NoPen

def smooth(p):
    p.setRenderHints(_SMOOTH)

def cover(p,art,r,radius):
    p.save()
    p.setClipPath(rounded(r,radius),Qt.IntersectClip)
    s=min(art.width(),art.height())
    p.drawPixmap(r,art,R((art.width()-s)/2,(art.height()-s)/2,s,s))
    p.restore()

def draw_meter(p,x,y,t,power,play,idle,ink=None):
    p.setPen(_NO_PEN)
    p.setBrush(ink if ink is not None else color("white",.98))
    for i,base in enumerate((4,8,12,7,4.5)):
        h=base + 1.2*sin(t*2.5+i*1.6) if idle else 3
        if play:
            h=3+(base*.42+power*11)*(.65+.35*sin(t*(9+i)+i*2))
        p.drawRoundedRect(R(x+i*3.8,y-h/2,2.2,h),1.1,1.1)

def progress(p,r,ratio,ink,track=None):
    p.setPen(Qt.NoPen)
    p.setBrush(track if track is not None else color("white",.24))
    p.drawRoundedRect(r,r.height()/2,r.height()/2)
    if ratio>0:
        p.setBrush(QColor(ink))
        p.drawRoundedRect(R(r.x(),r.y(),max(r.height(),r.width()*min(1,ratio)),r.height()),r.height()/2,r.height()/2)

class Surface(QWidget):
    def __init__(self):
        super().__init__(None, FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.cache_id=None

    def backdrop(self,p,index,panel=False,docked=False,playing=False,light=False):
        dpr=self.devicePixelRatioF()
        key=(index,self.width(),self.height(),dpr,panel,docked,playing,light)
        if self.cache_id!=key:
            self.background=layer(self.width(),self.height(),dpr)
            q=QPainter(self.background)
            smooth(q)
            if panel:
                if light:
                    q.fillRect(R(0,0,self.width(),self.height()),color("#f4f6fa",.96))
                    dissolved_panorama(q,self.width(),self.height(),index,dpr,base_alpha=0.82,light=True)
                    q.fillRect(R(0,0,self.width(),self.height()),gradient(0,0,0,self.height(),color("white",.45),color("white",0),color("#0f172a",.04)))
                else:
                    q.fillRect(R(0,0,self.width(),self.height()),color("#1c1e22",.93))
                    dissolved_panorama(q,self.width(),self.height(),index,dpr,base_alpha=0.90)
                    q.fillRect(R(0,0,self.width(),self.height()),gradient(0,0,0,self.height(),color("white",.04),color("white",0),color("black",.14)))
            else:
                taskbar_backdrop(q,self.width(),self.height(),index,dpr,docked,playing,light=light)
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
        self.setAccessibleName(f"{bar.brand} · Điều khiển nhạc")

    def show_card(self):
        self.target=1
        if not self.isVisible():
            if self.bar.docked and self.bar.isVisible() and not above_tray(self.bar):
                on_top(self.bar)
            self.title_start=now()
            self.move(anchor(self,self.bar))
            self.show()
            on_top(self)

    def hideEvent(self,e):
        self.background=None
        self.cache_id=None
        super().hideEvent(e)

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            smooth(p)
            self.draw(p)
        finally:
            p.end()

    def draw(self,p):
        b=self.bar
        light=bool(getattr(b,"light",False))
        tr=b.track
        self.hit={}
        w,h=self.width(),self.height()
        if not b.reduce:
            p.translate(0,h)
            p.scale(.95+.05*self.amount,.95+.05*self.amount)
            p.translate(0,-h)
        edge=rounded(R(.5,.5,w-1,h-1),12)
        p.setClipPath(edge)
        self.backdrop(p,b.theme,True,light=light)
        live(p,w,h,b.theme,b.phase,b.power,True,light=light)
        tint(p,w,h,b.accent,light=light)
        if tr.title:
            vinyl(p,165,65,31,b.angle,b.art,b.accent or THEMES[b.theme][5])
            player(self,p)
        else:
            reading=b.hub.air.reading
            today=date.today()
            weekday=("Thứ Hai","Thứ Ba","Thứ Tư","Thứ Năm","Thứ Sáu","Thứ Bảy","Chủ nhật")[today.weekday()]
            top=14 if reading else 27
            ink=QColor(LIGHT_ACCENTS[b.theme]) if light else QColor(THEMES[b.theme][1]).lighter(135)
            main_ink="#141923" if light else "#ffffff"
            body_ink=color("#141923",.82) if light else color("white",.90)
            sub_ink=color("#141923",.68) if light else color("white",.76)
            label(p,R(211,top,210,22),f"{weekday}, {today.day} tháng {today.month}",13,600,ink)
            label(p,R(210,top+22,212,39),b.brand,27,700,main_ink)
            if reading is not None:
                draw_weather_icon(p,220,92,reading.icon,18,light=light)
                label(p,R(237,80,185,24),f"{reading.temp}°C  ·  Độ ẩm {reading.humidity}%",14,500,body_ink)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(aqi_meta(reading.aqius,light)[0]))
                p.drawEllipse(P(220,117),4,4)
                label(p,R(237,105,185,24),f"AQI {reading.aqius}  ·  {reading.city}",14,500,body_ink)
                self.hit["air"]=R(206,79,216,52)
            else:
                label(p,R(211,top+63,211,24),"Chưa phát nhạc",15,500,sub_ink)
            label(p,R(18,148,167,30),THEMES[b.theme][0],13,500,color("#141923",.78) if light else color("white",.86))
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
                    ring_c=color("#141923",.85 if i==b.theme else .45) if light else color("white",1 if i==b.theme else .55)
                    p.setPen(QPen(ring_c,1.25))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(P(x,162),12,12)
        p.setClipping(False)
        p.setPen(QPen(color("#0f172a",.13) if light else color("white",.13),1))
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
        elif k=="air":
            self.bar.hub.show(1)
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
        self.settings=QSettings(str(ROOT/"preferences.ini"),QSettings.IniFormat)
        self.brand=clean_name(self.settings.value("name",APP_NAME,type=str))
        self.setAccessibleName(f"{self.brand} · Nhạc trên thanh tác vụ")
        self.theme=self.settings.value("theme",0,type=int)%4
        self.light=taskbar_light()
        self.seasonal=self.settings.value("seasonal",True,type=bool)
        if self.seasonal:
            self.theme=((date.today().month-2)%12)//3
        self.auto_color=self.settings.value("color",True,type=bool)
        self.accent=None
        self.angle=0
        self.docked=False
        self.floating=self.settings.value("floating",False,type=bool)
        self.press=None
        self.moving=False
        self.dock_rect=None
        self.last_layout=None
        self.layout_watch=QTimer(self)
        self.layout_watch.setInterval(3000)
        self.layout_watch.timeout.connect(self.check_layout)
        self._z_check=0
        self._z_guard_steps=()
        self._z_guard_timer=QTimer(self)
        self._z_guard_timer.setSingleShot(True)
        self._z_guard_timer.timeout.connect(self._z_guard_step)
        self.tray_watch=TrayWatch(self.on_shell_event)
        self.mixer=None
        self.context_menu=None
        self.sleep=SleepTimer(self)
        self._track_key=None
        self.captions=self.settings.value("captions",True,type=bool)
        self.reduce=self.settings.value("reduce",False,type=bool) or not animations()
        self.phase=self.power=self.leave_at=self.enter_at=self.notice_end=0
        self.info=self.line=self.old=""
        self.changed=self.last=now()
        self.art=QPixmap()
        self._art_digest=None
        self._last_hover=False
        self._idle_key=None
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
        self.tray=QSystemTrayIcon(QIcon(str(icon_file())),self)
        self.tray.setToolTip(f"{self.brand} · Nhấp để mở Tiện ích")
        self.tray.activated.connect(lambda reason: self.menu(True) if reason==QSystemTrayIcon.Context
                                   else self.hub.show() if reason==QSystemTrayIcon.Trigger else None)
        self.tray.show()
        self.media.start()
        self.hub.start()
        self.dock.start()
        self.tray_watch.start()
        self.layout_watch.start()
        self.timer.start(125)
        try:
            QApplication.styleHints().colorSchemeChanged.connect(lambda *_: self.sync_appearance())
        except Exception:
            pass
        QTimer.singleShot(3500,wincom.trim_memory)

    def sync_appearance(self,force=False):
        light=taskbar_light()
        if not force and light==self.light:
            return
        self.light=light
        self.cache_id=None
        self._idle_key=None
        self._hover_key=None
        self.card.cache_id=None
        self.hub._veil_key=None
        self.sync_theme()

    def _raise_with_popups(self):
        on_top(self)
        if self.card.isVisible():
            on_top(self.card)
        if self.context_menu and self.context_menu.isVisible():
            on_top(self.context_menu)

    def _arm_z_guard(self):
        self._z_guard_steps=(16,48,110)
        self._z_guard_timer.start(self._z_guard_steps[0])
        self._z_guard_steps=self._z_guard_steps[1:]

    def _z_guard_step(self):
        if self.docked and self.isVisible() and not above_tray(self) and not fullscreen():
            self._raise_with_popups()
        if self._z_guard_steps:
            nxt=self._z_guard_steps[0]
            self._z_guard_steps=self._z_guard_steps[1:]
            self._z_guard_timer.start(nxt)

    def on_shell_event(self,ev):
        if self.docked and self.isVisible():
            if not above_tray(self) and not fullscreen():
                self._raise_with_popups()
            if ev in (0x0003,0x0014,0x0015,0x0016,0x0017,0x8004):
                self._arm_z_guard()
        elif not self.isVisible() and self.dock_rect and ev==0x0003 and not fullscreen():
            self.place(*self.dock_rect)

    def nativeEvent(self,eventType,message):
        if eventType==b"windows_generic_MSG" and message:
            try:
                from ctypes import wintypes as W
                msg=W.MSG.from_address(int(message))
                if msg.message in (0x001A,0x031A,0x0320):
                    QTimer.singleShot(80,self.sync_appearance)
                elif msg.message==0x0047 and self.docked and self.isVisible():
                    if not above_tray(self) and not fullscreen():
                        self._raise_with_popups()
            except Exception:
                pass
        return super().nativeEvent(eventType,message)

    def check_layout(self):
        self.sync_appearance()
        self.tray_watch.refresh_tray()
        # Explorer can be late, unavailable or blocked in UI Automation.
        if self.last_layout is None or now()-self.last_layout>6:
            self.place(0,0,0)

    def keep_above_tray(self,t=None):
        if not self.docked or not self.isVisible():
            return
        now_t=now() if t is None else t
        if now_t<self._z_check:
            return
        if not above_tray(self):
            if fullscreen():
                self.hide()
                self.card.hide()
                self._z_check=now_t+.35
                return
            self._raise_with_popups()
            if not above_tray(self):
                self._z_check=now_t+.35
            else:
                self._z_check=0
        else:
            self._z_check=0

    def reveal(self):
        if self.hub.panel and self.hub.panel.isVisible():
            self.hub.panel.raise_()
            self.hub.panel.activateWindow()
            return
        self.place(*(self.dock_rect or (0,0,0)))
        self.hub.show()

    def idle_width(self,docked=None):
        d=self.docked if docked is None else docked
        has_air=self.hub.air.reading is not None and not self.hub.focus.active()
        if d:
            return 304 if has_air else 216
        return 274 if has_air else 188

    def apply_width(self):
        if getattr(self,"room",176)<56 or self.moving:
            return
        if self.docked:
            wanted=self.hub.event_width() if self.hub.event else (340 if self.track.title else self.idle_width(True))
        else:
            wanted=334 if self.track.title or self.hub.event else self.idle_width(False)
        target_w=min(wanted,getattr(self,"room",216))
        if target_w!=self.width():
            self.resize(target_w,self.height())
        if self.floating and self.press is None:
            restore(self)

    def place(self,top,height,start):
        self.dock_rect=(top,height,start)
        self.last_layout=now()
        if self.seasonal:
            season=((date.today().month-2)%12)//3
            if season!=self.theme:
                self.theme=season
                self.sync_theme()
        if self.press is not None:
            return
        if self.floating:
            self.docked=False
            self.room=334
            target_w=334 if self.track.title or self.hub.event else self.idle_width(False)
            if self.width()!=target_w or self.height()!=38:
                self.resize(target_w,38)
            screen=restore(self)
            if screen==QApplication.primaryScreen() and fullscreen():
                self.hide()
                self.card.hide()
                return
            if not self.isVisible():
                self.show()
                on_top(self)
            elif not above_tray(self):
                on_top(self)
            return
        screen=QApplication.primaryScreen()
        dpr=screen.devicePixelRatio()
        self.room=int(start/dpr)-8
        if fullscreen():
            self.hide()
            self.card.hide()
            return
        tb_top=round(top/dpr)
        tb_h=round(height/dpr)
        if self.room<56 or tb_h<28 or top<=0 or top/dpr>=screen.geometry().height():
            # Temporary fallback, preserve the user's docking preference.
            self.docked=False
            self.room=334
            self.resize(334 if self.track.title or self.hub.event else self.idle_width(False),38)
            area=screen.availableGeometry()
            self.move(area.left()+11,area.bottom()-self.height()-10)
        else:
            self.docked=True
            h=max(24,tb_h-1)
            wanted=self.hub.event_width() if self.hub.event else (340 if self.track.title else self.idle_width(True))
            target_w=min(wanted,self.room)
            if self.width()!=target_w or self.height()!=h:
                self.resize(target_w,h)
            if self.x()!=0 or self.y()!=tb_top+1:
                self.move(0,tb_top+1)
        if not self.isVisible():
            self.show()
            on_top(self)
        elif not self.docked or not above_tray(self):
            on_top(self)

    def choose(self,i):
        self.seasonal=i<0
        if self.seasonal:
            i=((date.today().month-2)%12)//3
        self.settings.setValue("seasonal",self.seasonal)
        self.theme=i
        self.settings.setValue("theme",i)
        self.settings.sync()
        self.sync_theme()

    def sync_theme(self):
        self.update()
        self.card.update()
        if self.hub.panel:
            self.hub.panel.refresh_theme()
        if self.mixer:
            self.mixer.refresh_theme()
        if self.context_menu and self.context_menu.isVisible():
            self.context_menu.refresh_theme()

    def set_brand(self,value):
        name=clean_name(value)
        self.brand=name
        self.settings.setValue("name",name)
        self.settings.sync()
        self.sync_brand()

    def sync_brand(self):
        app=QApplication.instance()
        if app:
            app.setApplicationName(self.brand)
        self.setAccessibleName(f"{self.brand} · Nhạc trên thanh tác vụ")
        self.card.setAccessibleName(f"{self.brand} · Điều khiển nhạc")
        if self.tray:
            self.tray.setToolTip(f"{self.brand} · Nhấp để mở Tiện ích")
        if self.hub.panel:
            self.hub.panel.refresh_brand()
        if self.mixer:
            self.mixer.refresh_brand()
        if self.context_menu and self.context_menu.isVisible():
            self.context_menu.update()
        self.card.update()
        self.frame()

    def send(self,action,value=None):
        name={"toggle":"toggle_play_pause","prev":"skip_previous","next":"skip_next"}.get(action,action)
        self.media.commands.put((name,value))

    def notify(self,text):
        self.info=text
        self.notice_end=now()+1.3
        self.frame()

    def receive(self,track):
        key=(track.title,track.artist)
        if self._track_key!=key:
            self._track_key=key
            self.angle=0
        if self.track.title!=track.title:
            self.card.title_start=now()
            self.card.drag=None
        if track.art:
            digest=sha256(track.art).digest()
            if digest!=self._art_digest:
                img=QImage.fromData(track.art)
                if not img.isNull() and max(img.width(),img.height())>160:
                    img=img.scaled(160,160,Qt.KeepAspectRatio,Qt.SmoothTransformation)
                self.art=QPixmap.fromImage(img) if not img.isNull() else QPixmap()
                self.accent=palette(self.art) if self.auto_color else None
                self._art_digest=digest
        elif not track.title or (self.track.title!=track.title and self.track.artist!=track.artist):
            self.art=QPixmap()
            self._art_digest=None
            self.accent=None
        if track.art:
            track=replace(track,art=b"")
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
        if now()<self.notice_end:
            return self.info
        if self.captions:
            stamp,title,line,site,artist=self.media.caption
            if line and title and self.track.title and now()-stamp<4 and matching(title,self.track.title):
                return line
        return self.track.title or self.brand

    def frame(self):
        t=now()
        dt=min(.14,t-self.last)
        self.last=t
        if not self.isVisible():
            if self.timer.interval()!=220:
                self.timer.setInterval(220)
            return
        self.keep_above_tray(t)
        card=self.card
        card_visible=card.isVisible()
        if card_visible and self.dock_rect and not self.moving:
            new_pos=anchor(card,self)
            if card.pos()!=new_pos:
                card.move(new_pos)
        hovering=self.underMouse()
        if (not hovering and not card_visible and not self.track.title and not self.track.playing
                and not self.hub.event and not self.reduce and self.line==self.brand
                and t>=self.notice_end and t-self.changed>=.3
                and not self.press and card.drag is None):
            # No card to position, track to sample or pending transition. The
            # widget still receives mouse enter events at its normal cadence.
            self.enter_at=0
            self._last_hover=False
            self.phase+=dt
            if self.power:
                self.power*=exp(-8*dt)
            if self.timer.interval()!=125:
                self.timer.setInterval(125)
            self.update()
            return
        pt=QCursor.pos()
        inside=self.geometry().contains(pt)
        blocked=self.hub.event or (self.hub.panel and self.hub.panel.isVisible())
        if inside and not blocked and self.press is None and not QApplication.activePopupWidget() and not QApplication.activeModalWidget():
            if not self.enter_at:
                self.enter_at=t
            if t-self.enter_at>.25:
                card.show_card()
                card_visible=card.isVisible()
        else:
            self.enter_at=0
        if card.drag is not None or inside or (card_visible and card.geometry().contains(pt)):
            self.leave_at=t
        elif t-self.leave_at>.28:
            card.target=0
        if card_visible:
            card.amount=card.target+(card.amount-card.target)*exp(-24*dt)
            if abs(card.amount-card.target)<.012:
                card.amount=card.target
            card.setWindowOpacity(card.amount)
            if card.amount==0:
                card.hide()
            elif card.amount!=card.target or self.track.playing or not self.reduce or card.drag is not None:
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
        need_pill_paint=((not self.reduce) or (t-self.changed<.3) or bool(self.hub.event)
                         or self.track.playing or (t<self.notice_end)
                         or (hovering!=self._last_hover) or (value!=self.line))
        self._last_hover=hovering
        quick=((self.track.playing or bool(self.hub.event)) and not self.reduce) or t-self.changed<.3 or card.amount!=card.target
        interval=38 if quick else (80 if (hovering or card.isVisible()) and not self.reduce else (150 if self.reduce else 125))
        if interval!=self.timer.interval():
            self.timer.setInterval(interval)
        if need_pill_paint:
            self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            smooth(p)
            if not self.draw_idle(p):
                self.draw(p)
        finally:
            p.end()

    def draw_idle(self,p):
        # Reuse only the static pixels. The scenery particles and level meter
        # are still drawn at every tick with the original phase and geometry.
        w,h=self.width(),self.height()
        if (not self.docked or w<180 or h>58 or self.track.title or self.track.playing or self.hub.event
                or self.underMouse() or self.hub.focus.active() or now()<self.notice_end
                or now()-self.changed<.25 or self.line!=self.brand):
            return False
        reading=self.hub.air.reading
        dpr=self.devicePixelRatioF()
        key=(self.theme,w,h,dpr,self.brand,reading,self.light)
        if key!=self._idle_key:
            # A long name can scroll, so keep the normal paint path for it.
            if metrics(16,700).horizontalAdvance(self.brand)>w-126:
                return False
            pix=layer(w,h,dpr)
            q=QPainter(pix)
            try:
                smooth(q)
                self.draw(q,static_idle=True)
            finally:
                q.end()
            self._idle_pix=pix
            self._idle_key=key
        p.drawPixmap(0,0,self._idle_pix)
        live(p,w,h,self.theme,self.phase,self.power,False,True,light=self.light)
        draw_meter(p,w-35,h/2,self.phase,self.power,False,True,_IDLE_INK_LIGHT if self.light else _IDLE_INK)
        return True

    def draw(self,p,static_idle=False):
        w,h=self.width(),self.height()
        tr=self.track
        docked=self.docked
        light=self.light
        playing_ui=bool(tr.title)
        edge=None if docked else rounded(R(.5,.5,w-1,h-1),h/2)
        if edge is not None:
            p.setClipPath(edge)
        if self.hub.event:
            if not docked:
                self.backdrop(p,self.theme,False,False,playing_ui,light=light)
                live(p,w,h,self.theme,self.phase,self.power,False,False,light=light)
            self.hub.draw(p,w,h)
            if edge is not None:
                p.setClipping(False)
                rim=QLinearGradient(0,0,0,h)
                if light:
                    rim.setColorAt(0.0,color("#0f172a",.14))
                    rim.setColorAt(1.0,color("#0f172a",.10))
                else:
                    rim.setColorAt(0.0,color("white",.22))
                    rim.setColorAt(0.48,color("white",.10))
                    rim.setColorAt(1.0,color("white",.05))
                p.setPen(QPen(rim,1))
                p.setBrush(Qt.NoBrush)
                p.drawPath(edge)
            return
        self.backdrop(p,self.theme,False,docked,playing_ui,light=light)
        if not static_idle:
            live(p,w,h,self.theme,self.phase,self.power,False,docked,light=light)
        focused=self.hub.focus.active() and w>152
        hovering=self.underMouse()
        if docked and hovering:
            dpr=self.devicePixelRatioF()
            hkey=(w,h,dpr,light)
            if getattr(self,"_hover_key",None)!=hkey:
                glow=layer(w,h,dpr)
                gq=QPainter(glow)
                g=QLinearGradient(0,0,w,0)
                if light:
                    g.setColorAt(0.0,color("#0f172a",.065))
                    g.setColorAt(0.58,color("#0f172a",.04))
                    g.setColorAt(1.0,color("#0f172a",0))
                    gq.fillRect(R(0,0,w,h),g)
                    gq.fillRect(R(0,0,w,1),color("white",.45))
                else:
                    g.setColorAt(0.0,color("white",.09))
                    g.setColorAt(0.58,color("white",.065))
                    g.setColorAt(1.0,color("white",0))
                    gq.fillRect(R(0,0,w,h),g)
                    gq.fillRect(R(0,0,w,1),color("white",.08))
                gq.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                mk=QLinearGradient(0,0,w,0)
                mk.setColorAt(0.0,QColor(0,0,0,255))
                mk.setColorAt(0.55,QColor(0,0,0,220))
                mk.setColorAt(1.0,QColor(0,0,0,0))
                gq.fillRect(R(0,0,w,h),mk)
                gq.end()
                self._hover_pix=glow
                self._hover_key=hkey
            p.drawPixmap(0,0,self._hover_pix)
        accent=self.accent or ACCENTS[self.theme]
        bar_accent=(QColor(self.accent).darker(140).name() if self.accent else LIGHT_ACCENTS[self.theme]) if light else accent
        if tr.title:
            vx=24 if docked else h/2+2
            vy=(h/2-1) if docked else h/2
            vr=min(15,h/2-5) if docked else h/2-2
            spot(p,vx+2,vy,h*1.05,accent,(.12 if self.accent else .08) if light else (.18 if self.accent else .12))
            vinyl(p,vx,vy,vr,self.angle,self.art,accent)
        if focused:
            f_col=("#0d8258" if self.hub.focus.end else "#b85d0a") if light else ("#91f1d6" if self.hub.focus.end else "#ffd5a2")
            label(p,R(w-57,0,50,h),self.hub.focus.text(),13,700,f_col,True)
        elif hovering and w>103:
            p.setPen(Qt.NoPen)
            p.setBrush(color("#141923",.84) if light else color("white",.92))
            for i in range(4):
                p.drawRoundedRect(R(w-31+8*(i%2),h/2-7+8*(i//2),5.4,5.4),1.5,1.5)
        elif w>103 and not static_idle:
            m_ink=color("#141923",.78 if tr.title else .56) if light else color("white",.84 if tr.title else .64)
            draw_meter(p,w-35,h/2-(1 if docked and tr.title else 0),self.phase,self.power,tr.playing,not tr.title,m_ink)
        reading=self.hub.air.reading
        show_air=not tr.title and not focused and now()>=self.notice_end and reading is not None
        if w>145:
            left=(48 if docked else h+7) if tr.title else ((60 if docked else 53) if focused else ((74 if docked else 58) if show_air else (80 if docked else 62)))
        else:
            left=39
        right=w-(60 if focused else 46 if w>103 else 10)
        if right-left>25:
            p.save()
            p.setClipRect(R(left,1,right-left,h-2),Qt.IntersectClip)
            if show_air:
                avail=right-left
                f_brand=font(16,700)
                fm_b=metrics(16,700)
                f_sep=font(15,600)
                fm_s=metrics(15,600)
                f_t=font(13,600)
                fm_t=metrics(13,600)
                f_a=font(13,650)
                fm_a=metrics(13,650)
                t_str=f"{reading.temp}°"
                a_str=str(reading.aqius)
                w_sep=fm_s.horizontalAdvance("·")
                w_t=fm_t.horizontalAdvance(t_str)
                w_a=fm_a.horizontalAdvance(a_str)
                wx_w=8.0+w_sep+7.0+16.0+4.0+w_t+7.0+6.4+4.0+w_a
                if avail>=wx_w+52.0:
                    brand_txt=fm_b.elidedText(self.brand,Qt.ElideRight,max(36,int(avail-wx_w)))
                    w_br=fm_b.horizontalAdvance(brand_txt)
                    cy=h/2.0
                    by=cy+(fm_b.ascent()-fm_b.descent())*.5
                    halo=color("white",.55) if light else color("black",.38)
                    ink_main=color("#141923",1.0 if hovering else .94) if light else color("white",1.0 if hovering else .96)
                    p.setFont(f_brand)
                    p.setPen(halo)
                    p.drawText(P(left,by+.8),brand_txt)
                    p.setPen(ink_main)
                    p.drawText(P(left,by),brand_txt)
                    cx=left+w_br+8.0
                    sy=cy+(fm_s.ascent()-fm_s.descent())*.5
                    p.setFont(f_sep)
                    p.setPen(color("#141923",.35) if light else color("white",.40))
                    p.drawText(P(cx,sy),"·")
                    cx+=w_sep+7.0
                    draw_weather_icon(p,cx+8.0,cy,reading.icon,16,light=light)
                    cx+=20.0
                    ty=cy+(fm_t.ascent()-fm_t.descent())*.5
                    p.setFont(f_t)
                    p.setPen(halo)
                    p.drawText(P(cx,ty+.8),t_str)
                    p.setPen(color("#141923",.90) if light else color("white",.94))
                    p.drawText(P(cx,ty),t_str)
                    cx+=w_t+7.0
                    c_hex,_,_=aqi_meta(reading.aqius,light)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(c_hex))
                    p.drawEllipse(P(cx+3.2,cy),3.2,3.2)
                    cx+=10.4
                    ay=cy+(fm_a.ascent()-fm_a.descent())*.5
                    p.setFont(f_a)
                    p.setPen(halo)
                    p.drawText(P(cx,ay+.8),a_str)
                    p.setPen(QColor(c_hex))
                    p.drawText(P(cx,ay),a_str)
                    p.restore()
                    if edge is not None:
                        p.setClipping(False)
                        rim=QLinearGradient(0,0,0,h)
                        if light:
                            rim.setColorAt(0.0,color("#0f172a",.14))
                            rim.setColorAt(1.0,color("#0f172a",.10))
                        else:
                            rim.setColorAt(0.0,color("white",.22))
                            rim.setColorAt(0.48,color("white",.10))
                            rim.setColorAt(1.0,color("white",.05))
                        p.setPen(QPen(rim,1))
                        p.setBrush(Qt.NoBrush)
                        p.drawPath(edge)
                    return
            elapsed=now()-self.changed
            u=max(0,1-elapsed/.21)**3
            active=bool(tr.title) or now()<self.notice_end
            p.setFont(font(14 if active else 16,600 if active else 700))
            fm=metrics(14 if active else 16,600 if active else 700)
            cy=h/2-(2 if tr.duration else 0)
            for text,shift,alpha in ((self.old,u-1,u),(self.line,u,1-u)):
                if not text or alpha<.005:
                    continue
                diff=fm.horizontalAdvance(text)-(right-left)
                scroll=0
                if diff>0 and not self.reduce:
                    speed=48 if text!=tr.title else 31
                    scroll=min(diff,max(0,(elapsed%(diff/speed+3)-1.15)*speed))
                elif diff>0:
                    text=fm.elidedText(text,Qt.ElideRight,right-left)
                y=cy+(fm.ascent()-fm.descent())*.5+(0 if self.reduce else 12*shift)
                p.setPen(color("white",alpha*.55) if light else color("black",alpha*.38))
                p.drawText(P(left-scroll,y+0.8),text)
                p.setPen(color("#141923",alpha*(1.0 if hovering and not active else .94)) if light else color("white",alpha*(1.0 if hovering and not active else .96)))
                p.drawText(P(left-scroll,y),text)
            if tr.duration:
                track_c=color("#0f172a",.15) if light else color("white",.16)
                progress(p,R(left,h-(5.5 if docked else 6.5),right-left,2.0),tr.elapsed()/tr.duration,bar_accent,track_c)
            p.restore()
        if edge is not None:
            p.setClipping(False)
            rim=QLinearGradient(0,0,0,h)
            if light:
                rim.setColorAt(0.0,color("#0f172a",.14))
                rim.setColorAt(1.0,color("#0f172a",.10))
            else:
                rim.setColorAt(0.0,color("white",.22))
                rim.setColorAt(0.48,color("white",.10))
                rim.setColorAt(1.0,color("white",.05))
            p.setPen(QPen(rim,1))
            p.setBrush(Qt.NoBrush)
            p.drawPath(edge)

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
        if self.docked:
            self.docked=False
            new_w=334 if self.track.title or self.hub.event else self.idle_width(False)
            new_h=38
            self.resize(new_w,new_h)
            offset=QPoint(min(offset.x(),new_w-1),min(offset.y(),new_h-1))
            self.press=start,offset
        self.moving=True
        self.card.hide()
        self.setCursor(Qt.ClosedHandCursor)
        screen=QApplication.screenAt(pos) or self.screen()
        self.move(limit(pos-offset,self.size(),screen))

    def should_snap_dock(self,screen):
        if screen!=QApplication.primaryScreen() or not self.dock_rect:
            return False
        top,height,start=self.dock_rect
        dpr=screen.devicePixelRatio()
        room=int(start/dpr)-8
        tb_h=round(height/dpr)
        if room<56 or tb_h<28 or top<=0 or top/dpr>=screen.geometry().height():
            return False
        area=screen.availableGeometry()
        near_left=(self.x()-screen.geometry().x())<=max(140,room//2)
        near_bottom=(self.y()+self.height())>=(area.bottom()-42)
        return near_left and near_bottom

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
                if self.should_snap_dock(screen):
                    self.reset_position()
                else:
                    pin(self,self.pos(),screen)
                return
            if self.hub.event:
                self.hub.activate()
            elif self.width()>103 and e.position().x()>=self.width()-(57 if self.hub.focus.active() else 41):
                self.hub.show(2 if self.hub.focus.active() else 0)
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
            self.mixer=Mixer(self)
        self.mixer._dragged=False
        self.mixer.refresh_theme()
        self.mixer.populate()
        self.mixer.move(anchor(self.mixer,self))
        self.mixer.show()
        self.mixer.raise_()
        self.mixer.activateWindow()

    def set_color(self,enabled):
        self.auto_color=bool(enabled)
        self.accent=palette(self.art) if self.auto_color else None
        self.settings.setValue("color",self.auto_color)
        self.settings.sync()
        self.update()
        self.card.update()

    def set_captions(self,enabled):
        self.captions=bool(enabled)
        self.settings.setValue("captions",self.captions)
        self.settings.sync()
        self.frame()

    def set_reduce(self,enabled):
        self.reduce=bool(enabled)
        self.settings.setValue("reduce",self.reduce)
        self.settings.sync()
        self.update()
        self.card.update()

    def is_autorun(self):
        return start_file().exists()

    def set_autorun(self,enabled):
        try:
            autorun(bool(enabled))
        except OSError:
            self.notify("Chưa có lối tắt Kenamic")

    def menu(self,from_tray=False):
        self.card.hide()
        self.card.target=self.card.amount=0
        if self.context_menu is None:
            self.context_menu=ContextMenu(self)
        self.context_menu.popup(from_tray)

def icon_file():
    # Older updaters and existing Windows shortcuts expect the icon at the package root.
    packaged=ROOT/"Kenamic.ico"
    return packaged if packaged.is_file() else ROOT/"assets/Kenamic.ico"

def shortcut_name():
    return "Kenamic.lnk"

def start_file():
    return Path(os.environ["APPDATA"])/"Microsoft/Windows/Start Menu/Programs/Startup"/shortcut_name()

def autorun(enabled):
    file=start_file()
    if enabled:
        import shutil
        shutil.copyfile(ROOT/shortcut_name(),file)
    else:
        file.unlink(missing_ok=True)

def main():
    k=ctypes.windll.kernel32
    k.CreateMutexW.restype=ctypes.c_void_p
    k.CreateEventW.restype=ctypes.c_void_p
    event=ctypes.c_void_p(k.CreateEventW(None,False,False,"Local\\KenamicIslandShow_V1"))
    handle=k.CreateMutexW(None,False,"Local\\KenamicIslandPlayer_V1")
    if not handle:
        raise ctypes.WinError()
    if k.GetLastError()==183:
        if event and "--update-result" not in sys.argv:
            k.SetEvent(event)
        return
    app=QApplication(sys.argv)
    QPixmapCache.setCacheLimit(2048)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(icon_file())))
    bar=Island()
    app.setApplicationName(bar.brand)
    bar.start()
    if event:
        show_timer=QTimer(bar)
        show_timer.timeout.connect(lambda: bar.reveal() if k.WaitForSingleObject(event,0)==0 else None)
        show_timer.start(450)
    logging.getLogger("startup").info("Kenamic ready, tray available: %s",QSystemTrayIcon.isSystemTrayAvailable())
    sys.excepthook=lambda *args: logging.error("Kenamic exception",exc_info=args)
    app.exec()
    bar.tray_watch.stop()
    bar.hub.stop()
    bar.dock.stopping=bar.media.stopping=True
    bar.sound.close()
    bar.tray.hide()

if __name__=="__main__":
    try:
        main()
    except Exception:
        startup_failure(*sys.exc_info())
        sys.exit(76)
