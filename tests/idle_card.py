from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from island import live, Island, Card, QApplication, QPainter, QColor, QPixmap, Track, THEMES, P, layer, now, smooth

app = QApplication([])
air = SimpleNamespace(reading=None)
bar = SimpleNamespace(brand="Kenamic", hub=SimpleNamespace(air=air), track=Track(), reduce=False,
                      phase=4, power=0, accent=None,
                      sleep=SimpleNamespace(remaining=lambda: 0))
card = Card(bar)
card.amount = 1
reading = SimpleNamespace(temp=27, humidity=74, icon="02d", aqius=68, city="Hà Nội")
out = layer(920, 12+204*len(THEMES), 1.25)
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
                assert set(card.hit) == ({"air"} if column else set())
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
print("Pixel comparison with full redraws passed for all 18 scenes")

# A fixed clock and playback position isolate scene motion from the transport.
from unittest.mock import patch
from datetime import datetime
bar.track = Track("Demo", "Kenamic", "", True, 80, 217, 1, 0, b"", True, True, True)
bar.light = False
pill.docked = False
pill.resize(334,38)
pill.track = bar.track
pill.line = "Demo"
pill.changed = now()-2
with patch("scenes.datetime") as clock:
    clock.now.return_value = datetime(2026,1,1,10,15)
    for bar.theme in range(len(THEMES)):
        pill.theme = bar.theme
        for reduce in (True,False):
            bar.reduce = pill.reduce = reduce
            bar.phase = pill.phase = .1
            a = card.grab().toImage()
            small = snapshot(pill.draw).copy(0,0,round(52*pill.devicePixelRatioF()),round(38*pill.devicePixelRatioF()))
            bar.phase = pill.phase = 1.35
            assert (card.grab().toImage()==a)==reduce, (bar.theme,reduce)
            assert (snapshot(pill.draw).copy(small.rect())==small)==reduce, (bar.theme,reduce)
    bar.theme=3
    bar.reduce=True
    first=card.grab().toImage()
    clock.now.return_value = datetime(2026,1,1,11,30)
    assert card.grab().toImage()!=first
# Isolate foreground motion from title scrolling, the meter and the media clock.
def effect(theme, t, panel, playing, reduced):
    w,h=(440,192) if panel else (334,38)
    pix=layer(w,h,1)
    p=QPainter(pix)
    try:
        smooth(p)
        live(p,w,h,theme,t,panel=panel,playing=playing,reduce=reduced)
    finally:
        p.end()
    return pix.toImage()

assert len(THEMES)==18 and len({s.key for s in THEMES})==18
for theme in range(8,len(THEMES)):
    for panel,playing in ((True,True),(False,True),(False,False)):
        one=effect(theme,.23,panel,playing,False)
        two=effect(theme,1.62,panel,playing,False)
        assert one!=two, (theme,panel,playing)
        assert effect(theme,.23,panel,playing,True)==effect(theme,1.62,panel,playing,True)
        if panel:
            assert one.copy(0,152,440,40)==two.copy(0,152,440,40)
print("10 new effects animate independently on card, playing pill and idle pill")
print("Wallpaper animation, reduced motion and market clock OK")

# The artwork can drive the palette but must not occupy any playback pixels.
cover = QPixmap(32,32)
cover.fill(QColor("#e73864"))
with patch("scenes.datetime") as clock, patch.object(Track,"elapsed",return_value=80):
    clock.now.return_value = datetime(2026,1,1,10,15)
    pill.reduce = bar.reduce = True
    for pill.theme in range(len(THEMES)):
        bar.theme = pill.theme
        for pill.light in (False,True):
            bar.light = pill.light
            for pill.docked, width in ((False,176),(True,334)):
                pill.resize(width,38)
                pill.art = bar.art = QPixmap()
                compact = snapshot(pill.draw)
                expanded = card.grab().toImage()
                pill.art = bar.art = cover
                assert compact == snapshot(pill.draw)
                assert expanded == card.grab().toImage()
print("Disc-free compact and expanded playback on all 18 backgrounds OK")
