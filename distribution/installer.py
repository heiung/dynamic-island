"""Offline, per-user installer. Run using the included interpreter."""
import os, sys, shutil, subprocess, ctypes
from pathlib import Path
from PySide6.QtWidgets import (QApplication,QDialog,QVBoxLayout,QLabel,QPushButton,QCheckBox,
                               QMessageBox,QHBoxLayout)
from PySide6.QtGui import QIcon,QPixmap,QPainter
from PySide6.QtCore import Qt,QSettings,QUrl
from PySide6.QtGui import QDesktopServices
import comtypes.client as cc
from comtypes.shelllink import ShellLink,IShellLinkW
from comtypes.persist import IPersistFile
from scenes import panorama,rounded,R
SRC=Path(__file__).resolve().parent
TARGET=Path(os.environ["LOCALAPPDATA"])/"Programs"/"Kenamic"

def shortcut(path=None):
    link=cc.CreateObject(ShellLink,interface=IShellLinkW)
    if path:
        link.QueryInterface(IPersistFile).Load(str(path),0)
    return link

def make_shortcut(dest,path):
    lnk=shortcut()
    lnk.SetPath(str(dest/"runtime/pythonw.exe"))
    lnk.SetArguments(f'-B "{dest / "island.py"}"')
    lnk.SetWorkingDirectory(str(dest))
    lnk.SetIconLocation(str(dest/"Kenamic.ico"),0)
    lnk.SetDescription("Kenamic")
    lnk.QueryInterface(IPersistFile).Save(str(path),True)

def install(dest,folders,history,startup,desktop,offline=False):
    if dest.exists() and not (dest/"island.py").is_file() and any(dest.iterdir()):
        raise OSError("Thư mục đích đang chứa dữ liệu khác. Hãy kiểm tra "+str(dest))
    dest.mkdir(parents=True,exist_ok=True)
    for sub in ("runtime",".deps","extension","licenses"):
        shutil.copytree(SRC/sub,dest/sub,dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for path in SRC.iterdir():
        if path.is_file() and path.name not in ("installer.py","verify.py","preferences.ini",".iqair_key","air_secret.py","air_cache.json"):
            shutil.copy2(path,dest/path.name)
    (dest/"lyrics").mkdir(exist_ok=True)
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
    for key,enabled in (("Programs",True),("Startup",startup),("Desktop",desktop)):
        folder=folders[key]
        path=folder/"Kenamic.lnk"
        if enabled:
            folder.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(main,path)
        elif path.is_file() and shortcut(path).GetWorkingDirectory().casefold()==str(dest).casefold():
            path.unlink()
    return main

def running():
    k=ctypes.windll.kernel32
    k.OpenMutexW.restype=ctypes.c_void_p
    for name in ("Local\\KenamicIslandPlayer_V1","Local\\HeiuNGIslandPlayer_V1"):
        handle=k.OpenMutexW(0x100000,False,name)
        if handle:
            k.CloseHandle(ctypes.c_void_p(handle))
            return True
    return False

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
        sub=QLabel("Bốn mùa Hà Nội",art)
        sub.setGeometry(201,53,180,24)
        self.head=label("Cài đặt cho tài khoản này","head")
        self.note=label("Windows 11 x64  ·  Đã kèm môi trường chạy ngoại tuyến","sub")
        def option(text,checked):
            box=QCheckBox(text)
            box.setChecked(checked)
            layout.addWidget(box)
            return box
        self.startup=option("Mở Kenamic cùng Windows",True)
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
            shell=cc.CreateObject("WScript.Shell",dynamic=True)
            folders={k:Path(shell.SpecialFolders.Item(k)) for k in ("Startup","Desktop","Programs")}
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
        self.note.setText("Nếu có ô thời tiết, hãy tắt Widgets trong cài đặt thanh tác vụ. Đặt các biểu tượng ở giữa để chừa chỗ bên trái.")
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
