"""Automatic Windows GPS + IQAir AirVisual v2 weather and AQI service and panel UI."""
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
import logging
import math
from pathlib import Path
import random
import threading
from time import monotonic
import os

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainterPath, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from panel_ui import ACCENTS, SOFT, WHITE, Action, Page, box, glyph, hover, init, painter, theme_of, is_light, accent_for, pal
from scenes import P, R, color, font, gradient, label, rounded, spot
import update_core as core

ROOT = Path(__file__).resolve().parent
ALERT_THRESHOLD = 151
ALERT_COOLDOWN = 4 * 3600

_CITY_MAP = {
    "hanoi": ("Hà Nội", "HN"),
    "ha noi": ("Hà Nội", "HN"),
    "ho chi minh city": ("TP. Hồ Chí Minh", "HCM"),
    "ho chi minh": ("TP. Hồ Chí Minh", "HCM"),
    "thanh pho ho chi minh": ("TP. Hồ Chí Minh", "HCM"),
    "saigon": ("TP. Hồ Chí Minh", "HCM"),
    "da nang": ("Đà Nẵng", "ĐN"),
    "danang": ("Đà Nẵng", "ĐN"),
    "haiphong": ("Hải Phòng", "HP"),
    "hai phong": ("Hải Phòng", "HP"),
    "can tho": ("Cần Thơ", "CT"),
    "cantho": ("Cần Thơ", "CT"),
    "hue": ("Huế", "Huế"),
    "nha trang": ("Nha Trang", "NT"),
    "vung tau": ("Vũng Tàu", "VT"),
    "da lat": ("Đà Lạt", "ĐL"),
    "dalat": ("Đà Lạt", "ĐL"),
    "bien hoa": ("Biên Hòa", "BH"),
}


def api_key():
    env = os.environ.get("IQAIR_API_KEY", "").strip()
    if env:
        return env
    try:
        path = ROOT / ".iqair_key"
        if path.is_file():
            val = path.read_text(encoding="utf-8").strip()
            if val:
                return val
    except OSError:
        pass
    try:
        import air_secret
        val = str(getattr(air_secret, "IQAIR_API_KEY", "")).strip()
        if val:
            return val
    except ImportError:
        pass
    return ""


def normalize_city(city, state=""):
    raw = str(city or state or "Khu vực").strip()
    key = " ".join(raw.casefold().split())
    if key in _CITY_MAP:
        return _CITY_MAP[key]
    words = raw.split()
    if len(raw) <= 10:
        return raw, raw
    if len(words) >= 2:
        short = "".join(w[0].upper() for w in words[:4] if w[0].isalpha())
        if len(short) >= 2:
            return raw, short
    return raw, raw[:9].rstrip() + "…"


def aqi_meta(aqi, light=False):
    if light:
        if aqi <= 50:
            return "#158c55", "Tốt", ""
        if aqi <= 100:
            return "#a67200", "Trung bình", ""
        if aqi <= 150:
            return "#c2540a", "Nhạy cảm", "Nhóm nhạy cảm nên giảm ngoài trời"
        if aqi <= 200:
            return "#cc2b31", "Có hại", "Hạn chế ngoài trời · Đeo khẩu trang"
        if aqi <= 300:
            return "#783bc4", "Rất có hại", "Tránh ra ngoài · Đóng cửa sổ"
        return "#a81d54", "Nguy hại", "Ở trong nhà · Bật lọc không khí"
    if aqi <= 50:
        return "#7be5ad", "Tốt", ""
    if aqi <= 100:
        return "#ffd86b", "Trung bình", ""
    if aqi <= 150:
        return "#ffa45b", "Nhạy cảm", "Nhóm nhạy cảm nên giảm ngoài trời"
    if aqi <= 200:
        return "#ff7675", "Có hại", "Hạn chế ngoài trời · Đeo khẩu trang"
    if aqi <= 300:
        return "#c59bff", "Rất có hại", "Tránh ra ngoài · Đóng cửa sổ"
    return "#e57399", "Nguy hại", "Ở trong nhà · Bật lọc không khí"


def pollutant_name(code):
    return {
        "p2": "Bụi mịn PM2.5",
        "p1": "Bụi mịn PM10",
        "o3": "Ozon (O3)",
        "n2": "Khí NO2",
        "s2": "Khí SO2",
        "co": "Khí CO",
    }.get(str(code or "").lower(), "Bụi mịn PM2.5")


