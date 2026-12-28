"""Exercise the new controls without accessing clipboard contents or changing hardware."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
from PySide6.QtTest import QTest
from PySide6.QtCore import QTemporaryDir,QUrl
from hub import Panel
app=QApplication([])
b=Island()
folder=QTemporaryDir()
b.settings=QSettings(folder.path()+"/settings.ini",QSettings.IniFormat)
b.settings.setValue("seasonal",True)
b.settings.setValue("theme",3)
b.load_wallpaper()
assert b.theme==0 and not b.daily
b.theme=3
h=b.hub
h.data={"outputs":{"a":"Speaker","b":"Bluetooth Headphones"},"default":"a","power":(75,False),"brightness":40,"mute":False}
a=h.panel=Panel(h)
a.sync()
a.show()
QTest.qWait(100)
def click(w):
    QTest.mouseClick(w,Qt.LeftButton,pos=w.rect().center())
    QTest.qWait(200)
click(a.tabs[2])
assert a.pages.currentIndex()==2 and a.strip.pos_anim==2
click(a.play)
assert h.focus.active()
click(a.skip)
assert h.focus.rest
click(a.restart)
assert not h.focus.active()
click(a.tabs[3])
assert a.pages.currentIndex()==3
h.history.clip.dataChanged.disconnect(h.history.capture)
click(a.enabled)
assert h.history.enabled
from PySide6.QtCore import QMimeData
class TestClipboard:
    def setText(self,text):
        self.text=text
h.history.clip=TestClipboard()
clip=QMimeData()
clip.setUrls([QUrl("https://example.com/")])
h.history.collect(clip)
assert a.list.count()==1
QTest.mouseClick(a.list.viewport(),Qt.LeftButton,pos=a.list.visualItemRect(a.list.item(0)).center())
assert h.history.clip.text.strip()=="https://example.com/"
a.show()
click(a.clear_btn)
assert not h.history.items
click(a.enabled)
assert not h.history.enabled
click(a.tabs[1])
assert a.pages.currentIndex()==1 and a.consent_overlay.isVisible()
click(a.consent_overlay.deny_btn)
assert not a.consent_overlay.isVisible() and b.settings.value("location_consent")=="deny"
click(a.tabs[0])
assert a.pages.currentIndex()==0
assert a.tabs[0].text()=="Tổng quan"
click(a.wallpaper)
assert a.gallery.isVisible() and not a.pages.isVisible()
g=a.gallery
assert len(THEMES)==18 and g.filters.count()==5
assert g.count==18 and g.pages==3 and g.page==0 and not g.prev.isEnabled()
assert [g.filters.itemText(i).split("  ·")[0] for i in range(5)]==["Tất cả","Di sản","Danh thắng","Đời sống","Văn hóa"]
assert len({w.geometry().center().y() for w in (g.back,g.filters,g.prev,g.next)})==1
assert g.back.geometry().right()<g.filters.x() and g.filters.geometry().right()<g.prev.x()
def pick_group(i):
    click(g.filters)
    view=g.filters.view()
    assert view.isVisible()
    # Let Qt's guard against the opening click releasing on a list item expire.
    QTest.qWait(app.doubleClickInterval()+20)
    QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualRect(view.model().index(i,0)).center())
    QTest.qWait(70)
    assert not view.isVisible() and g.filters.currentIndex()==i and g.isVisible(), (i,view.isVisible(),g.filters.currentIndex(),g.isVisible())
seen=[]
for page in range(3):
    assert g.page==page
    shown=[tile for tile in g.tiles if tile.isVisible()]
    assert len(shown)==6
    for tile in shown:
        assert g.rect().contains(tile.geometry()) and not g.daily.geometry().intersects(tile.geometry())
        seen.append(tile.index)
    if page<2:
        click(g.next)
assert seen==list(range(18)) and not g.next.isEnabled()
click(g.prev)
assert g.page==1
members=[]
for i,keys in enumerate(GROUPS.values(),1):
    pick_group(i)
    assert not g.next.isVisible() and not g.prev.isVisible()
    assert g.count==len(keys) and g.pages==1
    visible=sorted((w for w in g.tiles if w.isVisible()),key=lambda w:(w.y(),w.x()))
    assert [THEMES[w.index].key for w in visible]==list(keys)
    assert g.rect().contains(g.daily.geometry())
    members.extend(w.index for w in visible)
assert sorted(members)==list(range(18))
b.preview_wallpaper(5)
assert b.display_theme==5 and b.theme==3 and not b.settings.contains("wallpaper")
b.preview_wallpaper(None)
assert b.display_theme==3
click(g.tiles[7])
assert b.theme==7 and b.settings.value("wallpaper")=="banh-dua"
click(g.daily)
assert b.daily
day=b.theme_day
b.refresh_day(day+1)
assert b.theme==8
b.refresh_day(day+10)
assert b.theme==17
b.refresh_day(day+11)
assert b.theme==0
b.refresh_day(day+18)
assert b.theme==7
b.load_wallpaper()
assert b.theme==7 and b.daily
click(g.daily)
assert not b.daily
click(g.back)
assert a.pages.isVisible() and a.wallpaper.detail=="Banh đũa" and b.preview is None
click(a.wallpaper)
assert g.count==18 and g.page==1
click(g.next)
click(g.tiles[17])
assert b.theme==17 and b.settings.value("wallpaper")=="phu-quoc"
b.load_wallpaper()
assert b.theme==17
click(g.back)
click(a.wallpaper)
assert g.page==2 and g.tiles[17].isVisible() and g.tiles[17].isChecked()
pick_group(4)
click(g.tiles[16])
assert b.theme==16 and b.settings.value("wallpaper")=="tay-nguyen"
assert sum(t.isChecked() for t in g.tiles)==1
QTest.keyClick(g.back,Qt.Key_Escape)
assert a.isVisible() and not g.isVisible()
click(a.mic)
assert h.hardware.requests.get_nowait()==("mic",True)
click(a.zalo)
assert not h.zalo.enabled
click(a.zalo)
assert h.zalo.enabled
assert not hasattr(a,"rename_btn")
click(a.brand_btn)
assert a.rename_overlay.isVisible() and a.isVisible()
QTest.keyClick(a.rename_overlay.input,Qt.Key_Escape)
QTest.qWait(100)
assert not a.rename_overlay.isVisible() and a.isVisible()
click(a.brand_btn)
assert a.rename_overlay.isVisible()
a.rename_overlay.input.setText("  My   Island  ")
click(a.rename_overlay.save_btn)
assert not a.rename_overlay.isVisible()
assert b.brand=="My Island"
assert a.windowTitle()=="My Island · Tiện ích"
assert b.settings.value("name")=="My Island"
click(a.brand_btn)
a.rename_overlay.input.clear()
click(a.rename_overlay.save_btn)
assert b.brand=="Kenamic" and a.windowTitle()=="Kenamic · Tiện ích"
assert b.settings.value("name")=="Kenamic"
QTest.mousePress(a.light, Qt.LeftButton,pos=QPoint(149,26))
QTest.mouseMove(a.light,QPoint(286,26))
QTest.mouseRelease(a.light, Qt.LeftButton,pos=QPoint(286,26))
QTest.qWait(250)
assert h.hardware.requests.get_nowait()==("screen",75)
click(a.out)
assert a.out.view().isVisible()
QTest.keyClick(a.out.view(),Qt.Key_Down)
QTest.keyClick(a.out.view(),Qt.Key_Return)
QTest.qWait(100)
assert a.out.currentIndex()==1
assert h.hardware.requests.get_nowait()==("output","b")
for i in range(len(THEMES)):
    b.theme=i
    a.sync()
    a.grab()
    assert a.backdrop.season[0]==i
from extras import anchor
b.docked=True
screen=app.primaryScreen()
b.resize(216,47)
b.move(screen.geometry().x(),screen.geometry().bottom()-46)
pt=anchor(a,b)
assert pt.x()==screen.geometry().x()+8 and b.y()-(pt.y()+a.height())==8,(pt,b.pos())
click(a.tabs[1])
click(a.tabs[0])
assert not a.tabs[1].hasFocus()
click(a.close_btn)
assert not a.isVisible()
print("Panel controls, 18 scene headers and four wallpaper groups OK")
