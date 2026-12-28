"""Offline, per-user installer. Run using the included interpreter."""
import sys, shutil, subprocess
import autorun
from pathlib import Path
from PySide6.QtWidgets import (QApplication,QDialog,QVBoxLayout,QLabel,QPushButton,QCheckBox,
                               QMessageBox,QHBoxLayout)
from PySide6.QtGui import QIcon,QPixmap,QPainter
from PySide6.QtCore import Qt,QSettings,QUrl
from PySide6.QtGui import QDesktopServices
from scenes import panorama,rounded,R
from uninstall import TARGET, make_shortcut, register, package_files, running, shortcut, special_folders
SRC=Path(__file__).resolve().parent

def install(dest,folders,history,startup,desktop,offline=False):
    if dest.exists() and not (dest/"island.py").is_file() and any(dest.iterdir()):
        raise OSError("Thư mục đích đang chứa dữ liệu khác. Hãy kiểm tra "+str(dest))
    dest.mkdir(parents=True,exist_ok=True)
    old_files=set()
    if (dest/"licenses/package-files.txt").is_file():
        try:
            old_files=set(package_files(dest))
        except (OSError,ValueError):
            old_files=set()
    new_files=set(package_files(SRC))
    for name in new_files:
        target=dest/name
        if target.resolve()!=target or target.is_symlink() or target.is_dir():
            raise OSError("Đường dẫn cài đặt không hợp lệ: "+str(target))
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(SRC/name,target)
    for rel in sorted(old_files-new_files):
        if rel in ("licenses/package-files.txt","licenses/.deps.sha256"):
            continue
        stale=dest/rel
        if stale.is_file() and not stale.is_symlink() and stale.resolve().is_relative_to(dest.resolve()):
            stale.unlink(missing_ok=True)
    cache=dest/"__pycache__"
    if cache.is_dir():
        shutil.rmtree(cache,ignore_errors=True)
    for entry in list(dest.iterdir()):
        if entry.is_dir() and entry.name.startswith(".update-"):
            shutil.rmtree(entry,ignore_errors=True)
    lyrics_dir=dest/"lyrics"
    if lyrics_dir.is_dir() and not any(lyrics_dir.iterdir()):
        lyrics_dir.rmdir()
    for sub in ("runtime",".deps","extension","licenses"):
        sub_dir=dest/sub
        if sub_dir.is_dir():
            for dp in sorted((p for p in sub_dir.rglob("*") if p.is_dir()),key=lambda p:len(p.parts),reverse=True):
                if not any(dp.iterdir()):
                    dp.rmdir()
    config=dest/"preferences.ini"
    if not config.exists():
        shutil.copyfile(dest/"defaults.ini",config)
    settings=QSettings(str(config),QSettings.IniFormat)
    settings.setValue("history",history)
    if offline:
        settings.setValue("checkUpdates",False)
        settings.setValue("location_consent","deny")
    settings.sync()
    if settings.status()!=QSettings.NoError:
        raise OSError("Không thể lưu tùy chỉnh.")
    main=dest/"Kenamic.lnk"
    make_shortcut(dest,main)
    for key,enabled in (("Programs",True),("Desktop",desktop)):
        folder=folders[key]
        path=folder/"Kenamic.lnk"
        if enabled:
            folder.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(main,path)
        elif path.is_file() and shortcut(path).GetWorkingDirectory().casefold()==str(dest).casefold():
            path.unlink()
    register(dest,folders["Programs"])
    autorun.configure(dest,startup,folders["Startup"]/"Kenamic.lnk")
    return main

