from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from island import Card, QApplication, QPainter, QColor, QPixmap, Track, THEMES, P, layer, now, smooth

app = QApplication([])
air = SimpleNamespace(reading=None)
bar = SimpleNamespace(brand="Kenamic", hub=SimpleNamespace(air=air), track=Track(), reduce=False,
                      phase=4, power=0, accent=None, art=QPixmap(), angle=0, is_favorite=lambda: False,
                      sleep=SimpleNamespace(remaining=lambda: 0))
card = Card(bar)
card.amount = 1
reading = SimpleNamespace(temp=27, humidity=74, icon="02d", aqius=68, city="Hà Nội")
out = layer(920, 828, 1.25)
out.fill(QColor("#101217"))
p = QPainter(out)
try:
    smooth(p)
    for bar.theme in range(len(THEMES)):
        for column, air.reading in enumerate((None, reading)):
            p.save()
            p.translate(12+455*column, 12+204*bar.theme)
            card.draw(p)
            p.restore()
            assert set(card.hit) == {"0", "1", "2", "3"} | ({"air"} if column else set())
            for i in range(4):
                assert card.item(P(292+39*i, 162)) == str(i)
            for x in (260, 369):
                assert card.item(P(x, 108)) == ("air" if column else "")
    bar.track = Track("Title", "Artist", "", True, 89, 217, 1, now(), b"", True, True, True)
    card.grab()
    assert set(card.hit) == {"heart", "prev", "toggle", "next", "search", "seek"}
finally:
    p.end()

if len(sys.argv) == 2:
    assert out.save(sys.argv[1])
print("Idle card and media controls OK")
