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

    # Regression: 4.5s since last layout must NOT trigger fallback (threshold is 6s)
    bar.place(*valid)
    bar.last_layout -= 4.5
    bar.check_layout()
    assert bar.docked and bar.x() == 0, "False timeout detached pill from taskbar"

    # Regression: Z-order recovery when buried behind Shell_TrayWnd
    raised = []
    with patch("island.above_tray", return_value=False), patch("island.on_top", side_effect=raised.append):
        bar._z_check = 0
        bar.keep_above_tray()
        assert raised == [bar]
        raised.clear()
        full.return_value = True
        bar._z_check = 0
        bar.card.show()
        bar.keep_above_tray()
        assert not bar.isVisible() and not bar.card.isVisible() and not raised
        full.return_value = False
        bar.place(*valid)
        raised.clear()
        bar.card.hide()
        bar.card.show_card()
        assert raised == [bar, bar.card], f"Expected [bar, card], got {raised}"
        bar.card.hide()
    print("Z-order recovery, fullscreen hide and card raise order OK")

    # Regression: Dock.measure() emits every tick and tolerates 2 transient UIA misses
    import desktop
    from contextlib import nullcontext
    from types import SimpleNamespace

    class FakeRect:
        left = 0
        top = 1032
        right = 1920
        bottom = 1080

    class FakeStart:
        bounding_rect = SimpleNamespace(left=470)
        def close(self):
            pass

    find_results = [FakeStart(), None, None, None]
    find_idx = {"i": 0}

    class FakeTaskbar:
        def find_first(self, scope, cond):
            idx = find_idx["i"]
            find_idx["i"] += 1
            return find_results[idx] if idx < len(find_results) else None
        def close(self):
            pass

    class FakeUIA:
        def prop_condition(self, prop, val):
            return 1
        def element_from_handle(self, hwnd):
            return FakeTaskbar()
        def close(self):
            pass

    dock = desktop.Dock()
    dock.stopping = False
    emitted = []
    dock.layout.connect(lambda top, h, left: emitted.append((top, h, left)))
    ticks_seen = {"n": 0}
    def fake_sleep(_sec):
        ticks_seen["n"] += 1
        if ticks_seen["n"] >= 10:
            dock.stopping = True
    fake_user = SimpleNamespace(
        FindWindowW=lambda *a: 123,
        GetSystemMetrics=lambda i: 1920 if i == 0 else 1080,
    )
    with (patch.object(desktop.wincom, "coinit", return_value=nullcontext()),
          patch.object(desktop.wincom, "UIAutomation", FakeUIA),
          patch.object(desktop.wincom, "release", lambda *a: None),
          patch.object(desktop, "user", fake_user),
          patch.object(desktop, "bounds", lambda hwnd: FakeRect()),
          patch.object(desktop.time, "sleep", side_effect=fake_sleep)):
        dock.measure()
    assert len(emitted) == 10, f"Expected 10 emissions (every tick), got {len(emitted)}"
    assert emitted[:9] == [(1032, 48, 470)] * 9, f"Unexpected early emissions: {emitted[:9]}"
    assert emitted[9] == (0, 0, 0), f"Expected fallback on 3rd miss, got {emitted[9]}"
    assert find_idx["i"] == 4, f"Expected 4 UIA lookups (ticks 0,3,6,9), got {find_idx['i']}"
    print("Dock per-tick emit and transient UIA miss tolerance OK")

    # Regression: hardened fullscreen() ignores Alt+Tab/shell overlays, cloaked/invisible windows and maximized DWM borders
    def _rect(l, t, r, b):
        return SimpleNamespace(left=l, top=t, right=r, bottom=b)
    def _check_fs(cls_name, vis_rect, visible=True, cloaked=False):
        class _Buf:
            value = cls_name
        fake_u = SimpleNamespace(
            GetForegroundWindow=lambda: 999,
            IsWindowVisible=lambda h: visible,
            GetClassNameW=lambda h, buf, n: None,
            GetSystemMetrics=lambda i: 1920 if i == 0 else 1080,
        )
        with (patch.object(desktop, "user", fake_u),
              patch.object(desktop.C, "create_unicode_buffer", lambda n: _Buf()),
              patch.object(desktop, "_cloaked", return_value=cloaked),
              patch.object(desktop, "_visible_rect", return_value=vis_rect)):
            return desktop.fullscreen()
    for shell_cls in ("XamlExplorerHostIslandWindow", "TaskSwitcherWnd", "MultitaskingViewFrame", "ForegroundStaging", "Shell_TrayWnd"):
        assert not _check_fs(shell_cls, _rect(0, 0, 1920, 1080)), shell_cls
    assert not _check_fs("Chrome_WidgetWin_1", _rect(0, 0, 1920, 1080), visible=False)
    assert not _check_fs("Chrome_WidgetWin_1", _rect(0, 0, 1920, 1080), cloaked=True)
    assert not _check_fs("Chrome_WidgetWin_1", _rect(0, 0, 1920, 1020))  # maximized above taskbar
    assert _check_fs("Chrome_WidgetWin_1", _rect(0, 0, 1920, 1080))
    print("Hardened fullscreen() overlay/cloak/maximized checks OK")

    # Regression: TrayWatch clean start/refresh/stop and 0ms on_shell_event recovery
    tw = island.TrayWatch(lambda ev: None)
    tw.start()
    assert tw._global_hooks, "Expected global WinEvent hooks installed"
    tw.refresh_tray()
    tw.stop()
    assert not tw._global_hooks and not tw._tray_hooks
    raised.clear()
    bar.place(*valid)
    bar.docked = True
    full.return_value = False
    with patch("island.above_tray", return_value=False), patch("island.on_top", side_effect=raised.append):
        bar.on_shell_event(0x0003)
        assert raised == [bar] and bar._z_guard_timer.isActive()
    bar._z_guard_timer.stop()
    bar.hide()
    full.return_value = False
    with patch.object(bar, "place", side_effect=lambda *a: raised.append(("place", a))):
        raised.clear()
        bar.on_shell_event(0x0003)
        assert raised == [("place", valid)]
    print("TrayWatch lifecycle and 0ms shell-event recovery OK")
