"""Kenamic quick controls and time-limited Island events."""
import math
import os
from time import monotonic
from collections import deque
from PySide6.QtCore import QObject,Qt,QTimer,QSize,QUrl
from PySide6.QtGui import QIcon,QPixmap,QDesktopServices,QPen,QColor,QFontMetricsF,QPainter,QLinearGradient
from PySide6.QtWidgets import (QApplication,QDialog,QFrame,QWidget,QPushButton,
    QHBoxLayout,QVBoxLayout,QLabel,QComboBox,QSlider,QStackedWidget,QListWidget,
    QListWidgetItem,QCheckBox,QFileDialog)
from hardware import Hardware,battery_for
from alerts import History,Downloads,Zalo
from extras import anchor
import wincom
from scenes import THEMES,R,P,font,icon_font,metrics,label,color,spot
from updater import Updates,UpdatePage
from air import AirService,AirPage,LocationConsentOverlay,aqi_meta

class Pomodoro:
    def __init__(self):
        self.stop()

    def stop(self):
        self.round=1
        self.rest=False
        self.end=0
        self.left=0

    def remaining(self):
        return max(0,math.ceil(self.end-monotonic())) if self.end else self.left

    def active(self):
        return bool(self.end or self.left)

    def stage(self):
        return ("Nghỉ dài" if self.round%4==0 else "Nghỉ ngắn") if self.rest else "Tập trung"

    def duration(self):
        return (900 if self.round%4==0 else 300) if self.rest else 1500

    def text(self):
        return "%02d:%02d"%divmod(self.remaining() if self.active() else self.duration(),60)

    def toggle(self):
        if self.end:
            self.left=max(1,self.remaining())
            self.end=0
        else:
            self.end=monotonic()+(self.left or self.duration())
            self.left=0

    def advance(self):
        if self.rest:
            self.round+=1
        self.rest=not self.rest
        self.left=0
        self.end=monotonic()+self.duration()

