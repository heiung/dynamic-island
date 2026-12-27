"""Tests for IQAir + Windows GPS service, scheduling, consent flow, UI rendering and optional --live check."""
import asyncio
from datetime import datetime
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".deps"))
sys.path.insert(0, str(ROOT))

import air
from hub import Panel
from island import Island, QApplication, QSettings, Qt, QPainter, QColor, QPixmap
from PySide6.QtTest import QTest

OUT_DIR = ROOT / "dist" / "air-tests"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def test_scheduling_and_helpers():
    # xx:05 slot boundaries
    assert air.current_slot(datetime(2026, 12, 27, 15, 4)) == "2026-12-27-14"
    assert air.current_slot(datetime(2026, 12, 27, 15, 5)) == "2026-12-27-15"
    assert air.current_slot(datetime(2026, 12, 27, 0, 2)) == "2026-12-26-23"
    assert air.next_scan_time(datetime(2026, 12, 27, 15, 4)) == datetime(2026, 12, 27, 15, 5)
    assert air.next_scan_time(datetime(2026, 12, 27, 15, 5)) == datetime(2026, 12, 27, 16, 5)
    assert 59.0 <= air.seconds_until_next_scan(datetime(2026, 12, 27, 15, 4), jitter=False) <= 61.0
    assert 3599.0 <= air.seconds_until_next_scan(datetime(2026, 12, 27, 15, 5), jitter=False) <= 3601.0
    # Normalization & EPA tiers
    assert air.normalize_city("Hanoi") == ("Hà Nội", "HN")
    assert air.normalize_city("Ho Chi Minh City") == ("TP. Hồ Chí Minh", "HCM")
    assert air.aqi_meta(32)[1] == "Tốt"
    assert air.aqi_meta(68)[1] == "Trung bình"
    assert air.aqi_meta(162)[1] == "Có hại"
    assert air.pollutant_name("p2") == "Bụi mịn PM2.5"
    print("Scheduling, city normalization & EPA helpers OK")


def make_reading(aqi=68, temp=24, ic="02d"):
    return air.AirReading(
        city="Hà Nội", short_city="HN", state="Hanoi", country="Vietnam",
        aqius=aqi, mainus="p2", temp=temp, humidity=65 if aqi < 151 else 78,
        wind_kmh=11.2 if aqi < 151 else 6.4, pressure=1012 if aqi < 151 else 1016,
        icon=ic, updated_at="15:05", station_ts="2026-12-27T08:00:00.000Z", source="gps",
    )


def save_on_dark(widget, path):
    snap = widget.grab()
    pix = QPixmap(snap.size())
    pix.setDevicePixelRatio(snap.devicePixelRatio())
    pix.fill(QColor("#202120"))
    p = QPainter(pix)
    p.drawPixmap(0, 0, snap)
    p.end()
    assert pix.save(str(path))


