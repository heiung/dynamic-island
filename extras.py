"""Controls for local audio sessions, placement and sleep."""
from datetime import date
from time import monotonic
import math
from PySide6.QtCore import Qt,QPoint,QRect,QTimer
from PySide6.QtGui import QColor,QPen,QPixmap
from PySide6.QtWidgets import (QApplication,QDialog,QFrame,QHBoxLayout,QVBoxLayout,
    QLabel,QPushButton,QSlider,QWidget,QScrollArea)
import wincom
from scenes import R,rounded,font,label,color,panorama,dissolved_panorama,gradient,spot,THEMES,APP_NAME
from panel_ui import WHITE,SOFT,ACCENTS,painter,box,glyph,hover,init,Action,theme_of

def sessions():
    groups={}
    with wincom.coinit():
        enum=wincom.AudioEnumerator()
        try:
            for proc_file,vol in enum.audio_sessions():
                try:
                    name=proc_file.removesuffix(".exe")
                    name={"browser":"Cốc Cốc","chrome":"Chrome","msedge":"Edge","spotify":"Spotify"}.get(name.lower(),name)
                    groups.setdefault(name,[]).append(vol)
                except Exception:
                    vol.close()
                    continue
        finally:
            enum.close()
    return groups

class VolumeSlider(QSlider):
    def __init__(self,name,value,parent=None):
        super().__init__(Qt.Horizontal,parent)
        self.setRange(0,100)
        self.setFixedHeight(47)
        self.setSingleStep(2)
        self.setPageStep(10)
        init(self,name)
        self.setToolTip(name)
        self.app_name=name
        self._last_vol=value if value>0 else 50
        self._mute_press=False
        self.setValue(value)
        self.valueChanged.connect(self._track_vol)

    def _track_vol(self,n):
        if n>0:
            self._last_vol=n

    def paintEvent(self,event):
        p=painter(self)
        w,h=self.width(),self.height()
        box(p,R(0,0,w,h),11,color(WHITE,.11 if hover(self) else .08),color(WHITE,.06))
        val=self.value()
        name_rect=R(47,0,max(20,w-108),h)
        pct_rect=R(w-58,0,44,h)
        pct_text=f"{val}%"
        if val>0:
            accent=ACCENTS[theme_of(self)]
            start_c=QColor(accent).lighter(110)
            end=46+(w-46)*val/100
            p.setClipPath(rounded(R(0,0,w,h),11))
            p.fillRect(R(0,0,end,h),gradient(0,0,w,0,start_c,accent))
            if val<99:
                box(p,R(end-7,15,3,17),1.5,color("#101725",.26))
            p.setClipping(False)
            icon_id=0xe993 if val<34 else (0xe994 if val<67 else 0xe767)
            glyph(p,icon_id,24,23.5,18,"#101725")
            for rect,ink in [(R(end,0,w-end,h),WHITE),(R(0,0,end,h),"#101725")]:
                p.save()
                p.setClipRect(rect)
                label(p,name_rect,self.app_name,14,600,ink)
                p.setFont(font(14,600))
                p.setPen(QColor(ink))
                p.drawText(pct_rect,Qt.AlignVCenter|Qt.AlignRight,pct_text)
                p.restore()
        else:
            glyph(p,0xe74f,24,23.5,18,SOFT)
            label(p,name_rect,self.app_name,14,600,SOFT)
            p.setFont(font(14,600))
            p.setPen(QColor(SOFT))
            p.drawText(pct_rect,Qt.AlignVCenter|Qt.AlignRight,"0%")
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color(WHITE,.45),1.5))
            p.drawRoundedRect(R(.75,.75,w-1.5,h-1.5),11,11)
        p.end()

    def adjust_at(self,e):
        span=max(1,self.width()-46)
        self.setValue(round((e.position().x()-46)*100/span))

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            if e.position().x()<46:
                self._mute_press=True
            else:
                self._mute_press=False
                self.setSliderDown(True)
                self.adjust_at(e)
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        if self._mute_press and e.position().x()>=46:
            self._mute_press=False
            self.setSliderDown(True)
        if self.isSliderDown():
            self.adjust_at(e)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton:
            if self._mute_press:
                self._mute_press=False
                self.setValue((self._last_vol or 50) if self.value()==0 else 0)
                return
            if self.isSliderDown():
                self.adjust_at(e)
                self.setSliderDown(False)
                return
        super().mouseReleaseEvent(e)

