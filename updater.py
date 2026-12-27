"""Qt controller for the signed, per-user release channel."""
import shutil
import sys
import threading
import logging
from datetime import datetime
from PySide6.QtCore import QObject, QTimer, Signal, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QPlainTextEdit
import update_core as core
from panel_ui import Page, Toggle, Action, WHITE, SOFT, ACCENTS, painter, glyph, box, is_light, accent_for, pal
from scenes import R, label, color, spot


class Updates(QObject):
    result = Signal(str, object)
    progress = Signal(int)
    changed = Signal()

    def __init__(self, hub):
        super().__init__(hub)
        self.hub = hub
        self.phase = "idle"
        self.info = self.raw = None
        self.percent = 0
        self.error = ""
        self.checked = ""
        self.background = False
        self.announced = None
        self.result.connect(self.finish)
        self.progress.connect(self.advance)
        self.schedule = QTimer(self)
        self.schedule.setInterval(6*3600*1000)
        self.schedule.timeout.connect(self.automatic)

    @property
    def prefs(self):
        return self.hub.bar.settings

    def start(self):
        args = sys.argv[1:]
        if len(args) == 3 and args[0] == "--update-result" and core.installed():
            job = core.job_path(args[1])
            if (job/"ready").is_file() and (job/"update.json").is_file():
                def confirm():
                    if args[2] == core.VERSION:
                        (job/"started").touch()
                        # Older ZIP updaters only replace program files. Create the new
                        # uninstall shortcut once, without loading COM in the main app.
                        if (core.ROOT == core.TARGET and (core.ROOT/"Kenamic.lnk").is_file()
                                and not (core.ROOT/"Gỡ cài đặt Kenamic.lnk").exists()
                                and not any(core.ROOT.glob("unins*.exe"))):
                            import subprocess
                            try:
                                subprocess.Popen([core.ROOT/"runtime/pythonw.exe", "-B",
                                                  core.ROOT/"uninstall.py", "--register"], cwd=core.ROOT)
                            except OSError:
                                logging.exception("Could not register uninstall shortcut")
                        self.notice("Đã cập nhật " + self.hub.bar.brand, "Phiên bản " + core.VERSION)
                    elif args[2] == "rollback":
                        self.notice("Đã khôi phục bản cũ", "Không thể mở bản cập nhật")
                        self.prefs.setValue("autoInstall", False)
                    else:
                        return
                    QTimer.singleShot(10000, lambda: threading.Thread(
                        target=shutil.rmtree, args=(job,), kwargs={"ignore_errors": True}, daemon=True).start())
                QTimer.singleShot(2500, confirm)
        self.schedule.start()
        QTimer.singleShot(12000, self.automatic)

    def notice(self, title, detail):
        self.hub.alert("update", title, detail, lambda: self.hub.show(4))

    def automatic(self):
        if self.prefs.value("checkUpdates", True, type=bool):
            self.check(True)

    def check(self, background=False):
        if self.phase in ("checking", "downloading", "installing"):
            return
        self.phase = "checking"
        self.background = background
        self.changed.emit()
        self.work(core.background_latest if background else core.latest, "checked")

    def work(self, fn, kind):
        def run():
            try:
                result = fn()
            except (ValueError, KeyError, TypeError):
                self.result.emit("failed", "Gói cập nhật không hợp lệ. Đã dừng cài đặt.")
            except Exception as err:
                from urllib.error import HTTPError, URLError
                if isinstance(err, HTTPError):
                    self.result.emit("failed", f"GitHub trả về lỗi HTTP {err.code}. Hãy thử lại hoặc tải từ trang phát hành.")
                elif isinstance(err, (URLError, TimeoutError, ConnectionError)):
                    self.result.emit("failed", "Không kết nối được GitHub. Hãy thử lại sau.")
                else:
                    logging.exception("Update error")
                    self.result.emit("failed", "Không thể cập nhật. Kiểm tra ổ đĩa và thử lại.")
            else:
                self.result.emit(kind, result)
        threading.Thread(target=run, daemon=True).start()

    def click(self):
        if self.phase != "available":
            self.check()
        elif not core.installed():
            QDesktopServices.openUrl(QUrl(core.RELEASES+"/tag/v"+self.info["version"]))
        else:
            self.install()

    def install(self):
        if self.phase != "available" or not core.installed():
            return
        self.prefs.sync()
        self.phase = "downloading"
        self.percent = 0
        self.changed.emit()
        self.notice("Đang tải " + self.hub.bar.brand, "0%")
        self.work(lambda: core.prepare(self.raw, self.progress.emit), "restart")

    def advance(self, n):
        if n == self.percent:
            return
        self.percent = n
        self.changed.emit()
        if self.hub.event and self.hub.event[0] == "update":
            self.hub.until = float("inf")
            self.hub.bar.update()

    def finish(self, kind, result):
        if self.phase == "downloading":
            queue = self.hub.queue
            for event in list(queue):
                if event[0] == "update":
                    queue.remove(event)
        if self.hub.event and self.hub.event[0] == "update" and self.phase == "downloading":
            self.hub.dismiss()
        if kind == "restart":
            self.phase = "installing"
            self.prefs.sync()
            self.changed.emit()
            QApplication.quit()
            return
        if kind == "failed":
            if self.phase == "downloading":
                self.notice("Cập nhật chưa thành công", "Bản hiện tại vẫn được giữ lại")
            self.phase, self.error = "error", result
        else:
            self.info, self.raw = result
            self.checked = datetime.now().strftime("%H:%M · %d/%m/%Y")
            new = self.info["version"]
            if core.version(new) <= core.version(core.VERSION):
                self.phase = "current"
            else:
                self.phase = "available"
                if (self.background and self.prefs.value("checkUpdates", True, type=bool)
                        and self.prefs.value("autoInstall", False, type=bool) and core.installed()
                        and not self.hub.focus.active() and not self.hub.bar.sleep.remaining()
                        and not self.hub.bar.track.playing and not self.hub.history.items):
                    self.install()
                    return
                if self.background and new != self.announced:
                    self.notice(self.hub.bar.brand + " " + new + " đã có", "Bấm để xem bản cập nhật")
                    self.announced = new
        self.changed.emit()