def test_consent_cache_alerts_and_ui():
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        bar = Island()
        bar.settings = QSettings(str(td / "prefs.ini"), QSettings.IniFormat)
        bar.theme = 3
        bar.docked = True
        bar.room = 462
        h = bar.hub
        svc = h.air
        svc.cache_path = td / "air_cache.json"
        svc.key_provider = lambda: "demo-key"

        # 1. Default ask: never triggers GPS/fetch
        called = []
        with patch.object(svc, "refresh", side_effect=lambda: called.append(True)):
            svc.start()
        assert svc.state == "consent" and not called

        # Save idle brand-only (restored 16/700 font size) + H1 hover state
        bar.resize(216, 47)
        bar.show()
        bar.frame()
        bar.changed -= 1.0  # finish transition animation immediately
        save_on_dark(bar, OUT_DIR / "verify_taskbar_brand_only.png")
        bar.setAttribute(Qt.WA_UnderMouse, True)
        save_on_dark(bar, OUT_DIR / "verify_h1_hover.png")
        bar.setAttribute(Qt.WA_UnderMouse, False)

        panel = h.panel = Panel(h)
        h.data = {"outputs": {"a": "Speaker"}, "default": "a", "power": (97, True), "brightness": 70, "mute": False}
        panel.sync()
        panel.show()
        panel.tab(1)
        QTest.qWait(150)
        assert panel.consent_overlay.isVisible()
        assert panel.consent_overlay.allow_btn.text() == "Cho phép"
        panel.grab().save(str(OUT_DIR / "verify_consent_v3.png"))
        panel.tab(0)
        QTest.qWait(80)
        panel.brand_btn.setAttribute(Qt.WA_UnderMouse, True)
        panel.brand_btn.update()
        panel.grab().save(str(OUT_DIR / "verify_panel_devices_v2.png"))
        panel.brand_btn.setAttribute(Qt.WA_UnderMouse, False)
        panel.tab(1)
        QTest.qWait(80)

        # 2. Deny button strictly blocks GPS and deletes cache
        QTest.mouseClick(panel.consent_overlay.deny_btn, Qt.LeftButton, pos=panel.consent_overlay.deny_btn.rect().center())
        QTest.qWait(100)
        assert svc.consent == "deny" and svc.state == "denied_app" and not svc.cache_path.exists()
        assert not panel.consent_overlay.isVisible()

        # 3. Allow & normal reading + cache persistence
        alerts = []
        svc.alert_aqi.connect(alerts.append)
        svc.prefs.setValue("location_consent", "allow")
        with patch.object(svc, "key_provider", return_value=""), patch.object(air, "read_gps") as gps:
            svc.refresh()
            assert svc.state == "error" and not svc.busy and not gps.called
        svc._finish("ok", make_reading(68, 24, "02d"))
        assert svc.state == "ok" and svc.cache_path.is_file() and not alerts
        bar.apply_width()
        assert bar.width() == 304
        save_on_dark(bar, OUT_DIR / "verify_taskbar_t2_air.png")

        bar.card.amount = 1.0
        bar.card.target = 1.0
        bar.card.grab().save(str(OUT_DIR / "verify_hover_card_air.png"))
        panel.tab(1)
        QTest.qWait(120)
        panel.grab().save(str(OUT_DIR / "verify_panel_air_68_v2.png"))
        panel.grab().save(str(OUT_DIR / "verify_f2_panel_air.png"))
        panel.tab(0)
        QTest.qWait(220)
        panel.grab().save(str(OUT_DIR / "verify_f2_panel_devices.png"))
        bar.card.grab().save(str(OUT_DIR / "verify_f2_hover_card.png"))
        from extras import Mixer
        mx = Mixer(bar)
        mx.populate()
        mx.grab().save(str(OUT_DIR / "verify_f2_mixer.png"))
        panel.tab(1)
        QTest.qWait(120)
        bar.theme = 0
        panel.refresh_theme()
        QTest.qWait(60)
        panel.grab().save(str(OUT_DIR / "verify_panel_air_spring.png"))
        bar.theme = 1
        panel.refresh_theme()
        QTest.qWait(60)
        panel.grab().save(str(OUT_DIR / "verify_panel_air_summer.png"))
        bar.theme = 2
        panel.refresh_theme()
        QTest.qWait(60)
        panel.grab().save(str(OUT_DIR / "verify_panel_air_autumn.png"))
        bar.theme = 3
        panel.refresh_theme()
        QTest.qWait(60)

        # Reloading inside same slot should use cache without calling refresh()
        called.clear()
        with patch.object(svc, "refresh", side_effect=lambda: called.append(True)):
            svc.start()
        assert svc.reading.aqius == 68 and not called

        # 4. Warning AQI >= 151 triggers alert once per 4h cooldown
        svc._finish("ok", make_reading(162, 19, "50d"))
        assert len(alerts) == 1 and h.event[0] == "air"
        bar.resize(h.event_width(), 47)
        save_on_dark(bar, OUT_DIR / "verify_n2_aqi.png")
        panel.grab().save(str(OUT_DIR / "verify_panel_air_162.png"))
        h.dismiss()
        h.alert("update", "Đã cập nhật Kenamic", "Phiên bản 1.3.2")
        bar.resize(h.event_width(), 47)
        save_on_dark(bar, OUT_DIR / "verify_n2_notif.png")
        h.dismiss()
        svc._finish("ok", make_reading(170, 19, "50d"))
        assert len(alerts) == 1  # cooled down

        # 5. OS denied state shows Windows Location prompt button
        svc.reading = None
        svc._finish("denied", None)
        assert svc.state == "denied_os" and panel.air_page.action_btn.isVisible()
        assert panel.air_page.action_btn.text() == "Mở Cài đặt Vị trí"
        panel.grab().save(str(OUT_DIR / "verify_panel_denied_os.png"))

        svc.stop()
        panel.hide()
        bar.hide()
    print("Consent gating, disk cache, AQI alerts, cooldown & UI grabs OK")


def test_live():
    key = air.api_key()
    assert key, "Missing IQAir API key (.iqair_key or IQAIR_API_KEY)"
    status, lat, lon = asyncio.run(air.read_gps())
    print(f"Live GPS status={status} lat={lat:.2f} lon={lon:.2f}")
    assert status == "ok", f"GPS failed: {status} {lon}"
    reading = air.fetch_iqair(lat, lon, key)
    assert 0 <= reading.aqius <= 500
    assert -50 <= reading.temp <= 60
    assert 0 <= reading.humidity <= 100
    assert reading.pressure > 800
    print(
        f"Live IQAir OK: city={reading.city} ({reading.short_city}), "
        f"AQI={reading.aqius} ({air.aqi_meta(reading.aqius)[1]}), "
        f"temp={reading.temp}°C, humidity={reading.humidity}%, "
        f"wind={reading.wind_kmh} km/h, pressure={reading.pressure} hPa, "
        f"main={reading.mainus}, icon={reading.icon}"
    )


if __name__ == "__main__":
    test_scheduling_and_helpers()
    test_consent_cache_alerts_and_ui()
    if "--live" in sys.argv:
        test_live()
