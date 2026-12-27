"""Startup regression tests, independent of the user's taskbar settings."""
import sys
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import island
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

app = QApplication([])
screen = app.primaryScreen()
dpr = screen.devicePixelRatio()
height = round(screen.geometry().height()*dpr)
tray = round(48*dpr)
valid = (height-tray, tray, round(470*dpr))
with TemporaryDirectory() as td, patch("island.fullscreen",return_value=False) as full:
    bar = island.Island()
    bar.settings = QSettings(str(Path(td)/"test.ini"),QSettings.IniFormat)
    bar.floating = False
    bar.check_layout()
    for params in (None, (0,0,0), (height-tray,tray,0), (height-2,2,100)):
        if params:
            bar.place(*params)
        assert bar.isVisible() and bar.width() >= 176 and bar.height() == 38
        assert screen.availableGeometry().contains(bar.geometry())
        assert not bar.settings.contains("floating")
    print("Missing layout, auto-hidden taskbar, left alignment and late Explorer OK")
    bar.place(*valid)
    assert bar.isVisible() and bar.x()==0 and bar.docked and bar.y()>=screen.geometry().height()-49
    full.return_value = True
    bar.place(*valid)
    assert not bar.isVisible()
    full.return_value = False
    bar.last_layout -= 8
    bar.check_layout()
    assert bar.isVisible()
    bar.reveal()
    assert bar.hub.panel.isVisible()
    bar.reveal()
    assert bar.hub.panel.isVisible()
    bar.hub.panel.hide()
    bar.hide()
    print("Normal dock, fullscreen, timeout and repeated open OK")
