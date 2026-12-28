"""Kenamic quick panel. Native Qt controls retain keyboard and screen-reader support."""
from PySide6.QtCore import Qt,QVariantAnimation,QEasingCurve,QSize,QPointF
from PySide6.QtGui import QPainter,QColor,QPen,QPixmap,QPainterPath,QIcon,QFontMetricsF
from PySide6.QtWidgets import (QApplication,QWidget,QSlider,QCheckBox,QPushButton,
    QComboBox,QLabel,QLineEdit,QListWidget,QVBoxLayout,QHBoxLayout,QStackedWidget,QListView)
from scenes import R,P,rounded,font,icon_font,label,color,dissolved_panorama,gradient,spot,THEMES,GROUPS,APP_NAME,LIGHT_ACCENTS,ACCENTS,thumbnail

WHITE="#f8f9ff"
SOFT="#b1bdcd"

def is_light(w):
    win=w.window() if w is not None else None
    if win is None:
        return False
    lm=getattr(win,"light_mode",None)
    if lm is not None:
        return bool(lm)
    if hasattr(win,"hub") and hasattr(win.hub,"bar"):
        return bool(getattr(win.hub.bar,"light",False))
    if hasattr(win,"bar"):
        return bool(getattr(win.bar,"light",False))
    return bool(getattr(win,"light",False))

def accent_for(w):
    return (LIGHT_ACCENTS if is_light(w) else ACCENTS)[theme_of(w)]

def pal(light=False):
    if light:
        return {
            "surface": color("#f4f6fa", 0.96),
            "menu_surface": color("#f5f7fb", 0.97),
            "ink": "#141923",
            "soft": "#526075",
            "card": color("#ffffff", 0.72),
            "card_border": color("#0f172a", 0.08),
            "border": color("#0f172a", 0.13),
            "divider": color("#0f172a", 0.09),
            "hover": color("#0f172a", 0.055),
            "press": color("#0f172a", 0.10),
            "soft_btn": color("#0f172a", 0.075),
            "soft_btn_hover": color("#0f172a", 0.13),
            "tab_bg": color("#0f172a", 0.07),
            "tab_pill": color("#ffffff", 0.94),
            "tab_pill_border": color("#0f172a", 0.08),
            "toggle_on": "#1ea86e",
            "toggle_off": "#bfc7d4",
            "knob": "#ffffff",
            "icon_blue": "#2668b8",
            "icon_purple": "#6e4ec4",
            "icon_amber": "#b86b14",
            "mic_on": "#13875e",
            "mic_off": "#c25420",
            "primary_ink": "#ffffff",
            "disabled": "#8b96a8",
            "danger": "#c9363c",
            "danger_bg": color("#dc2626", 0.10),
            "danger_press": color("#dc2626", 0.17),
            "overlay_scrim": color("#0f172a", 0.34),
            "overlay_top": "#ffffff",
            "overlay_bot": "#f2f5fa",
            "sheen_top": color("white", 0.55),
            "sheen_bot": color("#0f172a", 0.04),
            "battery_ok": "#178f5c",
            "battery_low": "#c9363c",
            "battery_bolt": "#ffffff",
        }
    return {
        "surface": color("#1c1e22", 0.93),
        "menu_surface": color("#1c1e22", 0.96),
        "ink": WHITE,
        "soft": SOFT,
        "card": color(WHITE, 0.055),
        "card_border": color(WHITE, 0.06),
        "border": color(WHITE, 0.13),
        "divider": color(WHITE, 0.095),
        "hover": color(WHITE, 0.05),
        "press": color(WHITE, 0.10),
        "soft_btn": color(WHITE, 0.09),
        "soft_btn_hover": color(WHITE, 0.17),
        "tab_bg": color("#000000", 0.28),
        "tab_pill": color("#ffffff", 0.14),
        "tab_pill_border": color(WHITE, 0.08),
        "toggle_on": "#38cc8d",
        "toggle_off": "#535a6b",
        "knob": WHITE,
        "icon_blue": "#88bbff",
        "icon_purple": "#bda6ff",
        "icon_amber": "#ffcc80",
        "mic_on": "#89dec1",
        "mic_off": "#ffac87",
        "primary_ink": "#101725",
        "disabled": "#747f92",
        "danger": "#ff8c88",
        "danger_bg": color("#ff6b6b", 0.14),
        "danger_press": color("#ff6b6b", 0.22),
        "overlay_scrim": color("#090d16", 0.72),
        "overlay_top": "#22252b",
        "overlay_bot": "#181a1f",
        "sheen_top": color("white", 0.035),
        "sheen_bot": color("black", 0.14),
        "battery_ok": "#7be5ad",
        "battery_low": "#ff8c88",
        "battery_bolt": "#102827",
    }