class Mixer(QDialog):
    def __init__(self,bar=None):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.bar=bar
        self.cached=None
        self.season=None
        self.count=0
        self.card_h=156
        self.error_text=""
        self._press=None
        self._dragged=False
        self.setAttribute(Qt.WA_TranslucentBackground)
        title=f"{self._brand()} · Âm lượng ứng dụng"
        self.setWindowTitle(title)
        self.setAccessibleName(title)
        self.close_btn=Action(self,(349,24,31,31),"Đóng",self.hide,0xe711,"close")
        self.refresh_btn=Action(self,(310,24,31,31),"Làm mới",self.populate,0xe72c,"close")
        self.back_btn=Action(self,(271,24,31,31),"Quay lại Tiện ích",self.open_panel,0xe72b,"close")
        self.back_btn.setVisible(bar is not None)
        self.area=QScrollArea(self)
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.setAttribute(Qt.WA_TranslucentBackground)
        self.area.viewport().setAttribute(Qt.WA_TranslucentBackground)
        self.area.viewport().setAutoFillBackground(False)
        self.area.setStyleSheet("""
        QScrollArea,QWidget#list {background:transparent;border:0;}
        QScrollBar:vertical {background:transparent;width:6px;margin:6px 2px 6px 0;}
        QScrollBar::handle:vertical {background:#576071;border-radius:3px;min-height:24px;}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
        QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
        """)
        self.setFixedSize(398,86+self.card_h+44)
        self.area.setGeometry(16,86,366,self.card_h)

    def _brand(self):
        return self.bar.brand if self.bar is not None else APP_NAME

    def refresh_brand(self):
        title=f"{self._brand()} · Âm lượng ứng dụng"
        self.setWindowTitle(title)
        self.setAccessibleName(title)

    def theme_index(self):
        return self.bar.theme if self.bar is not None else ((date.today().month-2)%12)//3

    def refresh_theme(self):
        self.season=None
        self.update()
        for slide in self.findChildren(VolumeSlider):
            slide.update()
        for btn in (self.close_btn,self.refresh_btn,self.back_btn):
            btn.update()

    def open_panel(self):
        self.hide()
        if self.bar is not None:
            self.bar.hub.show(0)

    def populate(self):
        self.error_text=""
        body=QWidget()
        body.setObjectName("list")
        body.setAttribute(Qt.WA_TranslucentBackground)
        body.setAutoFillBackground(False)
        layout=QVBoxLayout(body)
        layout.setContentsMargins(12,12,12,12)
        layout.setSpacing(10)
        try:
            groups=sessions()
        except Exception:
            groups={}
        count=0
        for name,volumes in sorted(groups.items()):
            try:
                value=max(0,min(100,round(volumes[0].GetMasterVolume()*100)))
            except Exception:
                continue
            slide=VolumeSlider(name,value,body)
            slide.valueChanged.connect(lambda n,v=volumes:self.adjust(v,n))
            layout.addWidget(slide)
            count+=1
        self.count=count
        if count==0:
            old=self.area.takeWidget()
            if old:
                old.setParent(None)
                old.deleteLater()
            body.deleteLater()
            self.area.hide()
            card_h=156
        else:
            layout.addStretch()
            self.area.setWidget(body)
            self.area.show()
            card_h=min(311,24+count*47+(count-1)*10)
        self.card_h=card_h
        total_h=86+card_h+44
        self.setFixedSize(398,total_h)
        self.area.setGeometry(16,86,366,card_h)
        if self.isVisible():
            if self.bar is not None and not self._dragged:
                self.move(anchor(self,self.bar))
            else:
                self.move(limit(self.pos(),self.size(),self.screen() or QApplication.primaryScreen()))
        self.update()

    def adjust(self,volumes,value):
        try:
            for v in volumes:
                v.SetMasterVolume(value/100.,None)
            if self.error_text:
                self.error_text=""
                self.update()
        except Exception:
            self.error_text="Phiên đã thay đổi. Hãy làm mới."
            self.update()

    def paintEvent(self,event):
        p=painter(self)
        w,h=self.width(),self.height()
        theme=self.theme_index()
        edge=rounded(R(.5,.5,w-1,h-1),12)
        p.setClipPath(edge)
        p.fillRect(self.rect(),color("#1c1e22",.93))
        p.fillRect(self.rect(),gradient(0,0,0,h,color("white",.035),color("white",0),color("black",.14)))
        ratio=self.devicePixelRatioF()
        if self.season!=(theme,ratio):
            self.cached=QPixmap(round(398*ratio),round(128*ratio))
            self.cached.setDevicePixelRatio(ratio)
            self.cached.fill(Qt.transparent)
            q=painter(self.cached)
            dissolved_panorama(q,398,128,theme,ratio,base_alpha=0.94,scale_h=142,fade_bottom=True)
            q.end()
            self.season=(theme,ratio)
        p.drawPixmap(0,0,self.cached)
        title_w=120 if self.bar is not None else 155
        label(p,R(144,15,title_w,32),"Bộ trộn",20,700)
        label(p,R(145,44,title_w,21),"Âm lượng ứng dụng",12,500,SOFT)
        box(p,R(16,86,366,self.card_h),11,color(WHITE,.055),color(WHITE,.06))
        if self.count==0:
            accent=ACCENTS[theme]
            cx,cy=199,86+self.card_h/2
            spot(p,cx,cy-12,74,accent,.10)
            glyph(p,0xe9e9,cx,cy-26,28,accent)
            label(p,R(28,cy-2,342,26),"Chưa có ứng dụng phát âm thanh",15,600,WHITE,True)
            label(p,R(28,cy+25,342,20),"Phát âm thanh rồi bấm Làm mới.",13,450,SOFT,True)
        foot_rect=R(22,h-38,354,28)
        if self.error_text:
            label(p,foot_rect,self.error_text,12,500,"#ffac87")
        elif self.count>0:
            label(p,foot_rect,f"{self.count} ứng dụng  ·  Bấm loa để tắt tiếng",12,450,SOFT)
        else:
            caption=THEMES[theme][0].split(" · ")
            label(p,foot_rect,f"{caption[1]}  ·  {caption[0]}  ·  Đầu ra mặc định",12,450,SOFT)
        p.setClipping(False)
        p.setPen(QPen(color(WHITE,.13),1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(edge)
        p.end()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton and e.position().y()<84:
            self._press=e.globalPosition().toPoint(),e.position().toPoint()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        if self._press is not None:
            pos=e.globalPosition().toPoint()
            _,offset=self._press
            screen=QApplication.screenAt(pos) or self.screen() or QApplication.primaryScreen()
            self.move(limit(pos-offset,self.size(),screen))
            self._dragged=True
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton:
            self._press=None
        super().mouseReleaseEvent(e)

    def hideEvent(self,e):
        self.cached=None
        self.season=None
        super().hideEvent(e)
        wincom.trim_memory()

class SleepTimer:
    def __init__(self,bar):
        self.bar=bar
        self.deadline=0
        self.timer=QTimer(bar)
        self.timer.timeout.connect(self.check)
        self.timer.setInterval(500)

    def start(self,minutes):
        self.timer.stop()
        self.deadline=0
        if minutes:
            self.deadline=monotonic()+minutes*60
            self.timer.start()
        self.bar.notify(("Hẹn "+str(minutes)+" phút") if minutes else "Đã hủy hẹn")

    def remaining(self):
        return max(0,math.ceil(self.deadline-monotonic()))

    def check(self):
        if self.deadline and not self.remaining():
            self.timer.stop()
            self.deadline=0
            if self.bar.track.playing:
                self.bar.send("pause")
            self.bar.notify("Hết giờ")

def limit(pt,size,screen):
    area=screen.geometry()
    return QPoint(max(area.x(),min(pt.x(),area.right()-size.width()+1)),
                  max(area.y(),min(pt.y(),area.bottom()-size.height()+1)))

def anchor(card,bar):
    screen=QApplication.screenAt(bar.geometry().center()) or QApplication.primaryScreen()
    docked=getattr(bar,"docked",False)
    gap=8
    above=bar.y()-card.height()-gap
    if above<screen.geometry().top():
        above=bar.y()+bar.height()+gap
    x=max(screen.geometry().x()+8,bar.x()) if docked else bar.x()
    return limit(QPoint(x,above),card.size(),screen)

def pin(bar,point,screen):
    xy=limit(point,bar.size(),screen)
    bar.floating=True
    bar.settings.setValue("floating",True)
    bar.settings.setValue("display",screen.name())
    bar.settings.setValue("offset",xy-screen.geometry().topLeft())
    bar.settings.sync()
    bar.move(xy)

def restore(bar):
    screens=QApplication.screens()
    name=bar.settings.value("display","")
    screen=next((s for s in screens if s.name()==name),QApplication.primaryScreen())
    pos=screen.geometry().topLeft()+bar.settings.value("offset",QPoint(14,14),type=QPoint)
    bar.move(limit(pos,bar.size(),screen))
    return screen