class UpdatePage(Page):
    def __init__(self, panel):
        super().__init__(panel, 4)
        self.u = panel.hub.updates
        self.notes = QPlainTextEdit(self)
        self.notes.setReadOnly(True)
        self.notes.setGeometry(17, 61, 336, 107)
        self.refresh_theme()
        self.action = Action(self, (16, 179, 283, 41), "Kiểm tra cập nhật", self.u.click, 0xe72c, "primary")
        self.link = Action(self, (309, 179, 41, 41), "Xem trên GitHub",
                           lambda: QDesktopServices.openUrl(QUrl(core.RELEASES)), 0xe8a7, "circle")
        self.auto = Toggle(self, 240, "Tự kiểm tra phiên bản mới",
                           self.u.prefs.value("checkUpdates", True, type=bool), self.check_toggle, 0xe895)
        self.silent = Toggle(self, 288, "Tự cài khi rảnh",
                             self.u.prefs.value("autoInstall", False, type=bool), self.install_toggle, 0xe896)
        self.silent.setToolTip("Tải, cài và khởi động lại khi không phát nhạc, chạy hẹn giờ hay có lịch sử sao chép.")
        self.auto.setToolTip("Kiểm tra sau khi mở ứng dụng và mỗi 6 giờ.")
        self.u.changed.connect(self.refresh)
        self.refresh()

    def refresh_theme(self):
        if is_light(self):
            self.notes.setStyleSheet("""QPlainTextEdit {background:transparent;color:#3c485b;
                border:0;font:13px 'Segoe UI';padding:0;}
                QScrollBar:vertical {background:transparent;width:5px;}
                QScrollBar::handle:vertical {background:#a8b2c2;border-radius:2px;}
                QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}""")
        else:
            self.notes.setStyleSheet("""QPlainTextEdit {background:transparent;color:#c6d1e5;
                border:0;font:13px 'Segoe UI';padding:0;}
                QScrollBar:vertical {background:transparent;width:5px;}
                QScrollBar::handle:vertical {background:#53637a;border-radius:2px;}
                QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}""")
        self.update()

    def check_toggle(self, enabled):
        self.u.prefs.setValue("checkUpdates", enabled)
        if not enabled:
            self.silent.setChecked(False)
        self.refresh()

    def install_toggle(self, enabled):
        self.u.prefs.setValue("autoInstall", enabled)
        self.u.prefs.sync()

    def refresh(self):
        u = self.u
        self.silent.setEnabled(self.auto.isChecked() and core.installed())
        phase = u.phase
        self.head = {"idle":"Phiên bản đang dùng", "checking":"Đang kiểm tra…",
                     "current":"Bạn đang dùng bản mới nhất", "available":"Có phiên bản mới",
                     "downloading":"Đang tải bản cập nhật", "installing":"Đang khởi động lại",
                     "error":"Chưa thể cập nhật"}[phase]
        self.sub = self.u.hub.bar.brand + " " + core.VERSION + "  ·  Windows 11 x64"
        text = "Kiểm tra bản phát hành chính thức trên GitHub. Bạn có thể xem thay đổi trước khi cài."
        button, icon = "Kiểm tra cập nhật", 0xe72c
        if phase in ("available", "downloading", "installing", "current"):
            text = u.info["notes"]
            if phase == "current":
                self.sub = "v" + core.VERSION + "  ·  " + u.checked
                button = "Kiểm tra lại"
            else:
                v = u.info["version"]
                self.sub = f'v{core.VERSION}  →  v{v}   ·   {u.info["size"]/1e6:.1f} MB'
                button, icon = ("Cập nhật và mở lại" if core.installed() else "Xem bản phát hành"), 0xe896
                self.action.setToolTip("Giữ cài đặt, mục yêu thích và lời bài hát. Phiên hẹn giờ và clipboard tạm sẽ kết thúc.")
        if phase == "error":
            text, button = u.error, "Thử lại"
        if phase == "checking":
            button = "Đang kết nối GitHub…"
        if phase in ("downloading", "installing"):
            button = f"Đang tải  ·  {u.percent}%" if u.percent < 100 else "Đang xác minh…"
        if text != self.notes.toPlainText():
            self.notes.setPlainText(text)
        self.action.setEnabled(phase not in ("checking", "downloading", "installing"))
        self.action.icon_id = icon
        self.action.setText(button)
        self.action.setAccessibleName(button)
        self.update()

    def paintEvent(self, event):
        p = painter(self)
        light = is_light(self)
        c_pal = pal(light)
        accent = accent_for(self)
        box(p, R(0,0,366,234), 11, c_pal["card"], c_pal["card_border"])
        box(p, R(0,240,366,96), 11, c_pal["card"], c_pal["card_border"])
        p.fillRect(R(46,287,305,1), c_pal["divider"])
        spot(p,35,32,60,accent,.12)
        box(p,R(16,13,38,38),13,color(accent,.14))
        glyph(p, {"error":0xe7ba, "current":0xe73e, "available":0xe896}.get(self.u.phase,0xe895),
              35,32,20,accent)
        label(p,R(66,9,295,24),self.head,16,650,c_pal["ink"])
        label(p,R(66,32,290,21),self.sub,12,500,c_pal["soft"])
        if self.u.phase == "downloading":
            box(p, R(18,169,330,3),1.5,color("#0f172a",.12) if light else color(WHITE,.15))
            box(p, R(18,169,3.3*self.u.percent,3),1.5,accent)
        p.end()
