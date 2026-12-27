"""Clock regressions and integration with the expanded player, without audio."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
from media import PlaybackClock,browser_time,replace
from PySide6.QtTest import QTest
from PySide6.QtCore import QTemporaryDir

clock=PlaybackClock()
def tick(at,pos=8,rate=1,playing=True,title="Video",web=None,age=0):
    tr=Track(title,"Local","Browser",playing,pos,120,rate)
    return clock.read(tr,age,web,at=at).elapsed(at)
assert tick(100)==8
assert tick(101)==9 and tick(102)==10
assert tick(103,playing=False)==11
assert tick(108,playing=False)==11
assert tick(109,rate=2)==11
assert tick(110,rate=2)==13
assert tick(111,60)==60 and tick(112,60)==61
assert tick(113,4)==4
assert tick(114,4,title="Other")==4
assert tick(115,5,age=3)==8
web=browser_time(dict(title="Video",artist="Local",site="YouTube",position=42,duration=120,rate=1.5,playing=True),116)
assert tick(116,0,web=web)==42
assert tick(117,0,rate=1.5,web=web)==43.5
assert tick(118,0,title="Different",web=web)==0
assert tick(119,119.9)==119.9 and tick(121,119.9)==120
assert Track(position=25,playing=True,stamp=5).elapsed(7)==27
print("Timeline, pause, resume, 2x, seek, track change, browser, bounds OK")
app=QApplication([])
b=Island()
tmp=QTemporaryDir()
b.settings=QSettings(tmp.path()+"/settings.ini",QSettings.IniFormat)
b.favorites=[]
b.track=Track("Test", "Local", "Browser", True, 30,120,1,now(),b"",True,True,True)
c=b.card
c.amount=1
c.grab()
assert set(c.hit)==set(["prev","next","heart","search","toggle","seek"])
for k in ("prev","next","toggle","heart"):
    QTest.mouseClick(c,Qt.LeftButton,pos=c.hit[k].center().toPoint())
assert b.is_favorite()
assert [b.media.commands.get_nowait()[0] for _ in range(3)]==["skip_previous","skip_next","toggle_play_pause"]
QTest.mousePress(c,Qt.LeftButton,pos=QPoint(35,154))
QTest.mouseRelease(c,Qt.LeftButton,pos=QPoint(220,154))
assert b.media.commands.get_nowait()==("seek",60)
print("Button actions and 50% seek OK")
