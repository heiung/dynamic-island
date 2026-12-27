"""Exercise the user controls with temporary data. Never change active audio sessions."""
from pathlib import Path
import sys, tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
from PySide6.QtTest import QTest
from PySide6.QtCore import QTemporaryDir,QRect
from PySide6.QtWidgets import QSlider,QLabel
import extras

app=QApplication([])
b=Island()
tmp=QTemporaryDir()
folder=Path(tmp.path())
b.settings=QSettings(str(folder/'test.ini'),QSettings.IniFormat)
b.floating=False
b.seasonal=False
b.auto_color=True
b.theme=0
tr=Track("Test","Local","Browser",False,10.55,50)
b.receive(tr)
# Realtime browser captions toggle (offline .lrc/.srt/.vtt removed).
b.notice_end=0
assert b.captions is True
b.media.caption=(now(),"Test","Dòng phụ đề live","YouTube","Local")
assert b.text()=="Dòng phụ đề live",b.text()
b.set_captions(False)
b.notice_end=0
assert b.captions is False and b.settings.value("captions",True,type=bool) is False
assert b.text()=="Test",b.text()
b.set_captions(True)
b.notice_end=0
assert b.captions is True and b.settings.value("captions",False,type=bool) is True
assert b.text()=="Dòng phụ đề live",b.text()
b.media.caption=(now()-5,"Test","Phụ đề cũ","YouTube","Local")
assert b.text()=="Test",b.text()
print("Realtime captions toggle OK")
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
# Left-clicking the pill while music is playing opens the control Card instead of pausing.
b.card.hide()
b.track=Track("Test","Local","Browser",True,10,50,1,now(),b"",True,True,True)
QTest.mouseClick(b,Qt.LeftButton,pos=QPoint(80,20))
assert b.card.isVisible() and b.media.commands.empty(),(b.card.isVisible(),"expected card without pause")
b.card.hide()
# Dragging the floating pill near the bottom-left Taskbar corner snaps it back to docked mode.
scr=QApplication.primaryScreen()
dpr=scr.devicePixelRatio()
b.dock_rect=(round(scr.availableGeometry().bottom()*dpr),round(48*dpr),round(470*dpr))
b.floating=True
b.docked=False
b.move(scr.availableGeometry().left()+30,scr.availableGeometry().bottom()-b.height()-20)
QTest.mousePress(b,Qt.LeftButton,pos=QPoint(24,14))
QTest.mouseMove(b,QPoint(12,24))
QTest.mouseRelease(b,Qt.LeftButton,pos=QPoint(12,24))
assert b.docked and not b.floating and b.x()==0,(b.docked,b.floating,b.pos())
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
# Exercise the new Fluent Popover ContextMenu without touching real Startup or network.
auto_state={"on":True}
b.is_autorun=lambda: auto_state["on"]
b.set_autorun=lambda v: auto_state.__setitem__("on",bool(v))
b.hub.air.refresh=lambda: None
b.hub.air.cache_path=folder/"air_cache.json"
b.hub.air.deny_consent()
b.floating=False
b.docked=True
b.seasonal=False
b.theme=0
b.auto_color=True
b.captions=True
b.reduce=False
b.sleep.start(0)
b.menu()
cm=b.context_menu
QTest.qWait(30)
assert cm.isVisible() and QApplication.activePopupWidget() is cm
assert "dock" not in cm.hit and cm.height()==418,cm.size()
assert not cm.grab().isNull()
# Live theme & auto-season switch without closing.
cm.trigger("theme_2")
assert b.theme==2 and not b.seasonal and cm.isVisible()
cm.trigger("theme_auto")
assert b.seasonal and cm.isVisible()
# Live quick toggles without closing.
cm.trigger("auto_color")
assert b.auto_color is False and cm.isVisible()
cm.trigger("auto_color")
assert b.auto_color is True and cm.isVisible()
cm.trigger("captions")
assert b.captions is False and cm.isVisible()
cm.trigger("captions")
assert b.captions is True and cm.isVisible()
cm.trigger("location")
assert b.hub.air.consent=="allow" and cm.isVisible()
cm.trigger("location")
assert b.hub.air.consent=="deny" and cm.isVisible()
cm.trigger("reduce")
assert b.reduce is True and cm.isVisible()
cm.trigger("reduce")
assert b.reduce is False and cm.isVisible()
cm.trigger("autorun")
assert auto_state["on"] is False and cm.isVisible()
cm.trigger("autorun")
assert auto_state["on"] is True and cm.isVisible()
# Sleep start & cancel inline without closing.
cm.trigger("sleep_15")
QTest.qWait(20)
assert b.sleep.remaining()>0 and "sleep_cancel" in cm.hit and cm.isVisible()
cm.trigger("sleep_cancel")
QTest.qWait(20)
assert b.sleep.remaining()==0 and "sleep_15" in cm.hit and cm.isVisible()
# Escape closes popup.
QTest.keyClick(cm,Qt.Key_Escape)
assert not cm.isVisible()
# Floating mode adds the contextual dock row (height == 465).
b.floating=True
b.docked=False
b.menu()
QTest.qWait(30)
assert cm.isVisible() and "dock" in cm.hit and cm.height()==465,cm.size()
assert not cm.grab().isNull()
cm.trigger("dock")
assert not cm.isVisible() and not b.floating and b.docked and b.x()==0
print("Fluent ContextMenu OK")
# Verify automatic Light/Dark Windows Taskbar theme detection and live switching.
import desktop, winreg
from unittest.mock import patch
from hub import Panel
class _FakeKey:
    def __init__(self, values): self.values = values
    def __enter__(self): return self
    def __exit__(self, *a): pass
def _mock_reg(pers, dwm=None):
    def open_key(root, path):
        if path.endswith("Personalize"):
            return _FakeKey(pers)
        if dwm is not None and path.endswith("DWM"):
            return _FakeKey(dwm)
        raise OSError("missing")
    def query_val(key, name):
        if name not in key.values:
            raise OSError("missing")
        return (key.values[name], 4)
    return patch.object(winreg, "OpenKey", side_effect=open_key), patch.object(winreg, "QueryValueEx", side_effect=query_val)
for pers, dwm, expected in (
    ({"SystemUsesLightTheme": 0, "ColorPrevalence": 0}, None, False),
    ({"SystemUsesLightTheme": 1, "ColorPrevalence": 0}, None, True),
    ({"AppsUseLightTheme": 1, "ColorPrevalence": 0}, None, True),
    ({"SystemUsesLightTheme": 1, "ColorPrevalence": 1}, {"ColorizationColor": 0xFF1A2B3C}, False),
    ({"SystemUsesLightTheme": 0, "ColorPrevalence": 1}, {"ColorizationColor": 0xFFEAF0F8}, True),
):
    p1, p2 = _mock_reg(pers, dwm)
    with p1, p2:
        assert desktop.taskbar_light() is expected, (pers, dwm, expected)
with patch.object(winreg, "OpenKey", side_effect=OSError("missing")):
    assert desktop.taskbar_light() is False
b.hub.panel = Panel(b.hub)
b.mixer = Mixer(b)
for mode in (True, False, True):
    with patch("island.taskbar_light", return_value=mode):
        b.sync_appearance()
    assert b.light is mode
    assert not b.grab().isNull()
    b.card.amount = 1
    assert not b.card.grab().isNull()
    assert not b.hub.panel.grab().isNull()
    assert not b.mixer.grab().isNull()
    b.menu()
    assert not b.context_menu.grab().isNull()
    b.context_menu.close()
print("Light/Dark Taskbar theme detection and live switching OK")
