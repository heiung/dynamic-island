"""Render all 18 expanded player themes without changing Windows or playback."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
app=QApplication([])
b=Island()
b.reduce=False
b.light=False
b.phase=3.25
b.card.amount=1
b.track=Track("Sắc màu Việt Nam","Kenamic", "", True,72,207,1,now(),b"",True,True,True)
out=layer(1400,20+214*((len(THEMES)+2)//3),1.25)
out.fill(QColor("#11141f"))
p=QPainter(out)
smooth(p)
for i in range(len(THEMES)):
    b.theme=i
    p.save()
    p.translate(20+i%3*460,19+i//3*214)
    b.card.draw(p)
    p.restore()
p.end()
assert out.save(str(ROOT/"assets/vietnam.png"))