def painter(widget):
    p=QPainter(widget)
    p.setRenderHints(QPainter.Antialiasing|QPainter.TextAntialiasing|QPainter.SmoothPixmapTransform)
    return p

def box(p,r,rad,fill,stroke=None):
    p.setPen(QPen(QColor(stroke),1) if stroke else Qt.NoPen)
    p.setBrush(QColor(fill))
    p.drawRoundedRect(r,rad,rad)

def glyph(p,symbol,x,y,size,ink):
    p.setFont(icon_font(size))
    p.setPen(QColor(ink))
    p.drawText(R(x-18,y-18,36,36),Qt.AlignCenter,chr(symbol))

def tween(widget):
    anim=QVariantAnimation(widget)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.setDuration(175)
    def show(value):
        widget.pos_anim=value
        widget.update()
    anim.valueChanged.connect(show)
    return anim

def move_to(widget,end):
    widget.motion.stop()
    if not widget.isVisible() or widget.window().hub.bar.reduce:
        widget.pos_anim=float(end)
        widget.update()
        return
    widget.motion.setStartValue(float(widget.pos_anim))
    widget.motion.setEndValue(float(end))
    widget.motion.start()

def hover(w):
    return w.underMouse() or w.hasFocus()

def init(w,desc):
    w.setAccessibleName(desc)
    w.setCursor(Qt.PointingHandCursor)
    w.setAttribute(Qt.WA_Hover)
    if isinstance(w,QPushButton):
        w.setAutoDefault(False)

def theme_of(w):
    win=w.window()
    if hasattr(win,"theme_index"):
        return win.theme_index()
    if hasattr(win,"hub"):
        return win.hub.bar.theme
    return 0

class Action(QPushButton):
    def __init__(self,parent,rect,name,clicked,icon,mode="row",tint=None):
        super().__init__(name,parent)
        init(self,name)
        self.mode,self.icon_id=mode,icon
        self.tint=tint
        self.detail=""
        self.setGeometry(*rect)
        self.clicked.connect(clicked)
        if self.mode in ("circle","close"):
            self.setToolTip(name)

    def paintEvent(self,event):
        p=painter(self)
        light=is_light(self)
        c_pal=pal(light)
        accent=accent_for(self)
        w,h=self.width(),self.height()
        ink=c_pal["ink"] if self.isEnabled() else c_pal["disabled"]
        active=hover(self) and self.isEnabled()
        if self.mode in ("circle","close","primary","soft"):
            main=self.mode=="primary"
            soft=self.mode=="soft"
            c=QColor(accent) if main else (c_pal["soft_btn_hover"] if active else c_pal["soft_btn"])
            if self.isDown():
                c=QColor(c).darker(115 if light else 120)
            box(p,R(0,0,w,h),h/2,c)
            if main:
                p_ink=c_pal["primary_ink"]
                if self.icon_id:
                    glyph(p,self.icon_id,26,h/2,15,p_ink)
                    label(p,R(33,0,w-48,h),self.text(),14,650,p_ink,True)
                else:
                    label(p,R(10,0,w-20,h),self.text(),14,650,p_ink,True)
            elif soft:
                label(p,R(10,0,w-20,h),self.text(),14,600,ink,True)
            else:
                glyph(p,self.icon_id,w/2,h/2,11 if self.mode=="close" else 16,ink)
        elif self.mode=="mic":
            if active:
                box(p,R(1,1,w-2,h-2),10,c_pal["press"] if self.isDown() else c_pal["hover"])
            cy=h/2
            muted=self.window().hub.data.get("mute")
            glyph(p,0xe720 if not muted else 0xf781,23,cy,18,c_pal["mic_on"] if muted==False else c_pal["mic_off"])
            label(p,R(46,cy-22,115,24),"Micro",14,550,c_pal["ink"])
            label(p,R(46,cy-1,115,22),{True:"Đã tắt",False:"Đang bật",None:"Không có"}[muted],12,450,c_pal["soft"])
            if self.isEnabled():
                box(p,R(133,cy-9.5,33,19),9.5,c_pal["toggle_on"] if not muted else c_pal["toggle_off"])
                box(p,R(135 if muted else 149,cy-7.5,15,15),7.5,c_pal["knob"])
        else:
            if active:
                box(p,R(1,1,w-2,h-2),10,c_pal["press"] if self.isDown() else c_pal["hover"])
            icon_ink=accent if self.tint=="accent" else c_pal.get(self.tint,self.tint)
            if not icon_ink:
                icon_ink=c_pal["icon_amber"] if self.detail else c_pal["icon_purple"]
            glyph(p,self.icon_id,24,h/2,17,icon_ink)
            label(p,R(47,0,w-80,h),self.text(),14,550,c_pal["ink"])
            if self.detail:
                p.setFont(font(13,450))
                p.setPen(QColor(c_pal["soft"]))
                p.drawText(R(164,0,w-198,h),Qt.AlignVCenter|Qt.AlignRight,self.detail)
            glyph(p,0xe76c,w-19,h/2,11,c_pal["soft"])
        p.end()

