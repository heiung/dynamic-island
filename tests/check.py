import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
from PySide6.QtTest import QTest
from PySide6.QtGui import QImage
app=QApplication([])
b=Island()
b.dock.layout.connect(lambda *args: print(args,b.isVisible(),flush=True))
b.dock.start()
QTimer.singleShot(3100,app.quit)
app.exec()
print("Actual layout:", b.geometry(), b.isVisible(),b.reduce,flush=True)
b.dock.stopping=True
assert b.room>0 and b.geometry().x()==0
b.hide()
def preview():
    pic=QPixmap(960,280+65*len(THEMES))
    pic.fill(QColor("#19191c"))
    p=QPainter(pic)
    smooth(p)
    b.card.amount=1
    b.phase=4
    b.power=.3
    for i in range(len(THEMES)):
        b.theme=i
        for j in range(2):
            b.track=Track("Cánh chim ngang trời", "Kenamic Studio","",True,89,217,1,now(),b"",True,True,True) if j else Track()
            b.line=b.text()
            b.changed=now()-1
            b.resize(334 if j else 176,38)
            p.save()
            p.translate(22+480*j,20+i*65)
            b.draw(p)
            p.restore()
            if i==len(THEMES)-1:
                p.save()
                p.translate(22+480*j,50+65*len(THEMES))
                b.card.draw(p)
                p.restore()
    p.end()
    assert pic.save(str(ROOT/"preview.png"))
    b.track=Track("Thành phố ngủ muộn","Trạm Đêm","",True,41,204,1,now(),b"",True,True,True)
    shot=layer(440,192,1.25)
    q=QPainter(shot)
    smooth(q)
    b.card.draw(q)
    q.end()
    assert shot.save(str(ROOT/"player.png"))
    ico=layer(128,128,1)
    p=QPainter(ico)
    smooth(p)
    p.setClipPath(rounded(R(0,0,128,128),35))
    p.scale(3.2,3.2)
    landscape(p,112,40,0)
    p.end()
    assert ico.save(str(ROOT/"tests/preview.ico"))
preview()
print("Meter:",b.sound.level())