class Hub(QObject):
    def __init__(self,b):
        super().__init__(b)
        self.bar=b
        self.focus=Pomodoro()
        self.data={}
        self.panel=None
        self.hardware=Hardware()
        self.hardware.want_brightness=lambda: self.panel is not None
        self.hardware.panel_visible=lambda: bool(self.panel and self.panel.isVisible())
        self.hardware.updated.connect(self.status)
        self.hardware.problem.connect(self.hardware_error)
        self.downloads=Downloads(self)
        self.downloads.complete.connect(self.downloaded)
        self.zalo=Zalo(self)
        self.zalo.notice.connect(self.message)
        self.zalo.fallback.connect(self.open_zalo)
        self.history=History(self)
        self.updates=Updates(self)
        self.air=AirService(self)
        self.air.updated.connect(self.air_updated)
        self.air.alert_aqi.connect(self.air_alert)
        self.queue=deque(maxlen=8)
        self.event=None
        self.start_time=0
        self.until=0
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.setInterval(250)

    def _sync_timer(self):
        need=bool(self.event) or bool(self.focus.end) or bool(
            self.panel and self.panel.isVisible() and self.panel.pages.currentIndex()==2)
        if need:
            if not self.timer.isActive():
                self.timer.start()
        elif self.timer.isActive():
            self.timer.stop()

    def start(self):
        self.zalo.enabled=self.bar.settings.value("zalo",True,type=bool)
        self.zalo.start()
        self.hardware.start()
        self.downloads.start(self.bar.settings.value("downloads",""))
        self.history.set_enabled(self.bar.settings.value("history",False,type=bool))
        self._sync_timer()
        self.updates.start()
        self.air.start()

    def stop(self):
        self.hardware.done=True
        self.zalo.stop()
        self.timer.stop()
        self.updates.schedule.stop()
        self.air.stop()
        self.history.clear()

    def air_updated(self):
        self.bar.apply_width()
        self.bar.update()
        self.bar.card.update()
        if self.panel:
            self.panel.air_page.refresh()
        if self.bar.context_menu and self.bar.context_menu.isVisible():
            self.bar.context_menu.update()

    def air_alert(self,reading):
        _,lbl,tip=aqi_meta(reading.aqius)
        self.alert("air",f"AQI {reading.aqius} · {lbl}",f"{reading.city} · {tip}",lambda:self.show(1))

    def hardware_error(self,message):
        if self.panel:
            self.panel.pending_light=None
        self.bar.notify(message)

    def show(self,index=0):
        self.bar.card.hide()
        self.bar.card.amount=self.bar.card.target=0
        if not self.panel:
            self.panel=Panel(self)
        if self.panel.isVisible() and index==self.panel.pages.currentIndex() and index!=4:
            self.panel.hide()
            return
        self.hardware.request("refresh")
        self.panel.tab(index)
        self.panel.sync()
        self.panel.move(anchor(self.panel,self.bar))
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()
        self._sync_timer()

    def alert(self,kind,title,detail,action=None):
        event=(kind,title,detail,action)
        if self.event and kind!="zalo":
            self.queue.append(event)
            return
        self.event=event
        self.start_time=monotonic()
        self.until=self.start_time+(6 if kind=="zalo" else 4)
        if kind=="update" and self.updates.phase=="downloading":
            self.until=float("inf")
        self.bar.apply_width()
        self.bar.card.hide()
        self.bar.card.amount=self.bar.card.target=0
        self.bar.update()
        self._sync_timer()

    def dismiss(self):
        self.event=None
        self._veil_pix=None
        self._veil_key=None
        if self.queue:
            self.alert(*self.queue.popleft())
        else:
            self.bar.apply_width()
            self._sync_timer()

    def activate(self):
        action=self.event[3]
        self.dismiss()
        if action:
            action()
        else:
            self.show()

    def tick(self):
        if self.event and monotonic()>=self.until:
            self.dismiss()
        if self.focus.end and not self.focus.remaining():
            self.focus.advance()
            self.alert("focus",self.focus.stage(),self.focus.text()+"  ·  Phiên "+str(self.focus.round))
        if self.panel and self.panel.isVisible():
            self.panel.refresh_focus()
        self._sync_timer()

    def downloaded(self,path):
        self.alert("file","Đã tải xong",path.name,lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent))))

    def message(self,preview,can_reply):
        if self.zalo.enabled:
            self.alert("zalo","Zalo · Bấm để trả lời" if can_reply else "Zalo · Mở ứng dụng",
                       preview,lambda:self.zalo.actions.put(preview) if can_reply else self.open_zalo())

    def open_zalo(self):
        try:
            os.startfile(r"shell:AppsFolder\com.vng.zalo")
        except OSError:
            self.bar.notify("Không mở được Zalo")

    def status(self,data):
        before=self.data
        if data["outputs"] is None:
            data["outputs"]=before.get("outputs",{})
        self.data=data
        devices=data["outputs"]
        current=data["default"]
        old=before.get("outputs",{})
        if before:
            for device,name in devices.items():
                if device not in old or (device==current and current!=before.get("default")):
                    battery=battery_for(name,data["levels"])
                    self.alert("audio","Đã kết nối" if device not in old else "Đang phát qua",
                               name if battery is None else f"{battery}%  ·  {name}")
            for device,name in old.items():
                if device not in devices:
                    self.alert("audio","Đã ngắt kết nối",name)
            if data["mute"] is not None and data["mute"]!=before.get("mute"):
                self.alert("mic","Micro đã tắt" if data["mute"] else "Micro đã bật","Thiết bị thu mặc định")
        if current!=before.get("default"):
            self.bar.sound.expiry=0
        level,plugged=data["power"]
        previous,was_plugged=before.get("power",(None,True))
        if level is not None and not plugged and any(level<=n and (was_plugged or previous is None or previous>n) for n in (20,10,5)):
            self.alert("battery",f"Pin còn {level}%","Cắm sạc cho máy")
        for name in devices.values():
            charge=battery_for(name,data["levels"])
            prev=battery_for(name,before.get("levels",{}))
            if charge is not None and charge<=15 and (prev is None or prev>15):
                self.alert("battery",f"Tai nghe còn {charge}%",name)
        if self.panel and self.panel.isVisible():
            self.panel.sync()

    def event_width(self):
        if not self.event:
            return self.bar.idle_width(True)
        kind,title,detail,_=self.event
        if kind=="update" and self.updates.phase=="downloading":
            return 308
        tw=max(metrics(12.5,700).horizontalAdvance(title),
               metrics(11.8,500).horizontalAdvance(detail))
        return min(340,max(260,round(48+tw+112)))

    def draw(self,p,w,h):
        kind,title,detail,_=self.event
        light=bool(getattr(self.bar,"light",False))
        palette_map=({"audio":("#0b7ea3","\ue7f6"),"file":("#0d8559","\ue896"),
            "update":("#1e6db8","\ue895"),
            "air":("#c92a2a","\ue7ba"),
            "zalo":("#1b68c4","Z"),"focus":("#c2541c","\ue916"),
            "battery":("#b85d0a","\ue850"),"mic":("#a6338f","\ue720")} if light else
            {"audio":("#8de6fe","\ue7f6"),"file":("#89f0c6","\ue896"),
            "update":("#9bdcff","\ue895"),
            "air":("#ff7675","\ue7ba"),
            "zalo":("#8dc6ff","Z"),"focus":("#ffac92","\ue916"),
            "battery":("#ffba79","\ue850"),"mic":("#f9bbec","\ue720")})
        accent,symbol=palette_map[kind]
        elapsed=monotonic()-self.start_time
        scale=1 if self.bar.reduce else 1-.32*math.exp(-9*elapsed)*math.cos(16*elapsed)
        docked=getattr(self.bar,"docked",False)
        if docked:
            dpr=self.bar.devicePixelRatioF()
            vkey=(w,h,dpr,accent,light)
            if getattr(self,"_veil_key",None)!=vkey:
                veil=QPixmap(round(w*dpr),round(h*dpr))
                veil.setDevicePixelRatio(dpr)
                veil.fill(Qt.transparent)
                vq=QPainter(veil)
                vq.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
                vq.fillRect(R(0,0,w,h),color("#f3f6fb",.94) if light else color("#131823",.92))
                spot(vq,28,h/2,72,accent,.12 if light else .16)
                vq.fillRect(R(0,0,w,1),color("white",.55) if light else color("white",.08))
                vq.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                mask=QLinearGradient(0,0,w,0)
                mask.setColorAt(0.0,QColor(0,0,0,255))
                mask.setColorAt(0.56,QColor(0,0,0,250))
                for i in range(1,9):
                    t=i/8.0
                    e=1.0-(3*t*t-2*t*t*t)
                    mask.setColorAt(min(0.999,0.56+0.44*t),QColor(0,0,0,round(250*e)))
                mask.setColorAt(1.0,QColor(0,0,0,0))
                vq.fillRect(R(0,0,w,h),mask)
                vq.end()
                self._veil_pix=veil
                self._veil_key=vkey
            p.drawPixmap(0,0,self._veil_pix)
            cx=25
            tx=48
            tw=max(40,w-96)
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(color("#f5f7fb",.94) if light else color("#0b0d1d",.74))
            p.drawRoundedRect(R(0,0,w,h),h/2,h/2)
            cx=21
            tx=43
            tw=w-54
        p.setPen(Qt.NoPen)
        p.setBrush(color(accent,.15 if light else (.20 if docked else .21)))
        p.drawEllipse(P(cx,h/2),14*scale,14*scale)
        fsize=round((14.5 if docked else 15)*scale)
        p.setFont(font(fsize) if kind=="zalo" else icon_font(fsize))
        p.setPen(QColor(accent))
        p.drawText(R(cx-16,0,32,h),Qt.AlignCenter,symbol)
        if kind=="update" and self.updates.phase=="downloading":
            n=self.updates.percent
            detail=f"{n}%  ·  Đang tải xuống" if n<100 else "Đang xác minh bản cập nhật"
            title=self.bar.brand+" "+self.updates.info["version"]
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(accent),2,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(R(cx-14,h/2-14,28,28),90*16,-round(57.6*n))
        detail_ink=color("#141923",.88) if light else color("white",.92)
        if w>92:
            if docked:
                y0=max(4,(h-33)/2)
                label(p,R(tx,y0,tw,16),title,12.5,700,accent)
                label(p,R(tx,y0+17,tw,16),detail,11.8,500,detail_ink)
            else:
                label(p,R(tx,1,tw,17),title,12,700,accent)
                label(p,R(tx,1+15,tw,h-17),detail,12,500,detail_ink)
        if kind=="audio" and not self.bar.reduce:
            for i in range(2):
                t=(elapsed*.83+i*.5)%1
                p.setPen(QPen(color(accent,.46*(1-t)),1))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(P(cx,h/2),12+8*t,12+8*t)

