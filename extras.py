"""Controls for local audio sessions, placement and sleep."""
from datetime import date
from time import monotonic
import math
from PySide6.QtCore import Qt,QPoint,QRect,QTimer
from PySide6.QtGui import QColor,QPen,QPixmap,QCursor,QLinearGradient
from PySide6.QtWidgets import (QApplication,QDialog,QFrame,QHBoxLayout,QVBoxLayout,
    QLabel,QPushButton,QSlider,QWidget,QScrollArea)
import wincom
from scenes import R,P,rounded,font,label,color,panorama,dissolved_panorama,gradient,spot,THEMES,APP_NAME,LIGHT_ACCENTS
from desktop import on_top
from panel_ui import WHITE,SOFT,ACCENTS,painter,box,glyph,hover,init,Action,theme_of,is_light,accent_for,pal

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
        light=is_light(self)
        c_pal=pal(light)
        w,h=self.width(),self.height()
        track_fill=color("#0f172a",.10 if hover(self) else .06) if light else color(WHITE,.11 if hover(self) else .08)
        box(p,R(0,0,w,h),11,track_fill,c_pal["card_border"])
        val=self.value()
        name_rect=R(47,0,max(20,w-108),h)
        pct_rect=R(w-58,0,44,h)
        pct_text=f"{val}%"
        if val>0:
            accent=accent_for(self)
            start_c=QColor(accent).lighter(115 if light else 110)
            fill_ink="#ffffff" if light else "#101725"
            end=46+(w-46)*val/100
            p.setClipPath(rounded(R(0,0,w,h),11))
            p.fillRect(R(0,0,end,h),gradient(0,0,w,0,start_c,accent))
            if val<99:
                box(p,R(end-7,15,3,17),1.5,color("#ffffff",.35) if light else color("#101725",.26))
            p.setClipping(False)
            icon_id=0xe993 if val<34 else (0xe994 if val<67 else 0xe767)
            glyph(p,icon_id,24,23.5,18,fill_ink)
            for rect,ink in [(R(end,0,w-end,h),c_pal["ink"]),(R(0,0,end,h),fill_ink)]:
                p.save()
                p.setClipRect(rect)
                label(p,name_rect,self.app_name,14,600,ink)
                p.setFont(font(14,600))
                p.setPen(QColor(ink))
                p.drawText(pct_rect,Qt.AlignVCenter|Qt.AlignRight,pct_text)
                p.restore()
        else:
            glyph(p,0xe74f,24,23.5,18,c_pal["soft"])
            label(p,name_rect,self.app_name,14,600,c_pal["soft"])
            p.setFont(font(14,600))
            p.setPen(QColor(c_pal["soft"]))
            p.drawText(pct_rect,Qt.AlignVCenter|Qt.AlignRight,"0%")
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color("#0f172a",.35) if light else color(WHITE,.45),1.5))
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
        self.setFixedSize(398,86+self.card_h+44)
        self.area.setGeometry(16,86,366,self.card_h)
        self.refresh_theme()

    def _brand(self):
        return self.bar.brand if self.bar is not None else APP_NAME

    def refresh_brand(self):
        title=f"{self._brand()} · Âm lượng ứng dụng"
        self.setWindowTitle(title)
        self.setAccessibleName(title)

    def theme_index(self):
        return self.bar.theme if self.bar is not None else ((date.today().month-2)%12)//3

    def refresh_theme(self):
        light=is_light(self)
        handle="#a8b2c2" if light else "#576071"
        self.area.setStyleSheet(f"""
        QScrollArea,QWidget#list {{background:transparent;border:0;}}
        QScrollBar:vertical {{background:transparent;width:6px;margin:6px 2px 6px 0;}}
        QScrollBar::handle:vertical {{background:{handle};border-radius:3px;min-height:24px;}}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
        QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:transparent;}}
        """)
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
        light=is_light(self)
        c_pal=pal(light)
        accent=accent_for(self)
        edge=rounded(R(.5,.5,w-1,h-1),12)
        p.setClipPath(edge)
        p.fillRect(self.rect(),c_pal["surface"])
        p.fillRect(self.rect(),gradient(0,0,0,h,c_pal["sheen_top"],color("white",0),c_pal["sheen_bot"]))
        ratio=self.devicePixelRatioF()
        if self.season!=(theme,ratio,light):
            self.cached=QPixmap(round(398*ratio),round(128*ratio))
            self.cached.setDevicePixelRatio(ratio)
            self.cached.fill(Qt.transparent)
            q=painter(self.cached)
            dissolved_panorama(q,398,128,theme,ratio,base_alpha=0.80 if light else 0.94,scale_h=142,fade_bottom=True,light=light)
            q.end()
            self.season=(theme,ratio,light)
        p.drawPixmap(0,0,self.cached)
        title_w=120 if self.bar is not None else 155
        label(p,R(144,15,title_w,32),"Bộ trộn",20,700,c_pal["ink"])
        label(p,R(145,44,title_w,21),"Âm lượng ứng dụng",12,500,c_pal["soft"])
        box(p,R(16,86,366,self.card_h),11,c_pal["card"],c_pal["card_border"])
        if self.count==0:
            cx,cy=199,86+self.card_h/2
            spot(p,cx,cy-12,74,accent,.10)
            glyph(p,0xe9e9,cx,cy-26,28,accent)
            label(p,R(28,cy-2,342,26),"Chưa có ứng dụng phát âm thanh",15,600,c_pal["ink"],True)
            label(p,R(28,cy+25,342,20),"Phát âm thanh rồi bấm Làm mới.",13,450,c_pal["soft"],True)
        foot_rect=R(22,h-38,354,28)
        if self.error_text:
            label(p,foot_rect,self.error_text,12,500,c_pal["mic_off"])
        elif self.count>0:
            label(p,foot_rect,f"{self.count} ứng dụng  ·  Bấm loa để tắt tiếng",12,450,c_pal["soft"])
        else:
            caption=THEMES[theme][0].split(" · ")
            label(p,foot_rect,f"{caption[1]}  ·  {caption[0]}  ·  Đầu ra mặc định",12,450,c_pal["soft"])
        p.setClipping(False)
        p.setPen(QPen(c_pal["border"],1))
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


