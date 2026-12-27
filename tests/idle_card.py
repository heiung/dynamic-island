from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from island import Island, Card, QApplication, QPainter, QColor, QPixmap, Track, THEMES, P, layer, now, smooth

app = QApplication([])
air = SimpleNamespace(reading=None)
bar = SimpleNamespace(brand="Kenamic", hub=SimpleNamespace(air=air), track=Track(), reduce=False,
                      phase=4, power=0, accent=None, art=QPixmap(), angle=0,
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
        for light_mode in (False, True):
            bar.light = light_mode
            for column, air.reading in enumerate((None, reading)):
                if not light_mode:
                    p.save()
                    p.translate(12+455*column, 12+204*bar.theme)
                    card.draw(p)
                    p.restore()
                else:
                    card.grab()
                assert set(card.hit) == {"0", "1", "2", "3"} | ({"air"} if column else set())
                for i in range(4):
                    assert card.item(P(292+39*i, 162)) == str(i)
                for x in (260, 369):
                    assert card.item(P(x, 108)) == ("air" if column else "")
    bar.track = Track("Title", "Artist", "", True, 89, 217, 1, now(), b"", True, True, True)
    for light_mode in (False, True):
        bar.light = light_mode
        card.grab()
        assert set(card.hit) == {"prev", "toggle", "next", "seek"}
finally:
    p.end()

if len(sys.argv) == 2:
    assert out.save(sys.argv[1])
print("Idle card and media controls OK")

# Compare the cached idle path with full redraws on the same device scale.
pill = Island()
pill.brand = pill.line = "Kenamic"
pill.docked = True
pill.changed = now() - 1
def snapshot(draw):
    pix = layer(pill.width(), pill.height(), pill.devicePixelRatioF())
    painter = QPainter(pix)
    try:
        smooth(painter)
        assert draw(painter) is not False
    finally:
        painter.end()
    return pix.toImage()

for light_mode in (False, True):
    pill.light = light_mode
    for pill.theme in range(len(THEMES)):
        for pill.hub.air.reading in (None, reading):
            pill.resize(pill.idle_width(), 47)
            for pill.phase in (0, .125, 1.25, 5):
                assert snapshot(pill.draw_idle) == snapshot(pill.draw), (light_mode, pill.theme, pill.phase)
            cached = pill._idle_pix
            pill.phase += .125
            assert snapshot(pill.draw_idle) == snapshot(pill.draw)
            assert pill._idle_pix is cached
pill.light = False

# Avoid stale text or a missing transition when leaving the idle state.
pill.notice_end = now() + 2
assert not pill.draw_idle(None)
pill.notice_end = 0
pill.changed = now()
assert not pill.draw_idle(None)
pill.changed -= 1
pill.docked = False
assert not pill.draw_idle(None)
pill.docked = True
pill.brand = pill.line = "A very long name that must keep scrolling"
assert not pill.draw_idle(None)
pill.brand = pill.line = "Kenamic"
pill.track = bar.track
assert not pill.draw_idle(None)
print("Pixel comparison with full redraws passed for all four seasons")