class BrandButton(QPushButton):
    def __init__(self,parent,clicked):
        super().__init__(parent)
        init(self,"Đổi tên hiển thị")
        self.setToolTip("Đổi tên hiển thị")
        self.setGeometry(138,14,122,34)
        self.clicked.connect(clicked)

    def set_width(self,has_battery):
        self.setGeometry(138,14,122 if has_battery else 200,34)

    def paintEvent(self,event):
        p=painter(self)
        ink=pal(is_light(self))["ink"]
        w,h=self.width(),self.height()
        name=self.window().hub.bar.brand
        hovered=hover(self)
        label(p,R(6,1,max(20,w-(28 if hovered else 8)),32),name,20,700,color(ink,.78 if self.isDown() else 1.0))
        if hovered:
            tw=min(QFontMetricsF(font(20,700)).horizontalAdvance(name),max(0,w-30))
            glyph(p,0xe70f,6+tw+13,17,12.5,color(ink,.78))
        p.end()

class RenameOverlay(QWidget):
    def __init__(self,panel):
        super().__init__(panel)
        self.panel=panel
        self.card_rect=R(24,134,350,214)
        self.setGeometry(0,0,398,489)
        self.hide()
        self.input=QLineEdit(self)
        self.input.setFont(font(14,600))
        self.input.setGeometry(42,204,314,42)
        self.input.setMaxLength(24)
        self.input.setPlaceholderText(APP_NAME)
        self.input.setAccessibleName("Tên hiển thị")
        self.input.textChanged.connect(lambda _:self.update())
        self.input.returnPressed.connect(self.submit)
        self.reset_btn=Action(self,(42,286,40,40),"Đặt lại về "+APP_NAME,self.reset_default,0xe72c,"circle")
        self.cancel_btn=Action(self,(92,286,114,40),"Hủy",self.cancel,0,"soft")
        self.save_btn=Action(self,(216,286,140,40),"Lưu tên",self.submit,0xe73e,"primary")
        self.refresh_theme()

    def refresh_theme(self):
        light=is_light(self)
        accent=accent_for(self)
        if light:
            self.input.setStyleSheet(f"""QLineEdit{{background:#ffffff;color:#141923;border:1.5px solid #c3cbd8;
                border-radius:12px;padding:0 13px;
                selection-background-color:#cde0f7;}}
                QLineEdit:focus{{border-color:{accent};}}""")
        else:
            self.input.setStyleSheet(f"""QLineEdit{{background:#101520;color:#f8f9ff;border:1.5px solid #39455b;
                border-radius:12px;padding:0 13px;
                selection-background-color:#364664;}}
                QLineEdit:focus{{border-color:{accent};}}""")
        for btn in (self.reset_btn,self.cancel_btn,self.save_btn):
            btn.update()
        self.update()

    def open(self,current_name):
        self.refresh_theme()
        self.input.setText(current_name)
        self.input.selectAll()
        self.show()
        self.raise_()
        self.input.setFocus()

    def cancel(self):
        self.hide()
        self.panel.setFocus()

    def reset_default(self):
        self.input.setText(APP_NAME)
        self.input.selectAll()
        self.input.setFocus()

    def submit(self):
        text=self.input.text()
        self.hide()
        self.panel.apply_rename(text)

    def paintEvent(self,event):
        p=painter(self)
        c_pal=pal(is_light(self))
        accent=accent_for(self)
        outer=rounded(R(.5,.5,397,488),12)
        p.setClipPath(outer)
        p.fillRect(self.rect(),c_pal["overlay_scrim"])
        card=self.card_rect
        p.setPen(QPen(c_pal["border"],1))
        p.setBrush(gradient(0,card.top(),0,card.bottom(),c_pal["overlay_top"],c_pal["overlay_bot"]))
        p.drawRoundedRect(card,14,14)
        box(p,R(42,152,36,36),11,color(accent,.14))
        glyph(p,0xe70f,60,170,16,accent)
        label(p,R(88,150,266,24),"Đổi tên hiển thị",16,650,c_pal["ink"])
        label(p,R(88,172,266,18),"Hiển thị trên Island, bảng điều khiển và khay",12,450,c_pal["soft"])
        label(p,R(44,252,262,20),"Để trống để dùng mặc định "+APP_NAME,12,450,c_pal["soft"])
        p.setFont(font(12,500))
        p.setPen(QColor(c_pal["soft"]))
        p.drawText(R(306,252,50,20),Qt.AlignVCenter|Qt.AlignRight,f"{len(self.input.text().strip())}/24")
        p.end()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton and not self.card_rect.contains(e.position()):
            self.cancel()
            return
        super().mousePressEvent(e)

