"""Windows integration test with an independent topmost overlay, no shell changes."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/".deps")]
from PySide6.QtCore import Qt, QSettings, QTimer
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtTest import QTest

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
if len(sys.argv)>1:
    overlay = QWidget(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
    overlay.setAttribute(Qt.WA_ShowWithoutActivating)
    overlay.setWindowOpacity(.06)
    overlay.setGeometry(*map(int,sys.argv[1:]))
    overlay.show()
    QTimer.singleShot(80, lambda: print("ready",flush=True))
    QTimer.singleShot(620,app.quit)
    sys.exit(app.exec())

import desktop
import island
desktop.user.GetForegroundWindow.restype = desktop.W.HWND
screen = app.primaryScreen()
scale = screen.devicePixelRatio()
# Use a separate strip above the live taskbar. A running copy of Kenamic
# can legitimately reclaim its own slot while this test owns a second HWND.
valid = (round((screen.geometry().height()-112)*scale),round(48*scale),round(470*scale))

with tempfile.TemporaryDirectory() as td:
    bar = island.Island()
    bar.settings = QSettings(str(Path(td)/"test.ini"), QSettings.IniFormat)
    # Unrelated apps may switch focus during the wait. Detect actual activation
    # of this process, including a transient focus change inside the event loop.
    activations=[]
    app.focusWindowChanged.connect(lambda w: activations.append(w) if w else None)
    bar.tray_watch.start()
    for floating in (False, True):
        bar.floating = floating
        bar.place(*valid)
        QTest.qWait(60)
        target = bar.geometry()
        assert bar.isVisible() and not desktop.covered(bar)
        for rect in (target, screen.geometry()):
            with subprocess.Popen([sys.executable,"-B",__file__,*map(str,rect.getRect())],
                                  stdout=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW) as child:
                assert child.stdout.readline().strip()=="ready"
                assert desktop.covered(bar), "Test overlay did not cover the pill"
                focus = desktop.user.GetForegroundWindow()
                assert focus != int(bar.winId()) and not activations
                bar.on_shell_event(0x0003)
                QTest.qWait(40)
                assert bar.isVisible() and bar.geometry()==target and not desktop.covered(bar), (
                    floating,rect,target,bar.geometry(),bar.isVisible(),bar._tray_blocked,desktop.above_tray(bar),desktop.covered(bar))
                current = desktop.user.GetForegroundWindow()
                assert current != int(bar.winId()) and not activations, "Island stole focus"
                if focus != current:
                    print("Foreground switched between other apps")
                assert child.wait(timeout=3)==0
        bar.showMinimized()
        QTest.qWait(40)
        bar.on_shell_event(0x0017)
        QTest.qWait(60)
        assert not bar.isMinimized() and bar.isVisible() and not desktop.covered(bar)
        assert desktop.user.GetForegroundWindow()!=int(bar.winId()) and not activations, "Restore stole focus"
        # Exercise a native hide without changing the Qt widget's logical state.
        desktop.user.SetWindowPos(int(bar.winId()),None,0,0,0,0,0x0097)
        QTest.qWait(80)
        assert bar.isVisible() and desktop.user.IsWindowVisible(int(bar.winId()))
        assert desktop.user.GetForegroundWindow()!=int(bar.winId()) and not activations, "Show stole focus"
        print("Floating" if floating else "Docked", "overlay, full-screen bounds, focus, minimize and native hide OK")
    bar.tray_watch.stop()
    bar._z_guard_timer.stop()
    bar.hide()
