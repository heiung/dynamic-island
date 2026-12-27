# Phát hành Kenamic cho Windows 11 x64

Ứng dụng đọc `update.json` từ bản GitHub Release mới nhất của `heiung/dynamic-island`. Một commit hoặc tệp EXE riêng lẻ chưa đủ để các máy nhận cập nhật.

1. Tăng cùng một số phiên bản trong `update_core.py`, `distribution/Kenamic.iss` và `distribution/Kenamic.cs`. Dùng ba số cho phiên bản công khai và thêm số 0 ở cuối cho thông tin tệp Windows.
2. Kiểm tra mã nguồn và commit. Từ thư mục dự án, chạy các lệnh sau bằng PowerShell trên tài khoản Windows giữ khóa ký phát hành.

```powershell
python distribution/build.py
.\distribution\build-exe.ps1
python distribution/test_archive.py
.\distribution\sign.ps1 -Notes "Ghi chú thay đổi ngắn cho người dùng"
python tests/updates.py --signed
```

3. Đẩy commit lên GitHub. Tạo bản nháp Release với tag `vX.Y.Z` trỏ đúng commit. Đính kèm ba tệp trong `dist` với nguyên tên `Kenamic-Setup.exe`, `Kenamic-Windows11-x64.zip`, `update.json`. Kiểm tra SHA-256 trên GitHub so với `Get-FileHash` trên máy và công bố dưới dạng bản ổn định mới nhất.
4. Kiểm tra lại bằng `python -c "import update_core as c; print(c.latest()[0]['version'])"` và thử nâng cấp trên một máy cài bản trước.

Khóa ký ECDSA P-256 có tên `HeiuNG.Release.v1` nằm trong kho CNG của người phát hành. Chỉ khóa công khai nằm trong mã nguồn. Khóa riêng không xuất được. Trước khi chuyển máy hay cài lại Windows, hãy phát hành bản chuyển tiếp được ký bằng khóa cũ và chứa khóa công khai kế tiếp. Nếu mất khóa, phải phân phối lại bộ cài tin cậy để thiết lập khóa mới. Chữ ký của gói cập nhật độc lập với chữ ký Authenticode của EXE.

Trình cập nhật thay mã ứng dụng, môi trường chạy và tiện ích trong thư mục cài đặt. Tệp khởi chạy Kenamic.exe và trình gỡ cài đặt do Inno Setup quản lý. Nếu thay đổi các thành phần này, cần phát hành hướng dẫn chạy lại bộ cài.
