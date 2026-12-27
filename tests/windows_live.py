"""Opt-in test of the native worker + panel. Restore the starting brightness on exit."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from island import *
from PySide6.QtTest import QTest
from PySide6.QtCore import QTemporaryDir,QEventLoop
from hub import Panel
from hardware import display, power, endpoints, microphone
from extras import sessions

def advance(ms):
    loop=QEventLoop()
    QTimer.singleShot(ms,loop.quit)
    loop.exec()

def until(condition,seconds=4):
    limit=now()+seconds
    while not condition() and now()<limit:
        advance(50)
    assert condition(), "Timeout waiting for device"

if __name__=="__main__":
    if "--brightness" not in sys.argv:
        sys.exit("Pass --brightness for a temporary two-point adjustment")
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    tmp=QTemporaryDir()
    b=Island()
    b.settings=QSettings(tmp.path()+"/test.ini",QSettings.IniFormat)
    h=b.hub
    a=h.panel=Panel(h)
    h.downloads.start(tmp.path())
    h.hardware.start()
    errors=[]
    h.hardware.problem.connect(errors.append)
    a.show()
    before=display()
    assert before is not None
    new=before+2 if before<99 else before-2
    try:
        until(lambda: h.data.get("brightness")==before)
        assert a.light.value()==before
        print("Panel output list",a.out.count(),"OS device count",len(endpoints()))
        assert a.out.count()==len(endpoints())
        assert h.data['mute']==bool(microphone().GetMute())
        assert h.data['power']==power()
        print("Power and mic state match Windows")
        def pt(value):
            return QPoint(round(46+320*value/100),21)
        QTest.mousePress(a.light,Qt.LeftButton,pos=pt(before))
        QTest.mouseMove(a.light,pt(new))
        until(lambda:display()==new)
        print("During drag:",display(),a.light.value())
        QTest.mouseRelease(a.light,Qt.LeftButton,pos=pt(new))
        until(lambda: h.data['brightness']==new and a.pending_light is None)
        advance(300)
        print("On release:",display(),a.light.value())
        QTest.mouseClick(a.light,Qt.LeftButton,pos=pt(before))
        until(lambda: display()==before and h.data['brightness']==before)
        assert not errors,errors
        print("Restored:",display(),a.light.value())
        QTest.mouseClick(a.mix,Qt.LeftButton,pos=a.mix.rect().center())
        advance(200)
        assert b.mixer.isVisible()
        from PySide6.QtWidgets import QSlider
        print("Mixer sessions:",len(sessions()),"sliders:",len(b.mixer.findChildren(QSlider)))
        b.mixer.hide()
        files=[]
        h.downloads.complete.connect(files.append)
        path=Path(tmp.path())/"file.crdownload"
        path.write_bytes(b"example")
        advance(350)
        path.rename(path.with_suffix(".txt"))
        until(lambda:bool(files),6)
        assert h.event[0]=="file" and files[0].name=="file.txt"
        print("File watcher emitted completed event for final file")
    finally:
        a.debounce.stop()
        h.stop()
        advance(300)
        if display()==new:
            display(before)
        print("WMI final brightness:",display())
