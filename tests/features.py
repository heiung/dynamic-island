"""Exercise the user controls with temporary data. Never change active audio sessions."""
from pathlib import Path
import sys, tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
from PySide6.QtTest import QTest
from PySide6.QtCore import QTemporaryDir,QRect
from PySide6.QtWidgets import QSlider,QLabel
import extras
from lyrics import Lyrics,parse

app=QApplication([])
b=Island()
tmp=QTemporaryDir()
folder=Path(tmp.path())
b.settings=QSettings(str(folder/'test.ini'),QSettings.IniFormat)
b.lyrics=Lyrics(folder)
b.floating=False
b.seasonal=False
b.auto_color=True
b.theme=0
tr=Track("Test","Local","Browser",False,10.55,50)
b.receive(tr)
lyrics=folder/'x.lrc'
lyrics.write_text("[00:05]One\n[00:10.00]<00:10.00>Hà <00:10.50>Nội <00:11.00>bốn <00:11.50>mùa<00:12.25>\n[00:13.10]Test",encoding="utf8")
b.import_lyrics(str(lyrics))
b.notice_end=0
assert b.text()=="Hà Nội bốn mùa" and b.highlight==7,(b.text(),b.highlight)
b.set_delay(200)
b.notice_end=0
assert b.text()=="Hà Nội bốn mùa" and b.highlight==3
b.set_delay(-600)
b.notice_end=0
assert b.text()=="Hà Nội bốn mùa" and b.highlight==11
assert b.lyrics.at(12.3)==("",None)
b.receive(Track())
assert not b.lyrics.path
b.receive(tr)
assert b.lyrics.path==lyrics and b.delay==-600
b.clear_lyrics()
b.notice_end=0
assert b.text()=="Test"
(folder/"Local - Test.vtt").write_text("WEBVTT\n\n00:00:06.000 --> 00:00:12.000\nHà <00:00:09.000>Nội",encoding="utf8")
b.lyrics.find("Test","Local")
assert b.lyrics.at(9.5)==("Hà Nội",6)
s=folder/"x.srt"
s.write_text("1\n00:00:08,100 --> 00:00:11,000\n<i>Phụ đề</i>\n",encoding="utf8")
b.lyrics.load(s)
assert b.lyrics.at(9)==("Phụ đề",None)
print("LRC, SRT, VTT, word boundaries, repeat load and time shifts OK")
b.track=Track("Test","Local","Browser",True,10,50)
b.sleep.start(15)
assert 899<=b.sleep.remaining()<=900
b.sleep.start(30)
assert 1799<=b.sleep.remaining()<=1800
b.sleep.start(60)
assert 3599<=b.sleep.remaining()<=3600
b.sleep.start(0)
assert not b.sleep.timer.isActive()
b.sleep.start(15)
b.sleep.deadline=now()-.25
b.sleep.check()
assert b.media.commands.get_nowait()==("pause",None) and not b.sleep.timer.isActive()
print("Sleep presets, cancel and expiry OK")
art=QPixmap(24,24)
art.fill(QColor("#e73864"))
assert palette(art) and QColor(palette(art)).hue()>300
b.art=art
b.set_color(True)
assert b.accent
b.set_color(False)
assert b.accent is None
b.reduce=False
b.place(1020,60,462)
b.frame()
old=b.angle
QTest.qWait(30)
b.frame()
assert b.angle!=old
b.track=tr
old=b.angle
b.frame()
assert b.angle==old
print("Artwork and rotation OK")
b.move(150,150)
QTest.mousePress(b,Qt.LeftButton,pos=QPoint(24,14))
QTest.mouseMove(b,QPoint(112,46))
QTest.mouseRelease(b,Qt.LeftButton,pos=QPoint(24,14))
assert b.floating and b.x()>150 and b.media.commands.empty(),(b.floating,b.pos())
pos=b.pos()
b.move(0,0)
restore(b)
assert b.pos()==pos
b.reset_position()
assert b.x()==0 and b.docked and not b.floating
class Screen:
    def geometry(self):
        return QRect(-1600,50,1600,900)
    def name(self):
        return "simulated-monitor"
assert limit(QPoint(-1610,900),b.size(),Screen())==QPoint(-1600,900)
assert limit(QPoint(-1,40),b.size(),Screen())==QPoint(-b.width(),50)
b.hide()
print("Mouse drag, restore, reset, left display bounds OK")
class Volume:
    def __init__(self):
        self.val=.63
    def GetMasterVolume(self):
        return self.val
    def SetMasterVolume(self,val,unused):
        self.val=val
v1,v2=Volume(),Volume()
real=extras.sessions
print("Local audio groups:",len(real()))
extras.sessions=lambda:{"One":[v1],"Two":[v2]}
m=Mixer()
m.populate()
sliders=m.findChildren(QSlider)
assert len(sliders)==2
sliders[0].setValue(45)
assert v1.val==.45 and v2.val==.63
extras.sessions=real
print("Independent volume OK")
def close_menu():
    menu=app.activePopupWidget()
    if menu:
        menu.close()
QTimer.singleShot(120,close_menu)
b.menu()
print("Menu OK")