class Tabs(QWidget):
    def __init__(self,owner,names=("Tổng quan","Không khí","Pomodoro","Clipboard","Cập nhật"),rect=(16,86,366,38)):
        super().__init__(owner)
        self.setGeometry(*rect)
        self.step=(self.width()-6)/len(names)
        self.pos_anim=0.
        self.motion=tween(self)
        self.buttons=[]
        for i,name in enumerate(names):
            button=QPushButton(name,self)
            button.setCheckable(True)
            init(button,name)
            button.setFocusPolicy(Qt.TabFocus)
            button.setGeometry(3+round(self.step*i),3,round(self.step),32)
            button.clicked.connect(lambda checked=False,i=i:owner.tab(i))
            self.buttons.append(button)
        self.refresh_theme()

    def refresh_theme(self):
        light=is_light(self)
        qss=("""QPushButton{background:transparent;border:0;color:#526075;font:600 12px 'Segoe UI';}
            QPushButton:checked,QPushButton:hover{color:#141923;}
            QPushButton:focus{border:1px solid #6b7c96;border-radius:7px;}""" if light else
             """QPushButton{background:transparent;border:0;color:#b1bcce;font:600 12px 'Segoe UI';}
            QPushButton:checked,QPushButton:hover{color:white;}
            QPushButton:focus{border:1px solid #93a4c2;border-radius:7px;}""")
        for button in self.buttons:
            button.setStyleSheet(qss)
        self.update()

    def paintEvent(self,event):
        p=painter(self)
        c_pal=pal(is_light(self))
        box(p,R(0,0,self.width(),38),10,c_pal["tab_bg"])
        x=3+self.step*self.pos_anim
        box(p,R(x+.5,3.5,self.step-1,31),7,c_pal["tab_pill"],c_pal["tab_pill_border"])
        p.end()