from panel_ui import WallpaperPicker,Backdrop,Tabs,Page,Toggle,Output,Light,Action,BrandButton,RenameOverlay,move_to

class Panel(QDialog):
    def __init__(self,hub):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.hub=hub
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(f"{hub.bar.brand} · Tiện ích")
        self.setFixedSize(398,489)
        self.backdrop=Backdrop(self)
        self.brand_btn=BrandButton(self,self.start_rename)
        self.close_btn=Action(self,(349,24,31,31),"Đóng",self.hide,0xe711,"close")
        self.strip=Tabs(self)
        self.tabs=self.strip.buttons
        self.pages=QStackedWidget(self)
        self.pages.setGeometry(16,136,366,337)
        dev=Page(self,0)
        self.out=Output(dev)
        self.out.activated.connect(self.output)
        self.mic=Action(dev,(1,56,180,55),"Micro",self.change_mic,0xe720,"mic")
        self.mix=Action(dev,(183,56,182,55),"Bộ trộn",self.mixer,0xe9e9)
        self.mix.setToolTip("Âm lượng từng ứng dụng")
        self.light=Light(dev)
        self.debounce=QTimer(self)
        self.debounce.setSingleShot(True)
        self.pending_light=None
        self.debounce.timeout.connect(self.apply_light)
        self.light.valueChanged.connect(self.light_changed)
        self.wallpaper=Action(dev,(0,175,366,54),"Hình nền",self.open_gallery,0xeb9f,tint="icon_purple")
        self.wallpaper.detail=THEMES[hub.bar.theme].title
        self.path=Action(dev,(0,229,366,54),"Thư mục tải",self.folder,0xe896)
        self.zalo=Toggle(dev,283,"Thông báo Zalo",hub.zalo.enabled,self.zalo_toggle,0xe8bd,height=54)
        self.air_page=AirPage(self)
        focus=Page(self,2)
        self.play=Action(focus,(109,226,148,43),"Bắt đầu",self.toggle,0xe768,"primary")
        self.skip=Action(focus,(270,226,43,43),"Tiếp theo",self.next,0xe893,"circle")
        self.restart=Action(focus,(53,226,43,43),"Đặt lại",self.reset,0xe72c,"circle")
        clips=Page(self,3)
        self.enabled=Toggle(clips,0,"Lịch sử sao chép",hub.history.enabled,self.history_toggle,0xe8c8)
        self.list=QListWidget(clips)
        self.list.setGeometry(0,58,366,232)
        self.list.setIconSize(QSize(60,35))
        self.list.setCursor(Qt.PointingHandCursor)
        self.list.setStyleSheet("""QListWidget{background:rgba(255,255,255,0.055);color:white;border:1px solid rgba(255,255,255,0.06);border-radius:11px;
            font:13px 'Segoe UI';outline:0;padding:4px;}
            QListWidget::item {padding:8px;border-radius:8px;}
            QListWidget::item:hover,QListWidget::item:selected{background:rgba(255,255,255,0.10);}
            QScrollBar:vertical {background:transparent;width:6px;}
            QScrollBar::handle:vertical {background:#576071;border-radius:3px;}""")
        self.list.itemClicked.connect(self.select)
        self.clear_btn=QPushButton("Xóa lịch sử",clips)
        self.clear_btn.setGeometry(267,297,99,34)
        self.clear_btn.setAutoDefault(False)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setStyleSheet("""QPushButton{background:#2e242d;color:#ffb3b6;border-radius:9px;font:600 12px 'Segoe UI';}
             QPushButton:hover{background:#523039;}""")
        self.clear_btn.clicked.connect(hub.history.clear)
        hub.history.changed.connect(self.refresh_list)
        self.refresh_list()
        self.last_out=None
        self.update_page=UpdatePage(self)
        self.gallery=WallpaperPicker(self)
        self.consent_overlay=LocationConsentOverlay(self)
        self.rename_overlay=RenameOverlay(self)
        self.apply_styles()
        self.refresh_brand()
        self.tab(0)

    def apply_styles(self):
        light=bool(getattr(self.hub.bar,"light",False))
        self.strip.refresh_theme()
        self.out.refresh_theme()
        self.update_page.refresh_theme()
        self.rename_overlay.refresh_theme()
        if light:
            self.list.setStyleSheet("""QListWidget{background:rgba(255,255,255,0.72);color:#141923;border:1px solid rgba(15,23,42,0.08);border-radius:11px;
                font:13px 'Segoe UI';outline:0;padding:4px;}
                QListWidget::item {padding:8px;border-radius:8px;}
                QListWidget::item:hover,QListWidget::item:selected{background:rgba(15,23,42,0.08);}
                QScrollBar:vertical {background:transparent;width:6px;}
                QScrollBar::handle:vertical {background:#a8b2c2;border-radius:3px;}""")
            self.clear_btn.setStyleSheet("""QPushButton{background:rgba(220,38,38,0.10);color:#b91c1c;border-radius:9px;font:600 12px 'Segoe UI';}
                 QPushButton:hover{background:rgba(220,38,38,0.18);}""")
        else:
            self.list.setStyleSheet("""QListWidget{background:rgba(255,255,255,0.055);color:white;border:1px solid rgba(255,255,255,0.06);border-radius:11px;
                font:13px 'Segoe UI';outline:0;padding:4px;}
                QListWidget::item {padding:8px;border-radius:8px;}
                QListWidget::item:hover,QListWidget::item:selected{background:rgba(255,255,255,0.10);}
                QScrollBar:vertical {background:transparent;width:6px;}
                QScrollBar::handle:vertical {background:#576071;border-radius:3px;}""")
            self.clear_btn.setStyleSheet("""QPushButton{background:#2e242d;color:#ffb3b6;border-radius:9px;font:600 12px 'Segoe UI';}
                 QPushButton:hover{background:#523039;}""")

    def open_gallery(self):
        self.pages.hide()
        self.strip.hide()
        self.gallery.tab(0)
        self.gallery.refresh()
        self.gallery.show()
        self.gallery.back.setFocus()

    def close_gallery(self):
        if not self.gallery.isHidden():
            self.hub.bar.preview_wallpaper(None)
            self.gallery.hide()
            self.strip.show()
            self.pages.show()
            self.wallpaper.setFocus()

    def tab(self,i):
        self.close_gallery()
        if self.rename_overlay.isVisible():
            self.rename_overlay.hide()
        if self.consent_overlay.isVisible():
            self.consent_overlay.hide()
        self.pages.setCurrentIndex(i)
        if i==1:
            self.air_page.on_open()
        if i==4 and self.hub.updates.phase not in ("checking","downloading","installing"):
            self.hub.updates.check()
        for j,b in enumerate(self.tabs):
            b.setChecked(i==j)
        move_to(self.strip,i)
        self.refresh_focus()
        self.hub._sync_timer()

    def start_rename(self):
        self.rename_overlay.open(self.hub.bar.brand)

    def apply_rename(self,value):
        self.hub.bar.set_brand(value)

    def refresh_brand(self):
        name=self.hub.bar.brand
        self.setWindowTitle(f"{name} · Tiện ích")
        self.brand_btn.update()
        self.update_page.refresh()

    def refresh_theme(self):
        self.wallpaper.detail=THEMES[self.hub.bar.theme].title
        self.wallpaper.update()
        self.gallery.refresh()
        self.backdrop.season=None
        self.backdrop.update()
        self.apply_styles()
        self.brand_btn.update()
        self.play.update()
        self.update_page.action.update()
        self.air_page.update()
        self.air_page.action_btn.update()
        self.consent_overlay.update()
        self.consent_overlay.allow_btn.update()
        self.consent_overlay.deny_btn.update()
        for w in (self.mic,self.mix,self.path,self.zalo,self.light,self.enabled,self.play,self.skip,self.restart,self.close_btn):
            w.update()
        for i in range(self.pages.count()):
            self.pages.widget(i).update()
        self.update()

    def sync(self):
        data=self.hub.data
        level,ac=data.get("power",(None,False))
        self.backdrop.level,self.backdrop.ac=level,ac
        self.backdrop.setToolTip("Đang cắm sạc" if ac else "Đang dùng pin")
        self.backdrop.update()
        self.brand_btn.set_width(level is not None)
        self.refresh_brand()
        self.pages.widget(0).update()
        self.mic.setEnabled(data.get("mute") is not None)
        self.mic.setToolTip("Bật micro" if data.get("mute") else "Tắt micro")
        self.mic.update()
        outputs=data.get("outputs",{})
        current=data.get("default")
        key=(outputs,current,data.get("levels"))
        if key!=self.last_out and not self.out.view().isVisible():
            self.last_out=key
            self.out.clear()
            for device,name in outputs.items():
                charge=battery_for(name,data.get("levels",{}))
                self.out.addItem(name if charge is None else f"{charge}%  ·  {name}",device)
            self.out.setCurrentIndex(self.out.findData(current))
            self.out.setPlaceholderText("Chọn thiết bị âm thanh")
        value=data.get("brightness")
        if self.pending_light==value:
            self.pending_light=None
        if not self.light.isSliderDown() and not self.debounce.isActive() and self.pending_light is None:
            self.light.setEnabled(value is not None)
            self.light.blockSignals(True)
            self.light.setValue(value or 1)
            self.light.blockSignals(False)
        path=self.hub.downloads.folder
        self.path.detail=self.path.fontMetrics().elidedText(path.name or str(path),Qt.ElideMiddle,155) if path else ""
        self.path.setToolTip(str(path or ""))
        self.path.update()
        self.refresh_focus()

    def light_changed(self,n):
        if not self.debounce.isActive():
            self.debounce.start(85)

    def apply_light(self):
        value=self.light.value()
        if value!=self.pending_light and (self.pending_light is not None or value!=self.hub.data.get("brightness")):
            self.pending_light=value
            self.hub.hardware.request("screen",value)

    def change_mic(self):
        muted=self.hub.data.get("mute")
        if muted is not None:
            self.hub.hardware.request("mic",not muted)

    def output(self,i):
        device=self.out.itemData(i)
        if device and device!=self.hub.data.get("default"):
            self.hub.hardware.request("output",device)

    def mixer(self):
        self.hide()
        self.hub.bar.show_mixer()

    def folder(self):
        path=QFileDialog.getExistingDirectory(self,"Theo dõi tệp tải về",str(self.hub.downloads.folder))
        if path:
            self.hub.downloads.start(path)
            self.hub.bar.settings.setValue("downloads",path)
            self.sync()

    def zalo_toggle(self,enabled):
        self.hub.zalo.enabled=enabled
        self.hub.bar.settings.setValue("zalo",enabled)
        if self.hub.event and self.hub.event[0]=="zalo":
            self.hub.dismiss()

    def refresh_focus(self):
        f=self.hub.focus
        self.pages.widget(2).update()
        self.play.icon_id=0xe769 if f.end else 0xe768
        self.play.setText("Tạm dừng" if f.end else "Tiếp tục" if f.left else "Bắt đầu")
        self.play.setAccessibleName(self.play.text())
        self.skip.setEnabled(f.active())

    def toggle(self):
        self.hub.focus.toggle()
        self.refresh_focus()
        self.hub._sync_timer()

    def reset(self):
        self.hub.focus.stop()
        self.refresh_focus()
        self.hub._sync_timer()

    def next(self):
        self.hub.focus.advance()
        self.refresh_focus()
        self.hub._sync_timer()

    def history_toggle(self,enabled):
        self.hub.history.set_enabled(enabled)
        self.hub.bar.settings.setValue("history",enabled)

    def refresh_list(self):
        self.list.clear()
        history=self.hub.history
        self.list.setVisible(bool(history.items))
        self.clear_btn.setVisible(bool(history.items))
        self.pages.widget(3).update()
        for _,v in history.items:
            if isinstance(v,str):
                item=QListWidgetItem(" ".join(v[:140].split()))
            else:
                pix=QPixmap.fromImage(v.scaled(100,65,Qt.KeepAspectRatio,Qt.SmoothTransformation))
                item=QListWidgetItem(QIcon(pix),f"Ảnh  ·  {v.width()} × {v.height()}")
            self.list.addItem(item)

    def select(self,item):
        i=self.list.row(item)
        if 0<=i<len(self.hub.history.items):
            self.hub.history.select(i)
            self.hide()

    def reject(self):
        if self.rename_overlay.isVisible():
            self.rename_overlay.cancel()
            return
        if self.consent_overlay.isVisible():
            self.consent_overlay.hide()
            return
        if self.gallery.isVisible():
            self.close_gallery()
            return
        super().reject()

    def showEvent(self,e):
        super().showEvent(e)
        if self.hub.data.get("brightness") is None:
            self.hub.hardware.request("refresh")
        self.hub._sync_timer()

    def hideEvent(self,e):
        self.close_gallery()
        if self.rename_overlay.isVisible():
            self.rename_overlay.hide()
        if self.consent_overlay.isVisible():
            self.consent_overlay.hide()
        self.backdrop.cached=None
        self.backdrop.season=None
        super().hideEvent(e)
        self.hub._sync_timer()
        wincom.trim_memory()

    def changeEvent(self,e):
        from PySide6.QtCore import QEvent
        if e.type()==QEvent.ActivationChange:
            if self.isActiveWindow():
                if self.pages.currentIndex()==1:
                    self.hub.air.recheck_if_needed()
            elif not QApplication.activePopupWidget() and not QApplication.activeModalWidget():
                self.hide()
        super().changeEvent(e)
