# Xác minh bản cập nhật Kenamic

Từ v1.4.2, Kenamic phát hành một gói cài đặt ZIP cho Windows 11 x64. [Trang phát hành](https://github.com/heiung/dynamic-island/releases/latest) có hai tệp do dự án tải lên.

- **Kenamic-Windows11-x64.zip** chứa ứng dụng, bộ cài và môi trường chạy ngoại tuyến. Người cài thủ công chỉ cần tải tệp này.
- **update.json** chứa thông tin bản phát hành và chữ ký ECDSA P-256. Ứng dụng tự tải tệp này khi kiểm tra cập nhật.

Trình cập nhật dùng khóa công khai trong [update_core.py](update_core.py) để xác minh chữ ký trên dữ liệu phát hành, kiểm tra tên dự án, phiên bản, kích thước và SHA-256 của ZIP trước khi giải nén. Khóa ký riêng được lưu trong Windows CNG trên máy phát hành. GitHub Actions chỉ tạo và kiểm thử ZIP.

Chữ ký này xác thực thông tin cập nhật của Kenamic. Nó không chứng nhận từng tệp trong ZIP bằng Windows Authenticode. Các tệp Python và Qt được sao chép nguyên bản. Nếu Windows báo chặn, hãy giữ nguyên cài đặt bảo vệ.

Để kiểm tra thủ công, chạy lệnh sau trong thư mục chứa ZIP và so sánh kết quả với SHA-256 trong ghi chú của đúng phiên bản.

```powershell
Get-FileHash -LiteralPath .\Kenamic-Windows11-x64.zip -Algorithm SHA256
```

[Quy trình phát hành](docs/RELEASE.md) · [Quyền riêng tư](PRIVACY.md)