class Toggle(QCheckBox):
    def __init__(self,parent,y,text,checked,slot,icon,height=47):
        super().__init__(text,parent)
        init(self,text)
        self.setGeometry(0,y,366,height)
        self.icon_id=icon
        self.setChecked(checked)
        self.pos_anim=float(checked)
        self.motion=tween(self)
        self.toggled.connect(lambda state:move_to(self,state))
        self.toggled.connect(slot)

    def hitButton(self,pos):
        return self.rect().contains(pos)

    def paintEvent(self,event):
        p=painter(self)
        c_pal=pal(is_light(self))
        h=self.height()
        cy=h/2
        if not self.isEnabled():
            p.setOpacity(.48)
        if hover(self):
            box(p,R(1,1,364,h-2),10,c_pal["hover"])
        glyph(p,self.icon_id,24,cy,17,c_pal["icon_blue"])
        label(p,R(47,0,245,h),self.text(),14,550,c_pal["ink"])
        x=311
        box(p,R(x,cy-11,40,22),11,c_pal["toggle_off"])
        box(p,R(x,cy-11,40,22),11,color(c_pal["toggle_on"],self.pos_anim))
        box(p,R(x+2+18*self.pos_anim,cy-9,18,18),9,c_pal["knob"])
        p.end()

class PanelCombo(QComboBox):
    def __init__(self,parent,description):
        super().__init__(parent)
        init(self,description)
        self.setView(QListView())
        self.refresh_theme()

    def refresh_theme(self):
        if is_light(self):
            self.setStyleSheet("""QComboBox QAbstractItemView {background:#ffffff;color:#141923;padding:5px;
            border:1px solid #cbd5e1;outline:0;} QComboBox QAbstractItemView::item {padding:9px;border-radius:7px;}
            QComboBox QAbstractItemView::item:selected{background:#e2e8f0;color:#141923;}""")
        else:
            self.setStyleSheet("""QComboBox QAbstractItemView {background:#1b2230;color:white;padding:5px;
            border:1px solid #455269;outline:0;} QComboBox QAbstractItemView::item {padding:9px;border-radius:7px;}
            QComboBox QAbstractItemView::item:selected{background:#364664;}""")
        self.update()

class WallpaperFilter(PanelCombo):
    def __init__(self,owner):
        super().__init__(owner,"Nhóm hình nền")
        self.setFont(font(13,550))
        for title,items in zip(("Tất cả",*GROUPS),owner.groups):
            self.addItem(f"{title}  ·  {len(items)}")
        self.currentIndexChanged.connect(owner.tab)

    def wheelEvent(self,event):
        event.ignore()  # Scroll the gallery without accidentally changing group.

    def paintEvent(self,event):
        p=painter(self)
        c=pal(is_light(self))
        box(p,R(.5,.5,self.width()-1,self.height()-1),9,
            c["soft_btn_hover"] if hover(self) else c["soft_btn"],
            c["icon_blue"] if self.hasFocus() else c["card_border"])
        label(p,R(12,0,self.width()-40,self.height()),self.currentText(),13,600,c["ink"])
        glyph(p,0xe70d,self.width()-17,self.height()/2,11,c["soft"])
        p.end()

class WallpaperTile(QPushButton):
    def __init__(self,owner,index):
        super().__init__(owner)
        self.index=index
        self.bar=owner.bar
        self.setCheckable(True)
        scene=THEMES[index]
        init(self,scene.title+" · "+scene.subtitle)
        self.clicked.connect(lambda:self.bar.choose(index))

    def enterEvent(self,e):
        super().enterEvent(e)
        self.bar.preview_wallpaper(self.index)

    def leaveEvent(self,e):
        super().leaveEvent(e)
        if self.bar.preview==self.index:
            self.bar.preview_wallpaper(None)

    def paintEvent(self,e):
        p=painter(self)
        c=pal(is_light(self))
        scene=THEMES[self.index]
        selected=self.isChecked()
        p.translate(0,(self.height()-69)/2)
        if selected or hover(self):
            box(p,R(2,-4,179,self.height()-4),10,color(c["icon_blue"],.12) if selected else c["hover"],
                c["icon_blue"] if self.hasFocus() else None)
        p.save()
        p.setClipPath(rounded(R(10,12,49,44),7))
        p.drawPixmap(R(10,12,49,44),thumbnail(self.index),R(0,0,98,88))
        p.restore()
        label(p,R(68,14,111,21),scene.title,13,600,c["ink"])
        label(p,R(68,35,111,18),scene.subtitle,12,450,c["soft"])
        if selected:
            box(p,R(46,44,17,17),8.5,c["icon_blue"],c["surface"])
            glyph(p,0xe73e,54.5,52.5,10,c["primary_ink"])
        p.end()