def weather_desc(code):
    return {
        "01d": "Trời quang",
        "01n": "Đêm quang",
        "02d": "Nhiều mây",
        "02n": "Ít mây",
        "03d": "Mây rải rác",
        "03n": "Mây rải rác",
        "04d": "Trời âm u",
        "04n": "Trời âm u",
        "09d": "Mưa rào",
        "09n": "Mưa rào",
        "10d": "Có mưa",
        "10n": "Có mưa",
        "11d": "Có dông",
        "11n": "Có dông",
        "13d": "Có tuyết",
        "13n": "Có tuyết",
        "50d": "Mù bụi nhẹ",
        "50n": "Sương mù",
    }.get(str(code or "").lower(), "Nhiều mây")


def draw_weather_icon(p, cx, cy, code="02d", size=24, light=False):
    """Crisp vector weather glyph matching IQAir `ic` codes (zero external PNGs)."""
    ic = str(code or "02d").lower()
    p.save()
    p.translate(cx, cy)
    s = size / 24.0
    p.scale(s, s)
    p.setPen(Qt.NoPen)
    if ic in ("01d", "02d"):
        sun_x, sun_y, sun_r = (0, 0, 6.2) if ic == "01d" else (3.5, -3.5, 5.2)
        spot(p, sun_x, sun_y, 12 if ic == "01d" else 9, "#f5a623" if light else "#ffd86b", 0.24 if light else 0.30)
        p.setBrush(QColor("#f5a623" if light else "#ffdc73"))
        p.drawEllipse(P(sun_x, sun_y), sun_r, sun_r)
    elif ic in ("01n", "02n"):
        mx, my, mr = (0, 0, 6.2) if ic == "01n" else (3.2, -3.4, 5.0)
        spot(p, mx, my, 10, "#4a6491" if light else "#cfe0ff", 0.20 if light else 0.24)
        p.setBrush(QColor("#4a6491" if light else "#e3ecff"))
        p.drawEllipse(P(mx, my), mr, mr)
        p.setBrush(QColor("#f4f6fa" if light else "#1e2636"))
        p.drawEllipse(P(mx + mr * 0.45, my - mr * 0.25), mr * 0.85, mr * 0.85)
    if ic not in ("01d", "01n"):
        if light:
            c_main = {
                "04d": "#687c9b", "04n": "#5c708f",
                "09d": "#687c9b", "09n": "#5c708f",
                "11d": "#5f7290", "11n": "#546785",
                "50d": "#7d90ad", "50n": "#7285a2",
            }.get(ic, "#7d90ad")
        else:
            c_main = {
                "04d": "#bfc9dc", "04n": "#b5c0d4",
                "09d": "#bcc8dd", "09n": "#b1bdd2",
                "11d": "#aeb9ce", "11n": "#a3aec4",
                "50d": "#cfd8e8", "50n": "#c2cde0",
            }.get(ic, "#e8effa")
        ox, oy = (-1.5, 3.0) if ic in ("02d", "02n") else (0, 1.5)
        if ic in ("09d", "09n", "10d", "10n", "11d", "11n", "13d", "13n"):
            oy = -0.2
        p.setBrush(QColor(c_main))
        p.drawRoundedRect(R(ox - 8.5, oy - 1.5, 17, 6.6), 3.3, 3.3)
        p.drawEllipse(P(ox - 3.2, oy - 1.8), 4.6, 4.6)
        p.drawEllipse(P(ox + 2.8, oy - 1.0), 3.6, 3.6)
    if ic in ("50d", "50n"):
        p.setPen(QPen(color("#5f7394" if light else "#e0e8f5", 0.72), 1.4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(P(-6.5, 9.2), P(4.5, 9.2))
        p.drawLine(P(-3.5, 12.0), P(7.0, 12.0))
    elif ic in ("09d", "09n", "10d", "10n"):
        p.setPen(QPen(color("#2b82d4" if light else "#79c8ff", 0.92), 1.5, Qt.SolidLine, Qt.RoundCap))
        for rx in (-4, 0, 4):
            p.drawLine(P(rx, 7.6), P(rx - 1.3, 11.2))
    elif ic in ("11d", "11n"):
        p.setPen(QPen(QColor("#d98a00" if light else "#ffd86b"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(P(0.8, 5.8), P(-2.2, 9.2))
        p.drawLine(P(-2.2, 9.2), P(0.9, 9.2))
        p.drawLine(P(0.9, 9.2), P(-1.4, 12.5))
    elif ic in ("13d", "13n"):
        p.setBrush(QColor("#4f86c6" if light else "#e8f4ff"))
        for rx, ry in ((-4, 8.8), (0, 10.6), (4, 8.8)):
            p.drawEllipse(P(rx, ry), 1.25, 1.25)
    p.restore()


def draw_metric_icon(p, kind, cx, cy, ink):
    """Crisp seasonal-accent vector icon for humidity, wind and pressure cards."""
    p.save()
    p.translate(cx, cy)
    if kind == "humidity":
        path = QPainterPath()
        path.moveTo(0, -6.5)
        path.cubicTo(4.2, -1.2, 5.2, 1.5, 5.2, 3.0)
        path.cubicTo(5.2, 5.6, 2.9, 7.0, 0, 7.0)
        path.cubicTo(-2.9, 7.0, -5.2, 5.6, -5.2, 3.0)
        path.cubicTo(-5.2, 1.5, -4.2, -1.2, 0, -6.5)
        path.closeSubpath()
        p.setBrush(color(ink, 0.20))
        p.setPen(QPen(color(ink, 0.95), 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(color(ink, 0.65), 1.0, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(R(-2.8, 0.8, 5.6, 4.4), 195 * 16, 68 * 16)
    elif kind == "wind":
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(color(ink, 0.95), 1.45, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        w1 = QPainterPath()
        w1.moveTo(-6.8, -1.8)
        w1.lineTo(2.4, -1.8)
        w1.cubicTo(5.2, -1.8, 5.5, -6.0, 2.8, -6.0)
        w1.cubicTo(1.2, -6.0, 0.8, -4.8, 1.2, -4.2)
        p.drawPath(w1)
        w2 = QPainterPath()
        w2.moveTo(-7.2, 1.4)
        w2.lineTo(5.0, 1.4)
        w2.cubicTo(7.4, 1.4, 7.6, 5.6, 4.8, 5.6)
        w2.cubicTo(3.2, 5.6, 2.8, 4.4, 3.2, 3.8)
        p.drawPath(w2)
        p.drawLine(P(-5.2, 4.8), P(-0.8, 4.8))
    elif kind == "pressure":
        p.setBrush(color(ink, 0.14))
        p.setPen(Qt.NoPen)
        p.drawEllipse(P(0, 0), 6.2, 6.2)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(color(ink, 0.95), 1.45, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(R(-6.2, -6.2, 12.4, 12.4), -40 * 16, 260 * 16)
        for ang in (210, 150, 90, 30, -30):
            rad = math.radians(ang)
            p.drawLine(
                P(4.0 * math.cos(rad), -4.0 * math.sin(rad)),
                P(5.8 * math.cos(rad), -5.8 * math.sin(rad)),
            )
        p.drawLine(P(0, 0.2), P(3.0, -3.2))
        p.setPen(Qt.NoPen)
        p.setBrush(color(ink, 0.95))
        p.drawEllipse(P(0, 0.2), 1.45, 1.45)
    p.restore()


@dataclass(frozen=True)
class AirReading:
    city: str
    short_city: str
    state: str
    country: str
    aqius: int
    mainus: str
    temp: int
    humidity: int
    wind_kmh: float
    pressure: int
    icon: str
    updated_at: str
    station_ts: str = ""
    source: str = "gps"

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        city, short = normalize_city(data.get("city", ""), data.get("state", ""))
        return cls(
            city=city,
            short_city=str(data.get("short_city") or short),
            state=str(data.get("state", "")),
            country=str(data.get("country", "")),
            aqius=max(0, int(data["aqius"])),
            mainus=str(data.get("mainus", "p2")),
            temp=round(float(data["temp"])),
            humidity=max(0, min(100, round(float(data["humidity"])))),
            wind_kmh=round(max(0.0, float(data["wind_kmh"])), 1),
            pressure=round(float(data["pressure"])),
            icon=str(data.get("icon", "02d")),
            updated_at=str(data.get("updated_at", "")),
            station_ts=str(data.get("station_ts", "")),
            source=str(data.get("source", "gps")),
        )


def current_slot(dt=None):
    now_dt = dt or datetime.now()
    anchor = now_dt if now_dt.minute >= 5 else (now_dt - timedelta(hours=1))
    return anchor.strftime("%Y-%m-%d-%H")


def next_scan_time(dt=None):
    now_dt = dt or datetime.now()
    target = now_dt.replace(minute=5, second=0, microsecond=0)
    if target <= now_dt:
        target += timedelta(hours=1)
    return target


def seconds_until_next_scan(dt=None, jitter=True):
    now_dt = dt or datetime.now()
    delta = (next_scan_time(now_dt) - now_dt).total_seconds()
    if jitter:
        delta += random.uniform(2.0, 28.0)
    return max(5.0, delta)


async def read_gps():
    """Request Windows Location permission and read coordinates via WinRT Geolocator."""
    try:
        from winrt.windows.devices.geolocation import (
            GeolocationAccessStatus,
            Geolocator,
            PositionAccuracy,
        )
        status = await Geolocator.request_access_async()
        if status != GeolocationAccessStatus.ALLOWED:
            return ("denied", None, None)
        locator = Geolocator()
        locator.desired_accuracy = PositionAccuracy.DEFAULT
        pos = await locator.get_geoposition_async_with_age_and_timeout(
            timedelta(minutes=15),
            timedelta(seconds=10),
        )
        coord = pos.coordinate.point.position
        return ("ok", float(coord.latitude), float(coord.longitude))
    except PermissionError:
        return ("denied", None, None)
    except OSError as err:
        if getattr(err, "winerror", None) in (-2147024891, 5):  # E_ACCESSDENIED
            return ("denied", None, None)
        logging.warning("Windows GPS read failed: %s", type(err).__name__)
        return ("error", None, "Không đọc được tín hiệu định vị Windows.")
    except Exception as err:
        logging.warning("Windows GPS unavailable: %s", type(err).__name__)
        msg = str(err).lower()
        if "access is denied" in msg or "0x80070005" in msg:
            return ("denied", None, None)
        return ("error", None, "Chưa lấy được vị trí GPS từ Windows.")


def fetch_iqair(lat, lon, key):
    import urllib.error
    import urllib.parse
    if not key:
        raise ValueError("Chưa có khóa IQAir trong bản cài đặt.")
    qkey = urllib.parse.quote(key, safe="")
    url = f"https://api.airvisual.com/v2/nearest_city?lat={lat:.5f}&lon={lon:.5f}&key={qkey}"
    try:
        with core.fetch(url, timeout=15) as resp:
            payload = json.loads(resp.read(65536))
    except urllib.error.HTTPError as err:
        status = ""
        try:
            body = json.loads(err.read(4096))
            status = str(body.get("data", {}).get("message") or body.get("status") or "")
        except Exception:
            pass
        messages = {
            "incorrect_api_key": "Khóa IQAir không hợp lệ.",
            "api_key_expired": "Khóa IQAir đã hết hạn.",
            "call_limit_reached": "Tạm chạm hạn mức IQAir, sẽ thử lại sau.",
            "too_many_requests": "Tạm chạm hạn mức IQAir, sẽ thử lại sau.",
            "no_nearest_station": "Chưa có trạm đo gần vị trí của bạn.",
        }
        raise RuntimeError(messages.get(status, f"IQAir trả về lỗi HTTP {err.code}.")) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        raise RuntimeError("Không kết nối được IQAir.") from None
    if payload.get("status") != "success":
        raise RuntimeError("Dữ liệu IQAir không hợp lệ.")
    data = payload["data"]
    cur = data["current"]
    pol = cur["pollution"]
    wx = cur["weather"]
    city, short = normalize_city(data.get("city", ""), data.get("state", ""))
    return AirReading(
        city=city,
        short_city=short,
        state=str(data.get("state", "")),
        country=str(data.get("country", "")),
        aqius=max(0, int(pol["aqius"])),
        mainus=str(pol.get("mainus", "p2")),
        temp=round(float(wx["tp"])),
        humidity=max(0, min(100, round(float(wx["hu"])))),
        wind_kmh=round(max(0.0, float(wx["ws"])) * 3.6, 1),
        pressure=round(float(wx["pr"])),
        icon=str(wx.get("ic", "02d")),
        updated_at=datetime.now().strftime("%H:%M"),
        station_ts=str(pol.get("ts", "")),
        source="gps",
    )


class AirService(QObject):
    updated = Signal()
    alert_aqi = Signal(object)
    _done = Signal(str, object)

    def __init__(self, hub):
        super().__init__(hub)
        self.hub = hub
        self.cache_path = ROOT / "air_cache.json"
        self.key_provider = api_key
        self.state = "consent"
        self.reading = None
        self.error = ""
        self.busy = False
        self.stopping = False
        self._pending_os_recheck = False
        self._last_alert = -1e9
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._scheduled_refresh)
        self._done.connect(self._finish)

    @property
    def prefs(self):
        return self.hub.bar.settings

    @property
    def consent(self):
        value = str(self.prefs.value("location_consent", "ask", type=str) or "ask").strip().lower()
        return value if value in ("ask", "allow", "deny") else "ask"

    def start(self):
        self.stopping = False
        consent = self.consent
        if consent == "ask":
            self.state = "consent"
            self.reading = None
            self.updated.emit()
            return
        if consent == "deny":
            self.state = "denied_app"
            self.reading = None
            self.updated.emit()
            return
        slot = self._load_cache()
        self.schedule_next()
        if self.reading is None or slot != current_slot():
            self.refresh()
        else:
            self.state = "ok"
            self.updated.emit()

    def stop(self):
        self.stopping = True
        self.timer.stop()

    def _load_cache(self):
        try:
            if not self.cache_path.is_file():
                return None
            raw = json.loads(self.cache_path.read_text(encoding="utf-8"))
            self.reading = AirReading.from_dict(raw["reading"])
            self.state = "ok"
            return str(raw.get("slot", ""))
        except (OSError, ValueError, KeyError, TypeError):
            self.reading = None
            return None

    def _save_cache(self, reading):
        try:
            payload = {"slot": current_slot(), "reading": reading.to_dict()}
            self.cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def grant_consent(self):
        self.prefs.setValue("location_consent", "allow")
        self.prefs.sync()
        self.state = "loading"
        self.error = ""
        self.updated.emit()
        self.schedule_next()
        self.refresh()

    def deny_consent(self):
        self.prefs.setValue("location_consent", "deny")
        self.prefs.sync()
        self.timer.stop()
        self.reading = None
        self.error = ""
        self.state = "denied_app"
        try:
            self.cache_path.unlink(missing_ok=True)
        except OSError:
            pass
        self.updated.emit()

    def open_windows_settings(self):
        self._pending_os_recheck = True
        try:
            os.startfile("ms-settings:privacy-location")
        except OSError:
            self.hub.bar.notify("Không mở được Cài đặt Vị trí")

    def recheck_if_needed(self):
        if self.consent == "allow" and not self.busy and (
            self._pending_os_recheck or self.state in ("denied_os", "error")
        ):
            self._pending_os_recheck = False
            self.refresh()

    def schedule_next(self, delay=None):
        if self.stopping or self.consent != "allow":
            return
        sec = seconds_until_next_scan() if delay is None else max(5.0, float(delay))
        self.timer.start(round(sec * 1000))

    def _scheduled_refresh(self):
        if self.consent == "allow":
            self.refresh()

    def refresh(self):
        if self.busy or self.stopping or self.consent != "allow":
            return
        key = self.key_provider()
        if not key:
            self.reading = None
            self.state = "error"
            self.error = "Đặt biến IQAIR_API_KEY bằng khóa IQAir cá nhân rồi mở lại Kenamic."
            self.updated.emit()
            return
        self.busy = True
        if self.reading is None:
            self.state = "loading"
        self.error = ""
        self.updated.emit()

        def worker():
            import asyncio
            try:
                status, lat, lon = asyncio.run(read_gps())
                if status == "denied":
                    out = ("denied", None)
                elif status != "ok":
                    out = ("error", lon or "Chưa lấy được vị trí GPS từ Windows.")
                else:
                    reading = fetch_iqair(lat, lon, key)
                    out = ("ok", reading)
            except Exception as err:
                out = ("error", str(err))
            if not self.stopping:
                self._done.emit(*out)

        threading.Thread(target=worker, daemon=True).start()

    def _finish(self, status, payload):
        self.busy = False
        if self.stopping or self.consent != "allow":
            return
        if status == "ok":
            self.reading = payload
            self.state = "ok"
            self.error = ""
            self._save_cache(payload)
            self.schedule_next()
            if payload.aqius >= ALERT_THRESHOLD and (monotonic() - self._last_alert) >= ALERT_COOLDOWN:
                self._last_alert = monotonic()
                self.alert_aqi.emit(payload)
        elif status == "denied":
            self.state = "denied_os"
            self.error = "Quyền Vị trí đang tắt trong Windows Settings."
            self.schedule_next()
        else:
            self.error = str(payload)
            if self.reading is None:
                self.state = "error"
                self.schedule_next(300)
            else:
                self.state = "ok"
                self.schedule_next()
        self.updated.emit()


class AirPage(Page):
    def __init__(self, panel):
        super().__init__(panel, 1)
        self.service = panel.hub.air
        self.action_btn = Action(self, (83, 224, 200, 42), "Mở Cài đặt Vị trí", self._action_clicked, 0xe707, "primary")
        self.action_btn.hide()
        self.refresh()

    def on_open(self):
        if self.service.consent == "ask":
            self.panel.consent_overlay.open()
        else:
            self.service.recheck_if_needed()
        self.refresh()

    def _action_clicked(self):
        if self.service.state == "denied_os":
            self.service.open_windows_settings()
        elif self.service.state == "denied_app":
            self.service.grant_consent()
        else:
            self.panel.consent_overlay.open()

    def refresh(self):
        st = self.service.state
        if self.service.reading is not None and st in ("ok", "loading"):
            self.action_btn.hide()
        elif st == "denied_os":
            self.action_btn.icon_id = 0xe713
            self.action_btn.setText("Mở Cài đặt Vị trí")
            self.action_btn.setAccessibleName("Mở Cài đặt Vị trí")
            self.action_btn.show()
        elif st == "denied_app":
            self.action_btn.icon_id = 0xe707
            self.action_btn.setText("Bật định vị GPS")
            self.action_btn.setAccessibleName("Bật định vị GPS")
            self.action_btn.show()
        elif st == "consent":
            ov = getattr(self.panel, "consent_overlay", None)
            if ov is not None and ov.isVisible():
                self.action_btn.hide()
            else:
                self.action_btn.icon_id = 0
                self.action_btn.setText("Cho phép")
                self.action_btn.setAccessibleName("Cho phép")
                self.action_btn.show()
        else:
            self.action_btn.hide()
        self.update()

    def paintEvent(self, event):
        p = painter(self)
        reading = self.service.reading
        if reading is not None:
            self._paint_reading(p, reading)
        else:
            self._paint_status(p)
        p.end()

    def _paint_reading(self, p, r):
        light = is_light(self)
        c_pal = pal(light)
        c_hex, aqi_lbl, tip = aqi_meta(r.aqius, light)
        # Hero Card (0..186)
        box(p, R(0, 0, 366, 186), 11, c_pal["card"], c_pal["card_border"])
        p.save()
        p.setClipPath(rounded(R(0, 0, 366, 186), 11))
        spot(p, 84, 76, 134, c_hex, (0.10 if light else 0.14) if r.aqius < ALERT_THRESHOLD else (0.14 if light else 0.20))
        p.restore()

        label(p, R(18, 20, 180, 16), "CHẤT LƯỢNG KHÔNG KHÍ", 10.5, 650, c_pal["soft"])
        label(p, R(18, 40, 82, 44), str(r.aqius), 38, 700, c_pal["ink"])
        f_b = font(11.5, 650)
        bw = math.ceil(QFontMetricsF(f_b).horizontalAdvance(aqi_lbl)) + 20
        bx = 78 if r.aqius < 100 else (100 if r.aqius < 1000 else 118)
        box(p, R(bx, 51, bw, 23), 11.5, color(c_hex, 0.14 if light else 0.18), color(c_hex, 0.45))
        p.setFont(f_b)
        p.setPen(QColor(c_hex))
        p.drawText(R(bx, 51, bw, 23), Qt.AlignCenter, aqi_lbl)
        sub = tip or ("Chỉ số chính: " + pollutant_name(r.mainus))
        label(p, R(18, 92, 198, 18), sub, 11.5, 500, color(c_hex, 0.90) if tip else c_pal["soft"])

        p.fillRect(R(226, 26, 1, 84), c_pal["divider"])

        draw_weather_icon(p, 258, 54, r.icon, 32, light=light)
        label(p, R(282, 37, 74, 34), f"{r.temp}°C", 26, 700, c_pal["ink"])
        label(p, R(240, 75, 114, 18), weather_desc(r.icon), 12, 550, c_pal["ink"], True)
        label(p, R(240, 93, 114, 16), f"{r.city} · {r.updated_at}", 11, 450, c_pal["soft"], True)

        bar_x, bar_y, bar_w, bar_h = 18, 140, 330, 7
        segs = (("#7be5ad", 50), ("#ffd86b", 50), ("#ffa45b", 50), ("#ff7675", 50), ("#c59bff", 100), ("#e57399", 50))
        total = 350.0
        cx = bar_x
        p.save()
        p.setClipPath(rounded(R(bar_x, bar_y, bar_w, bar_h), 3.5))
        for scol, span in segs:
            sw = bar_w * span / total
            p.fillRect(R(cx, bar_y, sw + 0.5, bar_h), color(scol, 0.85))
            cx += sw
        p.restore()
        pos_x = bar_x + bar_w * min(340, r.aqius) / total
        p.setPen(QPen(QColor("#ffffff" if light else "#141820"), 2.0))
        p.setBrush(QColor(c_pal["ink"]))
        p.drawEllipse(P(pos_x, bar_y + bar_h / 2), 6.0, 6.0)
        for txt, pct, align in (
            ("0", 0.0, Qt.AlignLeft),
            ("50", 50 / 350, Qt.AlignHCenter),
            ("100", 100 / 350, Qt.AlignHCenter),
            ("150", 150 / 350, Qt.AlignHCenter),
            ("200", 200 / 350, Qt.AlignHCenter),
            ("300+", 1.0, Qt.AlignRight),
        ):
            rx = bar_x if align == Qt.AlignLeft else (bar_x + bar_w - 34 if align == Qt.AlignRight else bar_x + bar_w * pct - 17)
            p.setFont(font(9.5, 500))
            p.setPen(color(c_pal["soft"], 0.82))
            p.drawText(R(rx, bar_y + 13, 34, 15), align | Qt.AlignVCenter, txt)

        # 3 metric mini-cards (198..278, h = 80) with seasonal-accent icons & large values
        accent = accent_for(self)
        metrics = (
            ("humidity", "Độ ẩm", str(r.humidity), "%", 23, 15, color(c_pal["ink"], 0.78)),
            ("wind", "Gió", f"{r.wind_kmh}", " km/h", 21, 12, color(c_pal["soft"], 0.90)),
            ("pressure", "Áp suất", str(r.pressure), " hPa", 21, 12, color(c_pal["soft"], 0.90)),
        )
        for i, (m_kind, m_lbl, m_num, m_unit, num_sz, unit_sz, unit_ink) in enumerate(metrics):
            mx = i * 125
            my = 198
            box(p, R(mx, my, 116, 80), 11, c_pal["card"], c_pal["card_border"])
            label(p, R(mx + 12, my + 14, 72, 18), m_lbl, 11.5, 500, c_pal["soft"])
            draw_metric_icon(p, m_kind, mx + 96, my + 22, accent)
            f_num = font(num_sz, 700)
            f_unit = font(unit_sz, 600 if m_kind == "humidity" else 550)
            if QFontMetricsF(f_num).horizontalAdvance(m_num) + QFontMetricsF(f_unit).horizontalAdvance(m_unit) > 94:
                f_num = font(num_sz - 2, 700)
            w_num = QFontMetricsF(f_num).horizontalAdvance(m_num)
            base_y = my + 58
            p.setFont(f_num)
            p.setPen(QColor(c_pal["ink"]))
            p.drawText(P(mx + 12, base_y), m_num)
            p.setFont(f_unit)
            p.setPen(QColor(unit_ink))
            p.drawText(P(mx + 12 + w_num, base_y), m_unit)

        # Sleek single-line GPS status bar (290..337, h = 47 — NO Refresh button, NO region picker)
        box(p, R(0, 290, 366, 47), 11, c_pal["card"], c_pal["card_border"])
        glyph(p, 0xe707, 22, 313.5, 14.5, "#0a807d" if light else "#81e5dd")
        label(p, R(38, 290, 146, 47), r.city, 12.5, 600, c_pal["ink"])
        nxt = next_scan_time().strftime("%H:%M")
        right_txt = f"{r.updated_at} · Kế tiếp {nxt} · IQAir"
        p.setFont(font(11.5, 450))
        p.setPen(color(c_pal["soft"], 0.88))
        p.drawText(R(174, 290, 178, 47), Qt.AlignVCenter | Qt.AlignRight, right_txt)

    def _paint_status(self, p):
        light = is_light(self)
        c_pal = pal(light)
        st = self.service.state
        box(p, R(0, 0, 366, 337), 11, c_pal["card"], c_pal["card_border"])
        accent = accent_for(self)
        teal = "#0a807d" if light else "#81e5dd"
        if st == "denied_os":
            spot(p, 183, 120, 92, c_pal["mic_off"], 0.14)
            glyph(p, 0xe707, 183, 108, 30, c_pal["mic_off"])
            label(p, R(24, 144, 318, 28), "Quyền Vị trí Windows đang tắt", 16, 650, c_pal["ink"], True)
            p.setFont(font(12.5, 450))
            p.setPen(color(c_pal["soft"], 0.92))
            p.drawText(R(34, 174, 298, 44), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       "Hãy bật quyền Vị trí (Location) cho ứng dụng để Kenamic tự lấy thời tiết & AQI.")
        elif st == "denied_app":
            spot(p, 183, 120, 92, accent, 0.12)
            glyph(p, 0xe707, 183, 108, 30, c_pal["soft"])
            label(p, R(24, 144, 318, 28), "Đã tắt định vị GPS", 16, 650, c_pal["ink"], True)
            p.setFont(font(12.5, 450))
            p.setPen(color(c_pal["soft"], 0.92))
            p.drawText(R(34, 174, 298, 44), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       "Kenamic không truy cập tọa độ của bạn. Bạn có thể bật lại bất cứ lúc nào.")
        elif st == "consent":
            spot(p, 183, 120, 92, teal, 0.14)
            glyph(p, 0xe707, 183, 108, 30, teal)
            label(p, R(24, 144, 318, 28), "Cần quyền truy cập định vị", 16, 650, c_pal["ink"], True)
            p.setFont(font(12.5, 450))
            p.setPen(color(c_pal["soft"], 0.92))
            p.drawText(R(34, 174, 298, 44), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       "Cho phép GPS để tự động cập nhật thời tiết & chất lượng không khí mỗi giờ lúc xx:05.")
        elif st == "loading":
            spot(p, 183, 148, 92, teal, 0.14)
            glyph(p, 0xe707, 183, 134, 30, teal)
            label(p, R(24, 172, 318, 28), "Đang lấy dữ liệu GPS & IQAir…", 15.5, 650, c_pal["ink"], True)
            label(p, R(24, 200, 318, 22), "Tự động cập nhật mỗi giờ lúc xx:05", 12.5, 450, c_pal["soft"], True)
        else:
            spot(p, 183, 146, 92, c_pal["mic_off"], 0.13)
            glyph(p, 0xe7ba, 183, 132, 30, c_pal["mic_off"])
            label(p, R(24, 170, 318, 28), "Chưa thể lấy dữ liệu không khí", 15.5, 650, c_pal["ink"], True)
            p.setFont(font(12.5, 450))
            p.setPen(color(c_pal["soft"], 0.92))
            p.drawText(R(34, 200, 298, 48), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       self.service.error or "Hệ thống sẽ tự động thử lại.")


class _GpsAllowButton(QPushButton):
    def __init__(self, parent, rect, text, clicked):
        super().__init__(text, parent)
        init(self, text)
        self.setGeometry(*rect)
        self.clicked.connect(clicked)

    def paintEvent(self, event):
        p = painter(self)
        c_pal = pal(is_light(self))
        w, h = self.width(), self.height()
        c = QColor(accent_for(self))
        if hover(self):
            c = c.lighter(106)
        if self.isDown():
            c = c.darker(118)
        box(p, R(0, 0, w, h), h / 2, c)
        label(p, R(10, 0, w - 20, h), self.text(), 13.5, 650, c_pal["primary_ink"], True)
        p.end()


class LocationConsentOverlay(QWidget):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.card_rect = R(24, 146, 350, 206)
        self.setGeometry(0, 0, 398, 489)
        self.hide()
        self.deny_btn = Action(self, (42, 294, 138, 38), "Không cho phép", self.deny, 0, "soft")
        self.allow_btn = _GpsAllowButton(self, (190, 294, 166, 38), "Cho phép", self.allow)

    def open(self):
        self.panel.air_page.action_btn.hide()
        self.show()
        self.raise_()
        self.allow_btn.setFocus()
        self.update()

    def hideEvent(self, e):
        super().hideEvent(e)
        if hasattr(self.panel, "air_page"):
            self.panel.air_page.refresh()

    def allow(self):
        self.hide()
        self.panel.hub.air.grant_consent()
        self.panel.air_page.refresh()

    def deny(self):
        self.hide()
        self.panel.hub.air.deny_consent()
        self.panel.air_page.refresh()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
            return
        super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self.card_rect.contains(e.position()):
            self.hide()
            return
        super().mousePressEvent(e)

    def paintEvent(self, event):
        p = painter(self)
        light = is_light(self)
        c_pal = pal(light)
        teal = "#0a807d" if light else "#81e5dd"
        outer = rounded(R(0.5, 0.5, 397, 488), 12)
        p.setClipPath(outer)
        p.fillRect(self.rect(), c_pal["overlay_scrim"])
        card = self.card_rect
        p.setPen(QPen(c_pal["border"], 1))
        p.setBrush(gradient(0, card.top(), 0, card.bottom(), c_pal["overlay_top"], c_pal["overlay_bot"]))
        p.drawRoundedRect(card, 14, 14)

        box(p, R(42, 164, 38, 38), 12, color(teal, 0.14))
        glyph(p, 0xe707, 61, 183, 18, teal)
        label(p, R(90, 163, 266, 22), "Cho phép truy cập định vị?", 15.5, 650, c_pal["ink"])
        label(p, R(90, 185, 266, 17), "Tự động lấy thời tiết & AQI theo GPS", 11.5, 450, c_pal["soft"])

        p.setFont(font(12, 450))
        p.setPen(color("#3c485b" if light else "#d8e1ef", 0.92))
        p.drawText(
            R(42, 216, 314, 62),
            Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
            "Kenamic dùng định vị GPS của Windows gửi tọa độ đến IQAir để tự động cập nhật thời tiết và AQI mỗi giờ lúc xx:05. Bạn có thể tắt định vị trong menu chuột phải.",
        )
        p.end()