class Setup(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Cài đặt Kenamic")
        self.setWindowIcon(QIcon(str(SRC/"Kenamic.ico")))
        self.setFixedWidth(440)
        self.setStyleSheet("""
            QDialog {background:#131a25;}
            QLabel,QCheckBox {color:#e8edf6;font:14px 'Segoe UI';}
            QLabel#head {font:700 23px 'Segoe UI';color:white;}
            QLabel#sub {font:13px 'Segoe UI';color:#c2cee1;}
            QPushButton {background:#29354a;border:0;color:white;font:600 14px 'Segoe UI';border-radius:12px;padding:11px 15px;}
            QPushButton#go {background:#a9d1ff;color:#142031;}
            QPushButton:hover {background:#426084;}
            QPushButton#go:hover {background:#cce4ff;}
            QCheckBox {spacing:9px;}
        """)
        layout=QVBoxLayout(self)
        layout.setSpacing(13)
        layout.setContentsMargins(24,20,24,22)
        def label(value,name=""):
            w=QLabel(value)
            w.setWordWrap(True)
            w.setObjectName(name)
            layout.addWidget(w)
            return w
        art=label("")
        image=QPixmap(784,200)
        image.fill(Qt.transparent)
        p=QPainter(image)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(2,2)
        p.setClipPath(rounded(R(0,0,392,100),17))
        p.scale(.9,.74)
        panorama(p,0)
        p.end()
        image.setDevicePixelRatio(2)
        art.setPixmap(image)
        brand=QLabel("Kenamic",art)
        brand.setGeometry(200,20,170,36)
        brand.setStyleSheet("font:700 26px 'Segoe UI';color:white;")
        sub=QLabel("Sắc màu Việt Nam",art)
        sub.setGeometry(201,53,180,24)
        self.head=label("Cài đặt cho tài khoản này","head")
        self.note=label("Windows 11 x64  ·  Không cần cài thêm Python","sub")
        def option(text,checked):
            box=QCheckBox(text)
            box.setChecked(checked)
            layout.addWidget(box)
            return box
        start_enabled=not (TARGET/"island.py").is_file() or autorun.enabled(TARGET)
        self.startup=option("Mở Kenamic cùng Windows",start_enabled)
        self.desktop=option("Đặt lối tắt trên màn hình nền",True)
        pref=TARGET/"preferences.ini"
        settings=QSettings(str(pref if pref.exists() else SRC/"defaults.ini"),QSettings.IniFormat)
        self.history=option("Bật lịch sử Clipboard trong RAM",settings.value("history",False,type=bool))
        self.info=label("Lưu tối đa 20 bản sao mới trong 30 phút trên máy này. Bỏ chọn nếu bạn thường sao chép thông tin nhạy cảm.","sub")
        self.offline=option("Tắt kiểm tra cập nhật nền và định vị IQAir",False)
        self.privacy=QPushButton("Xem chính sách quyền riêng tư")
        self.privacy.clicked.connect(self.show_privacy)
        layout.addWidget(self.privacy)
        self.installpath=label(str(TARGET),"sub")
        buttons=QHBoxLayout()
        self.cancel=QPushButton("Hủy")
        self.go=QPushButton("Cài đặt và mở")
        self.go.setObjectName("go")
        self.cancel.clicked.connect(self.reject)
        self.go.clicked.connect(self.run)
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.go,1)
        layout.addLayout(buttons)
        self.finished_install=False

    def show_privacy(self):
        from PySide6.QtWidgets import QTextBrowser
        dialog=QDialog(self)
        dialog.setWindowTitle("Quyền riêng tư của Kenamic")
        view=QTextBrowser(dialog)
        view.setOpenExternalLinks(True)
        view.setMarkdown((SRC/"licenses/PRIVACY.md").read_text(encoding="utf-8-sig"))
        QVBoxLayout(dialog).addWidget(view)
        dialog.resize(540,460)
        dialog.exec()

    def run(self):
        if self.finished_install:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(TARGET/"extension")))
            return
        if running():
            QMessageBox.information(self,"Kenamic","Kenamic đang chạy. Bấm chuột phải vào Island, chọn Thoát Kenamic rồi cài lại.")
            return
        self.go.setEnabled(False)
        self.go.setText("Đang cài…")
        QApplication.processEvents()
        try:
            folders=special_folders()
            install(TARGET,folders,self.history.isChecked(),self.startup.isChecked(),self.desktop.isChecked(),self.offline.isChecked())
            launch=subprocess.Popen([str(TARGET/"runtime/pythonw.exe"),"-B",str(TARGET/"island.py")],cwd=TARGET)
            try:
                launch.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                pass
            if launch.poll() is not None:
                raise RuntimeError("Ứng dụng chưa mở được. Kiểm tra Kenamic.log trong thư mục cài.")
        except Exception as exc:
            QMessageBox.warning(self,"Cài đặt chưa hoàn tất",str(exc))
            self.go.setEnabled(True)
            self.go.setText("Thử lại")
            return
        self.finished_install=True
        for field in (self.startup,self.desktop,self.history,self.offline,self.privacy):
            field.hide()
        self.head.setText("Đã cài Kenamic")
        self.note.setText("Mở Kenamic từ Start. Khi cần gỡ, thoát ứng dụng rồi tìm “Gỡ cài đặt Kenamic” trong Start.")
        self.info.setText("Để hiện phụ đề, mở chrome://extensions trong Cốc Cốc hoặc Chrome. Bật chế độ nhà phát triển, chọn Tải tiện ích đã giải nén và chọn thư mục extension bên dưới. Sau đó tải lại các tab nhạc.")
        self.installpath.setText(str(TARGET/"extension"))
        self.installpath.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.cancel.setText("Đóng")
        self.go.setText("Mở thư mục tiện ích")
        self.go.setEnabled(True)
        self.adjustSize()

if __name__=="__main__":
    app=QApplication(sys.argv)
    win=Setup()
    win.show()
    app.exec()
