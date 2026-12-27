@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
title Cài đặt Kenamic
pushd "%~dp0" || goto :extract
if not exist "Kenamic\runtime\python.exe" goto :missing
if not exist "Kenamic\installer.py" goto :missing
if not exist "Kenamic\.deps\PySide6\QtWidgets.pyd" goto :missing
"Kenamic\runtime\python.exe" -B "Kenamic\installer.py"
if errorlevel 1 goto :failed
popd
exit /b 0

:missing
popd
:extract
echo Chưa tìm thấy đủ tệp để cài Kenamic.
echo 1. Đóng cửa sổ xem trước ZIP.
echo 2. Bấm chuột phải vào Kenamic-Windows11-x64.zip và chọn Extract All / Giải nén tất cả.
echo 3. Mở thư mục vừa giải nén và bấm đúp Cai-dat-Kenamic.cmd.
pause
exit /b 1

:failed
popd
echo Không mở được trình cài đặt. Hãy giải nén lại toàn bộ ZIP vào thư mục mới.
echo Nếu Windows chặn tệp, hãy kiểm tra thông báo trong Windows Security.
pause
exit /b 1
