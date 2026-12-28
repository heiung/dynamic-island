import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
from hub import Panel
from PySide6.QtCore import QMimeData,QTemporaryDir
from PySide6.QtGui import QImage
from hardware import display,endpoints,microphone,power,Audio,battery_for
from alerts import Downloads
app=QApplication([])
b=Island()
b.floating=False
b.theme=3
tmp=QTemporaryDir()
b.settings=QSettings(tmp.path()+"/test.ini",QSettings.IniFormat)
h=b.hub
a=h.panel=Panel(h)
out=endpoints()
data=dict(mute=bool(microphone().GetMute()),outputs=out,default=Audio.GetSpeakers().id,levels={},brightness=display(),power=power())
h.downloads.start()
h.status(data)
a.sync()
print("Brightness",data["brightness"],"output count",len(out),"mute",data["mute"])
assert not h.event
a.grab().save(str(ROOT/"devices.png"))
a.tab(2)
a.toggle()
assert h.focus.remaining() in (1499,1500)
a.grab().save(str(ROOT/"tests/focus.png"))
a.toggle()
assert h.focus.left
a.toggle()
h.focus.end=now()-1
h.tick()
assert h.focus.rest and h.focus.remaining() in (299,300)
assert h.event[0]=="focus"
h.dismiss()
h.focus.round=4
h.focus.rest=False
h.focus.advance()
assert h.focus.remaining() in (899,900)
a.reset()
a.tab(3)
a.grab().save(str(ROOT/"tests/clipboard.png"))
mime=QMimeData()
mime.setText("Example")
h.history.collect(mime)
assert not h.history.items
h.history.set_enabled(True)
h.history.collect(mime)
mime.setText("123456")
h.history.collect(mime)
assert len(h.history.items)==1
for i in range(25):
    mime.setText("Test "+str(i))
    h.history.collect(mime)
assert len(h.history.items)==20
photo=QMimeData()
photo.setImageData(QImage(10,10,QImage.Format_RGB32))
h.history.collect(photo)
assert isinstance(h.history.items[0][1],QImage)
h.history.items[0]=(now()-1801,"expired")
h.history.expire()
assert len(h.history.items)==19
h.history.set_enabled(False)
assert not h.history.items
print("Focus, short/long breaks, clipboard capacity, expiry, images, disable OK")
d=Downloads()
d.start(tmp.path())
paths=[]
d.complete.connect(paths.append)
file=Path(tmp.path())/"abc.crdownload"
file.write_bytes(b"test")
d.scan()
d.check()
assert not paths
finish=file.with_suffix(".txt")
file.rename(finish)
d.scan()
d.check()
assert not paths
d.check()
assert paths==[finish],paths
print("Downloads OK")
h.status(dict(data,power=(18,False)))
assert h.event[0]=="battery"
h.dismiss()
h.status(dict(data,mute=not data["mute"]))
assert h.event[0]=="mic"
h.dismiss()
h.status(dict(data,mute=not data["mute"],outputs={**out,"test":"Headphones (Test Buds)"},levels={"Test Buds":61}))
assert h.event[0]=="audio" and "61%" in h.event[2]
b.grab().save(str(ROOT/"tests/headphones.png"))
h.dismiss()
h.message("Demo",True)
assert h.event[0]=="zalo"
h.activate()
assert h.zalo.actions.get_nowait()=="Demo"
print("Battery, mic, connection and Zalo action routing OK")
for light_mode,bg_hex in ((False,"#202120"),(True,"#eef2f6")):
    b.light=light_mode
    b.cache_id=None
    for docked,size in ((True,(216,47)),(True,(304,47)),(False,(188,38)),(False,(274,38))):
        for i in range(len(THEMES)):
            b.theme=i
            b.docked=docked
            b.resize(*size)
            b.grab()
            comp=QPixmap(b.background.size())
            comp.setDevicePixelRatio(b.background.devicePixelRatio())
            comp.fill(QColor(bg_hex))
            cp=QPainter(comp)
            cp.drawPixmap(0,0,b.background)
            cp.end()
            img=comp.toImage()
            dpr=comp.devicePixelRatio()
            y=round(10*dpr)
            end_x=size[0]-(2 if docked else size[1]/2+2)
            for x in range(round(89*dpr),round(end_x*dpr)):
                delta=abs(img.pixelColor(x,y).lightness()-img.pixelColor(x+1,y).lightness())
                assert delta<4,(light_mode,docked,i,x,delta)
print("All eight backgrounds passed seam check (docked & floating, dark & light)")
for light_mode,bg_hex in ((False,"#202120"),(True,"#eef2f6")):
    b.light=light_mode
    b.docked=True
    h._veil_key=None
    h.alert("update","Đã cập nhật Kenamic","Phiên bản 1.3.2")
    nw=h.event_width()
    b.resize(nw,47)
    b.grab()
    comp=QPixmap(h._veil_pix.size())
    comp.setDevicePixelRatio(h._veil_pix.devicePixelRatio())
    comp.fill(QColor(bg_hex))
    cp=QPainter(comp)
    cp.drawPixmap(0,0,h._veil_pix)
    cp.end()
    img=comp.toImage()
    dpr=comp.devicePixelRatio()
    y=round(24*dpr)
    for x in range(round(nw*0.56*dpr),round((nw-2)*dpr)):
        delta=abs(img.pixelColor(x,y).lightness()-img.pixelColor(x+1,y).lightness())
        assert delta<4,(light_mode,x,delta)
    h.dismiss()
b.light=False
print("N2 notification dissolve tail passed seam check (dark & light)")
