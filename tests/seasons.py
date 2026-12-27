"""Render the four expanded player themes without changing Windows or playback."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
app=QApplication([])
b=Island()
b.phase=3.25
b.card.amount=1
b.track=Track("Hà Nội bốn mùa","Kenamic", "", True,72,207,1,now(),b"",True,True,True)
b.angle=24
out=layer(940,449,1.25)
out.fill(QColor("#11141f"))
p=QPainter(out)
smooth(p)
for i in range(4):
    b.theme=i
    p.save()
    p.translate(20+i%2*460,19+i//2*214)
    b.card.draw(p)
    p.restore()
p.end()
assert out.save(str(ROOT/"assets/hanoi.png"))