class ContextMenu(QWidget):
    WIDTH = 296

    def __init__(self, bar):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        self.bar = bar
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.cached = None
        self.season = None
        self.hit = {}
        self.layout_info = {}
        self.hover = ""
        self.pressed = ""
        self.tick_timer = QTimer(self)
        self.tick_timer.setInterval(1000)
        self.tick_timer.timeout.connect(self.update)
        self._build_layout()
        self.setFixedSize(self.WIDTH, self.layout_info["height"])

    def _build_layout(self):
        hit = {}
        divs = []
        y = 10
        hub_rect = R(10, y, 276, 38)
        hit["hub"] = hub_rect
        y += 38
        y += 5
        divs.append(y)
        y += 6
        theme_header_y = y
        y += 22
        swatch_y = y
        swatches = []
        for i in range(4):
            cx = 28 + i * 30
            cy = swatch_y + 17
            r = R(cx - 14, swatch_y + 3, 28, 28)
            swatches.append((i, cx, cy, r))
            hit[f"theme_{i}"] = r
        auto_pill = R(142, swatch_y + 3, 136, 28)
        hit["theme_auto"] = auto_pill
        y += 38
        auto_color_rect = R(10, y, 276, 36)
        hit["auto_color"] = auto_color_rect
        y += 36
        y += 5
        divs.append(y)
        y += 6
        sleep_y = y
        secs = self.bar.sleep.remaining()
        sleep_pills = []
        sleep_cancel = None
        if secs > 0:
            sleep_cancel = R(152, sleep_y + 6, 126, 26)
            hit["sleep_cancel"] = sleep_cancel
        else:
            for idx, mins in enumerate((15, 30, 60)):
                r = R(140 + idx * 48, sleep_y + 6, 42, 26)
                sleep_pills.append((mins, r))
                hit[f"sleep_{mins}"] = r
        y += 38
        dock_rect = None
        if self.bar.floating:
            y += 5
            divs.append(y)
            y += 6
            dock_rect = R(10, y, 276, 36)
            hit["dock"] = dock_rect
            y += 36
        y += 5
        divs.append(y)
        y += 6
        toggles = []
        for key, icon_id, text in (
            ("captions", 0xe7f0, "Lời & phụ đề"),
            ("location", 0xe707, "Định vị thời tiết"),
            ("reduce", 0xec48, "Giảm chuyển động"),
            ("autorun", 0xe7e8, "Mở cùng Windows"),
        ):
            r = R(10, y, 276, 36)
            toggles.append((key, icon_id, text, r))
            hit[key] = r
            y += 36
        y += 6
        divs.append(y)
        y += 6
        quit_rect = R(10, y, 276, 36)
        hit["quit"] = quit_rect
        y += 36
        height = y + 11
        self.hit = hit
        self.layout_info = {
            "height": height,
            "divs": divs,
            "hub": hub_rect,
            "theme_header_y": theme_header_y,
            "swatches": swatches,
            "auto_pill": auto_pill,
            "auto_color": auto_color_rect,
            "sleep_y": sleep_y,
            "sleep_secs": secs,
            "sleep_pills": sleep_pills,
            "sleep_cancel": sleep_cancel,
            "dock": dock_rect,
            "toggles": toggles,
            "quit": quit_rect,
        }

    def resize_for_state(self):
        self._build_layout()
        self.setFixedSize(self.WIDTH, self.layout_info["height"])

    def refresh_theme(self):
        self.season = None
        self.update()

    def popup(self, from_tray=False):
        b = self.bar
        self.setAccessibleName(f"{b.brand} · Menu nhanh")
        self.resize_for_state()
        self.hover = ""
        self.pressed = ""
        if from_tray:
            pt = QCursor.pos()
            screen = QApplication.screenAt(pt) or QApplication.primaryScreen()
            area = screen.availableGeometry()
            x = pt.x() - self.width() + 20
            y = area.bottom() - self.height() - 8
            x = max(area.left() + 6, min(x, area.right() - self.width() - 5))
            y = max(area.top() + 6, min(y, area.bottom() - self.height() - 5))
            self.move(QPoint(x, y))
        else:
            self.move(anchor(self, b))
        self.show()
        on_top(self)
        self.setFocus()
        self.tick_timer.start()

    def _toggle_state(self, key):
        b = self.bar
        if key == "auto_color":
            return bool(b.auto_color)
        if key == "captions":
            return bool(b.captions)
        if key == "location":
            return b.hub.air.consent == "allow"
        if key == "reduce":
            return bool(b.reduce)
        if key == "autorun":
            return bool(b.is_autorun())
        return False

    def _draw_switch(self, p, x, cy, on, light=False):
        c_pal = pal(light)
        box(p, R(x, cy - 9, 34, 18), 9, c_pal["toggle_on"] if on else c_pal["toggle_off"])
        knob_x = x + 18 if on else x + 2
        box(p, R(knob_x, cy - 7, 14, 14), 7, c_pal["knob"])

    def paintEvent(self, event):
        self._build_layout()
        info = self.layout_info
        b = self.bar
        theme = b.theme
        light = bool(getattr(b, "light", False))
        c_pal = pal(light)
        accent = LIGHT_ACCENTS[theme] if light else ACCENTS[theme]
        w, h = self.width(), self.height()
        p = painter(self)
        edge = rounded(R(0.5, 0.5, w - 1, h - 1), 12)
        p.setClipPath(edge)
        p.fillRect(self.rect(), c_pal["menu_surface"])
        dpr = self.devicePixelRatioF()
        if self.season != (theme, dpr, light):
            self.cached = QPixmap(round(w * dpr), round(78 * dpr))
            self.cached.setDevicePixelRatio(dpr)
            self.cached.fill(Qt.transparent)
            q = painter(self.cached)
            dissolved_panorama(q, w, 78, theme, dpr, base_alpha=0.28 if light else 0.38, scale_h=105, fade_bottom=True, light=light)
            q.end()
            self.season = (theme, dpr, light)
        p.drawPixmap(0, 0, self.cached)
        p.fillRect(self.rect(), gradient(0, 0, 0, h, color("white", 0.35) if light else color("white", 0.03), color("white", 0.0), c_pal["sheen_bot"]))

        for dy in info["divs"]:
            p.fillRect(R(18, dy, 260, 1), c_pal["divider"])

        # 1. Mở Tiện ích
        hub_r = info["hub"]
        if self.hover == "hub":
            box(p, hub_r, 9, c_pal["press"] if self.pressed == "hub" else c_pal["hover"])
        glyph(p, 0xe8a9, 29, hub_r.center().y(), 15.5, accent)
        label(p, R(46, hub_r.top(), 148, hub_r.height()), "Mở Tiện ích", 13.5, 600, c_pal["ink"])
        p.setFont(font(12, 450))
        p.setPen(QColor(c_pal["soft"]))
        p.drawText(R(188, hub_r.top(), 73, hub_r.height()), Qt.AlignVCenter | Qt.AlignRight, "5 thẻ")
        glyph(p, 0xe76c, 273, hub_r.center().y(), 10.5, c_pal["soft"])

        # 2. Nền Hà Nội · <Mùa>
        season_short, landmark = THEMES[theme][0].split(" · ")
        thy = info["theme_header_y"]
        label(p, R(18, thy, 142, 18), f"NỀN HÀ NỘI · {season_short.upper()}", 10.5, 650, c_pal["soft"])
        p.setFont(font(10.5, 500))
        p.setPen(color(c_pal["soft"], 0.78))
        p.drawText(R(160, thy, 118, 18), Qt.AlignVCenter | Qt.AlignRight, landmark)

        ring_base = "#141923" if light else WHITE
        for i, cx, cy, _ in info["swatches"]:
            key = f"theme_{i}"
            g = QLinearGradient(cx - 7, cy - 7, cx + 7, cy + 7)
            g.setColorAt(0, QColor(THEMES[i][1]))
            g.setColorAt(1, QColor(THEMES[i][3]))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(P(cx, cy), 9.5, 9.5)
            if not b.seasonal and b.theme == i:
                p.setPen(QPen(color(ring_base, 0.92 if light else 0.98), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(P(cx, cy), 12.5, 12.5)
            elif self.hover == key:
                p.setPen(QPen(color(ring_base, 0.55 if light else 0.65), 1.25))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(P(cx, cy), 12.5, 12.5)
            elif b.seasonal and b.theme == i:
                p.setPen(QPen(color(ring_base, 0.36 if light else 0.42), 1.2))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(P(cx, cy), 12.5, 12.5)

        ap = info["auto_pill"]
        if b.seasonal:
            fill = color(accent, 0.20 if self.pressed == "theme_auto" else (0.17 if self.hover == "theme_auto" else 0.14 if light else 0.18))
            box(p, ap, 14, fill, color(accent, 0.50))
            label(p, ap, "Tự động theo mùa", 11.5, 600, accent, True)
        else:
            fill = c_pal["press"] if self.pressed == "theme_auto" else (c_pal["soft_btn_hover"] if self.hover == "theme_auto" else c_pal["hover"])
            box(p, ap, 14, fill, c_pal["card_border"] if light else color(WHITE, 0.10))
            label(p, ap, "Tự động theo mùa", 11.5, 500, color(c_pal["ink"], 0.86), True)

        ac_r = info["auto_color"]
        if self.hover == "auto_color":
            box(p, ac_r, 9, c_pal["press"] if self.pressed == "auto_color" else c_pal["hover"])
        glyph(p, 0xe790, 29, ac_r.center().y(), 15, accent if b.auto_color else c_pal["soft"])
        label(p, R(46, ac_r.top(), 190, ac_r.height()), "Hòa màu ảnh bìa", 13, 500, c_pal["ink"])
        self._draw_switch(p, 244, ac_r.center().y(), bool(b.auto_color), light)

        # 3. Hẹn dừng
        sy = info["sleep_y"]
        secs = info["sleep_secs"]
        sleep_ink = "#c25514" if light else "#ffba96"
        sleep_tint = "#c25514" if light else "#ffac87"
        glyph(p, 0xe916, 29, sy + 19, 15.5, (sleep_ink if light else "#ffcc92") if secs > 0 else c_pal["soft"])
        label(p, R(46, sy, 90, 38), "Hẹn dừng", 13, 550, c_pal["ink"])
        if secs > 0:
            cr = info["sleep_cancel"]
            fill = color(sleep_tint, 0.24 if self.pressed == "sleep_cancel" else (0.19 if self.hover == "sleep_cancel" else 0.13 if light else 0.18))
            box(p, cr, 13, fill, color(sleep_tint, 0.45))
            label(p, cr, f"Hủy · {secs // 60}:{secs % 60:02d}", 12, 600, sleep_ink, True)
        else:
            for mins, pr in info["sleep_pills"]:
                pk = f"sleep_{mins}"
                fill = c_pal["press"] if self.pressed == pk else (c_pal["soft_btn_hover"] if self.hover == pk else c_pal["soft_btn"])
                box(p, pr, 13, fill, c_pal["card_border"] if light else color(WHITE, 0.10))
                label(p, pr, f"{mins}p", 11.5, 550, c_pal["ink"], True)

        # 4. Về góc trái Taskbar (contextual when floating)
        dock_r = info["dock"]
        if dock_r is not None:
            fill = color(accent, 0.20 if self.pressed == "dock" else (0.16 if self.hover == "dock" else 0.11 if light else 0.12))
            box(p, dock_r, 9, fill, color(accent, 0.34))
            glyph(p, 0xe90c, 29, dock_r.center().y(), 15, accent)
            label(p, R(46, dock_r.top(), 220, dock_r.height()), "Về góc trái Taskbar", 13, 600, accent)

        # 5. Quick toggles
        for key, icon_id, text, tr in info["toggles"]:
            on = self._toggle_state(key)
            if self.hover == key:
                box(p, tr, 9, c_pal["press"] if self.pressed == key else c_pal["hover"])
            glyph(p, icon_id, 29, tr.center().y(), 15, c_pal["icon_blue"] if on else c_pal["soft"])
            label(p, R(46, tr.top(), 190, tr.height()), text, 13, 500, c_pal["ink"])
            self._draw_switch(p, 244, tr.center().y(), on, light)

        # 6. Exit
        qr = info["quit"]
        if self.hover == "quit":
            box(p, qr, 9, c_pal["danger_press"] if self.pressed == "quit" else c_pal["danger_bg"])
        glyph(p, 0xe711, 29, qr.center().y(), 13, c_pal["danger"])
        label(p, R(46, qr.top(), 220, qr.height()), f"Thoát {b.brand}", 13, 550, c_pal["danger"])

        p.setClipping(False)
        p.setPen(QPen(c_pal["border"], 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(edge)
        p.end()

    def item(self, pt):
        return next((k for k, v in self.hit.items() if v.contains(pt)), "")

    def trigger(self, key):
        b = self.bar
        if key == "hub":
            self.close()
            QTimer.singleShot(0, lambda: b.hub.show(0))
        elif key == "theme_auto":
            b.choose(-1)
            self.update()
        elif key.startswith("theme_"):
            b.choose(int(key.split("_")[1]))
            self.update()
        elif key == "auto_color":
            b.set_color(not b.auto_color)
            self.update()
        elif key.startswith("sleep_"):
            arg = key.split("_")[1]
            b.sleep.start(0 if arg == "cancel" else int(arg))
            self.update()
        elif key == "dock":
            self.close()
            b.reset_position()
        elif key == "captions":
            b.set_captions(not b.captions)
            self.update()
        elif key == "location":
            if b.hub.air.consent == "allow":
                b.hub.air.deny_consent()
            else:
                b.hub.air.grant_consent()
            self.update()
        elif key == "reduce":
            b.set_reduce(not b.reduce)
            self.update()
        elif key == "autorun":
            b.set_autorun(not b.is_autorun())
            self.update()
        elif key == "quit":
            self.close()
            QApplication.quit()

    def mouseMoveEvent(self, e):
        k = self.item(e.position())
        if k != self.hover:
            self.hover = k
            self.setCursor(Qt.PointingHandCursor if k else Qt.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.pressed = self.item(e.position())
            self.update()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            k = self.item(e.position())
            prev = self.pressed
            self.pressed = ""
            if k and k == prev:
                self.trigger(k)
            else:
                self.update()
            return
        super().mouseReleaseEvent(e)

    def leaveEvent(self, e):
        if self.hover or self.pressed:
            self.hover = ""
            self.pressed = ""
            self.update()
        super().leaveEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(e)

    def hideEvent(self, e):
        self.tick_timer.stop()
        self.cached = None
        self.season = None
        self.hover = ""
        self.pressed = ""
        super().hideEvent(e)
