"""Seasonal quick panel. Native Qt controls retain keyboard and screen-reader support."""
from PySide6.QtCore import Qt,QVariantAnimation,QEasingCurve,QSize,QPointF
from PySide6.QtGui import QPainter,QColor,QPen,QPixmap,QPainterPath,QIcon,QFontMetricsF
from PySide6.QtWidgets import (QApplication,QWidget,QSlider,QCheckBox,QPushButton,
    QComboBox,QLabel,QLineEdit,QListWidget,QVBoxLayout,QHBoxLayout,QStackedWidget,QListView)
from scenes import R,P,rounded,font,label,color,panorama,dissolved_panorama,gradient,spot,THEMES,APP_NAME

WHITE="#f8f9ff"
SOFT="#b1bdcd"
ACCENTS=("#ffc4d9","#81e5dd","#ffcc92","#a7ccff")

def painter(widget):
    p=QPainter(widget)
    p.setRenderHints(QPainter.Antialiasing|QPainter.TextAntialiasing|QPainter.SmoothPixmapTransform)
    return p

def box(p,r,rad,fill,stroke=None):
    p.setPen(QPen(QColor(stroke),1) if stroke else Qt.NoPen)
    p.setBrush(QColor(fill))
    p.drawRoundedRect(r,rad,rad)

def glyph(p,symbol,x,y,size,ink):
    f=font(size,400)
    f.setFamily("Segoe Fluent Icons")
    p.setFont(f)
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
        w,h=self.width(),self.height()
        ink=WHITE if self.isEnabled() else "#747f92"
        active=hover(self) and self.isEnabled()
        if self.mode in ("circle","close","primary","soft"):
            main=self.mode=="primary"
            soft=self.mode=="soft"
            c=ACCENTS[theme_of(self)] if main else color(WHITE,(.16 if active else .09) if soft else (.17 if active else .09))
            if self.isDown():
                c=QColor(c).darker(120)
            box(p,R(0,0,w,h),h/2,c)
            if main:
                if self.icon_id:
                    glyph(p,self.icon_id,26,h/2,15,"#101725")
                    label(p,R(33,0,w-48,h),self.text(),14,650,"#101725",True)
                else:
                    label(p,R(10,0,w-20,h),self.text(),14,650,"#101725",True)
            elif soft:
                label(p,R(10,0,w-20,h),self.text(),14,600,ink,True)
            else:
                glyph(p,self.icon_id,w/2,h/2,11 if self.mode=="close" else 16,ink)
        elif self.mode=="mic":
            if active:
                box(p,R(1,1,w-2,h-2),10,color(WHITE,.1 if self.isDown() else .05))
            cy=h/2
            muted=self.window().hub.data.get("mute")
            glyph(p,0xe720 if not muted else 0xf781,23,cy,18,"#89dec1" if muted==False else "#ffac87")
            label(p,R(46,cy-22,115,24),"Micro",14,550)
            label(p,R(46,cy-1,115,22),{True:"Đã tắt",False:"Đang bật",None:"Không có"}[muted],12,450,SOFT)
            if self.isEnabled():
                box(p,R(133,cy-9.5,33,19),9.5,"#38b78b" if not muted else "#535a6b")
                box(p,R(135 if muted else 149,cy-7.5,15,15),7.5,WHITE)
        else:
            if active:
                box(p,R(1,1,w-2,h-2),10,color(WHITE,.1 if self.isDown() else .05))
            icon_ink=ACCENTS[theme_of(self)] if self.tint=="accent" else (self.tint or ("#ffcc80" if self.detail else "#bda6ff"))
            glyph(p,self.icon_id,24,h/2,17,icon_ink)
            label(p,R(47,0,w-80,h),self.text(),14,550)
            if self.detail:
                p.setFont(font(13,450))
                p.setPen(QColor(SOFT))
                p.drawText(R(164,0,w-198,h),Qt.AlignVCenter|Qt.AlignRight,self.detail)
            glyph(p,0xe76c,w-19,h/2,11,SOFT)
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
        w,h=self.width(),self.height()
        name=self.window().hub.bar.brand
        hovered=hover(self)
        label(p,R(6,1,max(20,w-(28 if hovered else 8)),32),name,20,700,color(WHITE,.82 if self.isDown() else 1.0))
        if hovered:
            tw=min(QFontMetricsF(font(20,700)).horizontalAdvance(name),max(0,w-30))
            glyph(p,0xe70f,6+tw+13,17,12.5,color(WHITE,.80))
        p.end()