class WallpaperPicker(QWidget):
    def __init__(self,panel):
        super().__init__(panel)
        self.bar=panel.hub.bar
        self.setGeometry(16,86,366,387)
        self.back=QPushButton("  ←  Hình nền",self)
        init(self.back,"Quay lại Tổng quan")
        self.back.setGeometry(0,0,100,38)
        self.back.clicked.connect(panel.close_gallery)
        keys={scene.key:i for i,scene in enumerate(THEMES)}
        self.groups=[list(range(len(THEMES)))]+[[keys[k] for k in group] for group in GROUPS.values()]
        self.filters=WallpaperFilter(self)
        self.prev=QPushButton("‹",self)
        self.next=QPushButton("›",self)
        for btn,x,name,delta in ((self.prev,251,"Trang trước",-1),(self.next,332,"Trang sau",1)):
            init(btn,name)
            btn.setGeometry(x,2,34,34)
            btn.clicked.connect(lambda checked=False,d=delta:self.show_page(self.page+d))
        self.tiles=[WallpaperTile(self,i) for i in range(len(THEMES))]
        self.daily=Toggle(self,310,"Tự đổi nền mỗi ngày",self.bar.daily,self.bar.set_daily,0xe895)
        self.tab(0)
        self.refresh()
        self.hide()

    PAGE_SIZE=6
    ROW_HEIGHT=82
    GRID_Y=50

    def tab(self,index):
        if self.filters.currentIndex()!=index:
            self.filters.setCurrentIndex(index)
            return
        self.group=self.groups[index]
        self.count=len(self.group)
        self.pages=(self.count+self.PAGE_SIZE-1)//self.PAGE_SIZE
        selected=self.bar.theme
        self.show_page(self.group.index(selected)//self.PAGE_SIZE if selected in self.group else 0)

    def show_page(self,page):
        self.bar.preview_wallpaper(None)
        self.page=max(0,min(page,self.pages-1))
        start=self.page*self.PAGE_SIZE
        visible=self.group[start:start+self.PAGE_SIZE]
        self.rows=(len(visible)+1)//2
        for tile in self.tiles:
            if tile.index not in visible:
                tile.hide()
        last=self.next
        for pos,index in enumerate(visible):
            tile=self.tiles[index]
            tile.setGeometry(183*(pos%2),self.GRID_Y+self.ROW_HEIGHT*(pos//2),183,self.ROW_HEIGHT)
            tile.show()
            QWidget.setTabOrder(last,tile)
            last=tile
        QWidget.setTabOrder(last,self.daily)
        self.daily.move(0,self.GRID_Y+self.ROW_HEIGHT*self.rows+14)
        self.filters.setGeometry(106 if self.pages>1 else 228,2,138,34)
        self.prev.setVisible(self.pages>1)
        self.next.setVisible(self.pages>1)
        self.prev.setEnabled(self.page>0)
        self.next.setEnabled(self.page+1<self.pages)
        self.update()

    def wheelEvent(self,e):
        if self.pages>1 and e.angleDelta().y():
            self.show_page(self.page+(-1 if e.angleDelta().y()>0 else 1))
            e.accept()
        else:
            e.ignore()

    def refresh(self):
        c=pal(is_light(self))
        self.back.setStyleSheet("QPushButton{border:none;text-align:left;border-radius:9px;"
            "font:600 14px 'Segoe UI';color:"+c["ink"]+";background:transparent;}"
            "QPushButton:hover,QPushButton:focus{background:"+c["soft_btn"].name(QColor.HexArgb)+";}")
        for button in (self.prev,self.next):
            button.setStyleSheet("QPushButton{border:none;border-radius:8px;font:22px 'Segoe UI';color:"
                +c["ink"]+";background:transparent;}QPushButton:hover,QPushButton:focus{background:"
                +c["soft_btn"].name(QColor.HexArgb)+";}QPushButton:disabled{color:"+c["soft"]+";}")
        self.filters.refresh_theme()
        for tile in self.tiles:
            tile.setChecked(tile.index==self.bar.theme)
            tile.update()
        self.daily.setChecked(self.bar.daily)
        self.daily.update()
        self.update()

    def paintEvent(self,e):
        p=painter(self)
        c=pal(is_light(self))
        if self.pages>1:
            label(p,R(285,0,47,38),f"{self.page+1} / {self.pages}",13,600,c["ink"],True)
        for y,h in ((self.GRID_Y,self.ROW_HEIGHT*self.rows),(self.daily.y(),47)):
            box(p,R(.5,y+.5,365,h-1),11,c["card"],c["card_border"])
        for i in range(min(self.PAGE_SIZE,self.count-self.page*self.PAGE_SIZE)):
            x,y=(i%2)*183,self.GRID_Y+(i//2)*self.ROW_HEIGHT
            if i%2:
                p.fillRect(R(x,y+13,1,self.ROW_HEIGHT-26),c["divider"])
            if i>=2:
                p.fillRect(R(x+10,y,163,1),c["divider"])
        p.end()

class Output(PanelCombo):
    def __init__(self,parent):
        super().__init__(parent,"Thiết bị phát")
        self.setGeometry(0,0,366,56)

    def paintEvent(self,event):
        p=painter(self)
        c_pal=pal(is_light(self))
        h=self.height()
        cy=h/2
        if hover(self):
            box(p,R(1,1,364,h-2),10,c_pal["hover"])
        glyph(p,0xe767,24,cy,18,c_pal["icon_blue"])
        label(p,R(47,cy-23,260,20),"Đầu ra âm thanh",12,450,c_pal["soft"])
        label(p,R(47,cy-5,285,28),self.currentText() or "Chọn thiết bị",15,600,c_pal["ink"])
        glyph(p,0xe70d,345,cy,13,c_pal["soft"])
        p.end()

class Light(QSlider):
    def __init__(self,parent):
        super().__init__(Qt.Horizontal,parent)
        self.setGeometry(0,121,366,44)
        self.setRange(1,100)
        init(self,"Độ sáng màn hình")
        self.setToolTip("Độ sáng màn hình")

    def paintEvent(self,event):
        p=painter(self)
        light=is_light(self)
        c_pal=pal(light)
        w,h=self.width(),self.height()
        track_fill=color("#0f172a",.10 if hover(self) else .065) if light else color(WHITE,.11 if hover(self) else .08)
        box(p,R(0,0,w,h),11,track_fill,c_pal["card_border"])
        if self.isEnabled():
            p.setClipPath(rounded(R(0,0,w,h),11))
            end=46+(w-46)*self.value()/100
            p.fillRect(R(0,0,end,h),gradient(0,0,w,0,"#fff8e5","#ffce84"))
            if self.value()<99:
                box(p,R(end-7,(h-18)/2,3,18),1.5,color("#452812",.26))
            p.setClipping(False)
            glyph(p,0xe706,24,h/2,20,"#493521")
            right_ink=c_pal["ink"] if light else WHITE
            for rect,ink in [(R(end,0,w-end,h),right_ink),(R(0,0,end,h),"#342c22")]:
                p.setClipRect(rect)
                label(p,R(47,0,125,h),"Độ sáng",14,600,ink)
                label(p,R(303,0,58,h),f"{self.value()}%",14,600,ink,True)
        else:
            label(p,R(15,0,345,h),"Màn hình không hỗ trợ chỉnh độ sáng",13,500,c_pal["soft"])
        p.end()

    def adjust_at(self,e):
        self.setValue(round((e.position().x()-46)*100/(self.width()-46)))
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.setSliderDown(True)
            self.adjust_at(e)
    def mouseMoveEvent(self,e):
        if self.isSliderDown():
            self.adjust_at(e)
    def mouseReleaseEvent(self,e):
        if self.isSliderDown():
            self.adjust_at(e)
            self.setSliderDown(False)
            self.window().debounce.start(50)

class Page(QWidget):
    def __init__(self,panel,page):
        super().__init__()
        self.panel=panel
        self.page=page
        panel.pages.addWidget(self)

    def paintEvent(self,event):
        p=painter(self)
        light=is_light(self)
        c_pal=pal(light)
        accent=accent_for(self)
        if self.page==0:
            for y,h in [(0,111),(175,162)]:
                box(p,R(0,y,366,h),11,c_pal["card"],c_pal["card_border"])
            for y in (56,229,283):
                p.fillRect(R(46,y,305,.85),c_pal["divider"])
            p.fillRect(R(182,66,1,35),c_pal["divider"])
        elif self.page==2:
            f=self.panel.hub.focus
            spot(p,183,111,102,accent,.09)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color("#0f172a",.11) if light else color(WHITE,.10),5))
            ring=R(98,26,170,170)
            p.drawEllipse(ring)
            ratio=f.remaining()/f.duration() if f.active() else 1.
            p.setPen(QPen(QColor(accent),5,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(ring,90*16,-round(360*16*ratio))
            label(p,R(80,59,206,26),f.stage(),13,600,accent,True)
            label(p,R(72,80,222,56),f.text(),39,650,c_pal["ink"],True)
            dot_off=color("#0f172a",.14) if light else color(WHITE,.18)
            for i in range(4):
                box(p,R(157+i*14,150,10,5),2.5,accent if i<=(f.round-1)%4 else dot_off)
            label(p,R(0,298,366,25),"25 phút tập trung  ·  5 phút nghỉ  ·  Nghỉ dài sau 4 phiên",12,450,c_pal["soft"],True)
        elif self.page==3:
            box(p,R(0,0,366,47),11,c_pal["card"],c_pal["card_border"])
            hist=self.panel.hub.history
            if not hist.items:
                spot(p,183,157,87,accent,.1)
                glyph(p,0xe8c8,183,141,32,accent)
                label(p,R(0,168,366,28),"Chưa có bản sao" if hist.enabled else "Lịch sử đang tắt",16,600,c_pal["ink"],True)
                label(p,R(0,197,366,21),"Sao chép văn bản hoặc ảnh để lưu tại đây." if hist.enabled else "Bật để lưu các bản sao mới trong RAM.",13,450,c_pal["soft"],True)
            label(p,R(8,296,255,36),"Tối đa 20 mục  ·  Tự xóa sau 30 phút",12,450,c_pal["soft"])
        p.end()

class Backdrop(QWidget):
    def __init__(self,panel):
        super().__init__(panel)
        self.panel=panel
        self.setGeometry(0,0,398,489)
        self.cached=None
        self.season=None
        self.level=None
        self.ac=False

    def paintEvent(self,event):
        p=painter(self)
        theme=self.panel.hub.bar.display_theme
        light=is_light(self)
        c_pal=pal(light)
        edge=rounded(R(.5,.5,397,488),12)
        p.setClipPath(edge)
        p.fillRect(self.rect(),c_pal["surface"])
        p.fillRect(self.rect(),gradient(0,0,0,488,c_pal["sheen_top"],color("white",0),c_pal["sheen_bot"]))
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
        label(p,R(145,45,153,20),THEMES[theme].title,12,500,c_pal["soft"])
        if self.level is not None:
            label(p,R(251,24,60,32),str(self.level)+"%",13,600,c_pal["ink"],True)
            x,y=305,33
            bat_edge=color("#141923",.55) if light else color(WHITE,.68)
            box(p,R(x,y,25,14),4,color(WHITE,.02),bat_edge)
            box(p,R(x+26.5,y+4,2,6),1,color("#141923",.50) if light else color(WHITE,.64))
            fill=c_pal["battery_ok"] if self.ac else (c_pal["battery_low"] if self.level<20 else c_pal["ink"])
            box(p,R(x+2,y+2,21*self.level/100,10),2,fill)
            if self.ac:
                glyph(p,0xe945,x+12.5,y+7,10,c_pal["battery_bolt"])
        p.setClipping(False)
        p.setPen(QPen(c_pal["border"],1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(edge)
        p.end()
