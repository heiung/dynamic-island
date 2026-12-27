"""Controls for local audio sessions, placement and sleep."""
from time import monotonic
import math
from PySide6.QtCore import Qt,QPoint,QRect,QTimer
from PySide6.QtWidgets import (QApplication,QDialog,QHBoxLayout,QVBoxLayout,
    QLabel,QPushButton,QSlider,QWidget,QScrollArea)
from pycaw.pycaw import AudioUtilities

def sessions():
    groups={}
    for session in AudioUtilities.GetAllSessions():
        try:
            if not session.Process:
                continue
            name=session.Process.name().removesuffix(".exe")
            name={"browser":"Cốc Cốc","chrome":"Chrome","msedge":"Edge","spotify":"Spotify"}.get(name.lower(),name)
            groups.setdefault(name,[]).append(session.SimpleAudioVolume)
        except Exception:
            continue
    return groups

class Mixer(QDialog):
    def __init__(self):
        super().__init__(None,Qt.Tool|Qt.WindowStaysOnTopHint)
        self.setWindowTitle("HeiuNG · Âm lượng ứng dụng")
        self.setStyleSheet("""
        QDialog,QScrollArea,QWidget#list {background:#121521;border:0;}
        QLabel {color:#e8ebf7;font: 14px 'Segoe UI';}
        QPushButton {background:#293044;color:#ffffff;border-radius:9px;padding:7px 13px;}
        QPushButton:hover {background:#3c475b;}
        QSlider::groove:horizontal {height:5px;background:#353c51;border-radius:2px;}
        QSlider::sub-page:horizontal {background:#75e9cd;border-radius:2px;}
        QSlider::handle:horizontal {background:white;width:14px;margin:-5px 0;border-radius:7px;}
        """)
        main=QVBoxLayout(self)
        main.setContentsMargins(18,15,18,15)
        top=QHBoxLayout()
        self.status=QLabel("Âm lượng từng ứng dụng")
        top.addWidget(self.status,1)
        update=QPushButton("Làm mới")
        update.clicked.connect(self.populate)
        top.addWidget(update)
        main.addLayout(top)
        self.area=QScrollArea()
        self.area.setWidgetResizable(True)
        main.addWidget(self.area)
        self.resize(400,285)

    def populate(self):
        self.status.setText("Âm lượng từng ứng dụng")
        body=QWidget()
        body.setObjectName("list")
        layout=QVBoxLayout(body)
        layout.setContentsMargins(0,12,10,0)
        self.area.setWidget(body)
        try:
            groups=sessions()
        except Exception:
            groups={}
        if not groups:
            note=QLabel("Phát âm thanh rồi bấm Làm mới.")
            layout.addWidget(note)
        for name,volumes in sorted(groups.items()):
            try:
                value=round(volumes[0].GetMasterVolume()*100)
            except Exception:
                continue
            row=QHBoxLayout()
            app=QLabel(name)
            app.setFixedWidth(110)
            app.setToolTip(name)
            slide=QSlider(Qt.Horizontal)
            slide.setAccessibleName(name)
            slide.setRange(0,100)
            slide.setValue(value)
            percent=QLabel(str(value)+"%")
            percent.setFixedWidth(45)
            percent.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
            slide.valueChanged.connect(lambda n,v=volumes,label=percent:self.adjust(v,label,n))
            for widget in (app,slide,percent):
                row.addWidget(widget)
            layout.addLayout(row)
        layout.addStretch()
        self.resize(400,max(155,min(440,92+len(groups)*39)))

    def adjust(self,volumes,label,value):
        try:
            for v in volumes:
                v.SetMasterVolume(value/100.,None)
            label.setText(str(value)+"%")
        except Exception:
            self.status.setText("Phiên đã thay đổi. Hãy làm mới.")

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
    above=bar.y()-card.height()-9
    if above<screen.geometry().top():
        above=bar.y()+bar.height()+9
    return limit(QPoint(bar.x(),above),card.size(),screen)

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