class RenameOverlay(QWidget):
    def __init__(self,panel):
        super().__init__(panel)
        self.panel=panel
        self.card_rect=R(24,134,350,214)
        self.setGeometry(0,0,398,489)
        self.hide()
        self.input=QLineEdit(self)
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
        accent=ACCENTS[theme_of(self)]
        self.input.setStyleSheet(f"""QLineEdit{{background:#101520;color:#f8f9ff;border:1.5px solid #39455b;
            border-radius:12px;padding:0 13px;font:600 14px 'Segoe UI Variable Display','Segoe UI';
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
        accent=ACCENTS[theme_of(self)]
        outer=rounded(R(.5,.5,397,488),12)
        p.setClipPath(outer)
        p.fillRect(self.rect(),color("#090d16",.72))
        card=self.card_rect
        p.setPen(QPen(color(WHITE,.15),1))
        p.setBrush(gradient(0,card.top(),0,card.bottom(),"#22252b","#181a1f"))
        p.drawRoundedRect(card,14,14)
        box(p,R(42,152,36,36),11,color(accent,.14))
        glyph(p,0xe70f,60,170,16,accent)
        label(p,R(88,150,266,24),"Đổi tên hiển thị",16,650,WHITE)
        label(p,R(88,172,266,18),"Hiển thị trên Island, bảng điều khiển và khay",12,450,SOFT)
        label(p,R(44,252,262,20),"Để trống để dùng mặc định "+APP_NAME,12,450,SOFT)
        p.setFont(font(12,500))
        p.setPen(QColor(SOFT))
        p.drawText(R(306,252,50,20),Qt.AlignVCenter|Qt.AlignRight,f"{len(self.input.text().strip())}/24")
        p.end()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton and not self.card_rect.contains(e.position()):
            self.cancel()
            return
        super().mousePressEvent(e)

class Tabs(QWidget):
    def __init__(self,owner):
        super().__init__(owner)
        self.setGeometry(16,86,366,38)
        self.pos_anim=0.
        self.motion=tween(self)
        self.buttons=[]
        for i,name in enumerate(("Thiết bị","Không khí","Pomodoro","Clipboard","Cập nhật")):
            button=QPushButton(name,self)
            button.setCheckable(True)
            init(button,name)
            button.setFocusPolicy(Qt.TabFocus)
            button.setGeometry(3+72*i,3,72,32)
            button.clicked.connect(lambda checked=False,i=i:owner.tab(i))
            button.setStyleSheet("""QPushButton{background:transparent;border:0;color:#b1bcce;font:600 12px 'Segoe UI';}
            QPushButton:checked,QPushButton:hover{color:white;}
            QPushButton:focus{border:1px solid #93a4c2;border-radius:7px;}""")
            self.buttons.append(button)

    def paintEvent(self,event):
        p=painter(self)
        box(p,R(0,0,366,38),10,color("#000000",.28))
        x=3+72*self.pos_anim
        box(p,R(x+.5,3.5,71,31),7,color("#ffffff",.14),color(WHITE,.08))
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
        h=self.height()
        cy=h/2
        if not self.isEnabled():
            p.setOpacity(.48)
        if hover(self):
            box(p,R(1,1,364,h-2),10,color(WHITE,.045))
        glyph(p,self.icon_id,24,cy,17,"#88bbff")
        label(p,R(47,0,245,h),self.text(),14,550)
        x=311
        box(p,R(x,cy-11,40,22),11,"#535a6b")
        box(p,R(x,cy-11,40,22),11,color("#38cc8d",self.pos_anim))
        box(p,R(x+2+18*self.pos_anim,cy-9,18,18),9,WHITE)
        p.end()

class Output(QComboBox):
    def __init__(self,parent):
        super().__init__(parent)
        self.setGeometry(0,0,366,66)
        init(self,"Thiết bị phát")
        self.setView(QListView())
        self.setStyleSheet("""QComboBox QAbstractItemView {background:#1b2230;color:white;padding:5px;
        border:1px solid #455269;outline:0;} QComboBox QAbstractItemView::item {padding:9px;border-radius:7px;}
        QComboBox QAbstractItemView::item:selected{background:#364664;}""")

    def paintEvent(self,event):
        p=painter(self)
        h=self.height()
        cy=h/2
        if hover(self):
            box(p,R(1,1,364,h-2),10,color(WHITE,.05))
        glyph(p,0xe767,24,cy,18,"#8bc6ff")
        label(p,R(47,cy-23,260,20),"Đầu ra âm thanh",12,450,SOFT)
        label(p,R(47,cy-5,285,28),self.currentText() or "Chọn thiết bị",15,600)
        glyph(p,0xe70d,345,cy,13,SOFT)
        p.end()

class Light(QSlider):
    def __init__(self,parent):
        super().__init__(Qt.Horizontal,parent)
        self.setGeometry(0,152,366,52)
        self.setRange(1,100)
        init(self,"Độ sáng màn hình")
        self.setToolTip("Độ sáng màn hình")

    def paintEvent(self,event):
        p=painter(self)
        w,h=self.width(),self.height()
        box(p,R(0,0,w,h),11,color(WHITE,.11 if hover(self) else .08),color(WHITE,.06))
        if self.isEnabled():
            p.setClipPath(rounded(R(0,0,w,h),11))
            end=46+(w-46)*self.value()/100
            p.fillRect(R(0,0,end,h),gradient(0,0,w,0,"#fff8e5","#ffce84"))
            if self.value()<99:
                box(p,R(end-7,(h-18)/2,3,18),1.5,color("#452812",.26))
            p.setClipping(False)
            glyph(p,0xe706,24,h/2,20,"#493521")
            for rect,ink in [(R(end,0,w-end,h),WHITE),(R(0,0,end,h),"#342c22")]:
                p.setClipRect(rect)
                label(p,R(47,0,125,h),"Độ sáng",14,600,ink)
                label(p,R(303,0,58,h),f"{self.value()}%",14,600,ink,True)
        else:
            label(p,R(15,0,345,h),"Màn hình không hỗ trợ chỉnh độ sáng",13,500,SOFT)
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
        if self.page==0:
            for y,h in [(0,134),(222,114)]:
                box(p,R(0,y,366,h),11,color(WHITE,.055),color(WHITE,.06))
            for y in (66,279):
                p.fillRect(R(46,y,305,.85),color(WHITE,.095))
            p.fillRect(R(180,79,1,40),color(WHITE,.11))
        elif self.page==2:
            f=self.panel.hub.focus
            accent=ACCENTS[self.panel.hub.bar.theme]
            spot(p,183,111,102,accent,.09)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color(WHITE,.10),5))
            ring=R(98,26,170,170)
            p.drawEllipse(ring)
            ratio=f.remaining()/f.duration() if f.active() else 1.
            p.setPen(QPen(QColor(accent),5,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(ring,90*16,-round(360*16*ratio))
            label(p,R(80,59,206,26),f.stage(),13,600,accent,True)
            label(p,R(72,80,222,56),f.text(),39,650,WHITE,True)
            for i in range(4):
                box(p,R(157+i*14,150,10,5),2.5,accent if i<=(f.round-1)%4 else color(WHITE,.18))
            label(p,R(0,298,366,25),"25 phút tập trung  ·  5 phút nghỉ  ·  Nghỉ dài sau 4 phiên",12,450,SOFT,True)
        elif self.page==3:
            box(p,R(0,0,366,47),11,color(WHITE,.055),color(WHITE,.06))
            hist=self.panel.hub.history
            if not hist.items:
                spot(p,183,157,87,ACCENTS[self.panel.hub.bar.theme],.1)
                glyph(p,0xe8c8,183,141,32,ACCENTS[self.panel.hub.bar.theme])
                label(p,R(0,168,366,28),"Chưa có bản sao" if hist.enabled else "Lịch sử đang tắt",16,600,WHITE,True)
                label(p,R(0,197,366,21),"Sao chép văn bản hoặc ảnh để lưu tại đây." if hist.enabled else "Bật để lưu các bản sao mới trong RAM.",13,450,SOFT,True)
            label(p,R(8,296,255,36),"Tối đa 20 mục  ·  Tự xóa sau 30 phút",12,450,SOFT)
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
        theme=self.panel.hub.bar.theme
        edge=rounded(R(.5,.5,397,488),12)
        p.setClipPath(edge)
        p.fillRect(self.rect(),color("#1c1e22",.93))
        p.fillRect(self.rect(),gradient(0,0,0,488,color("white",.035),color("white",0),color("black",.14)))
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
        caption=THEMES[theme][0].split(" · ")
        label(p,R(145,44,179,21),caption[1]+"  ·  "+caption[0],12,500,SOFT)
        if self.level is not None:
            label(p,R(251,24,60,32),str(self.level)+"%",13,600,WHITE,True)
            x,y=305,33
            box(p,R(x,y,25,14),4,color(WHITE,.02),color(WHITE,.68))
            box(p,R(x+26.5,y+4,2,6),1,color(WHITE,.64))
            fill="#7be5ad" if self.ac else ("#ff8c88" if self.level<20 else WHITE)
            box(p,R(x+2,y+2,21*self.level/100,10),2,fill)
            if self.ac:
                glyph(p,0xe945,x+12.5,y+7,10,"#102827")
        p.setClipping(False)
        p.setPen(QPen(color(WHITE,.13),1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(edge)
        p.end()
