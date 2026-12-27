# Phát hành Kenamic cho Windows 11 x64

## Chuẩn bị

1. Đồng bộ phiên bản trong `update_core.py`, `distribution/Kenamic.iss` và `distribution/Kenamic.cs`. Phiên bản công khai có ba số. Mọi trường phiên bản tệp và sản phẩm Windows dùng bốn số, thêm 0 ở cuối.
2. Nếu thay thư viện, cập nhật cả `requirements.txt` và SHA-256 của từng wheel Windows x64 cho Python 3.14 trong `distribution/windows.lock`. Rà soát nguồn tải, giấy phép và thay đổi workflow. Không đưa khóa IQAir vào kho mã, gói cài hoặc GitHub Actions.
3. Kiểm tra [Kenamic Windows](https://github.com/heiung/dynamic-island/actions/workflows/windows.yml) trên main. GitHub tạo ZIP, chạy kiểm thử, biên dịch EXE và thử cài lại trong máy Windows tạm. Kiểm thử thiết bị thật chạy riêng ở máy cá nhân bằng `python distribution/test_archive.py`.
4. Đẩy tag `vX.Y.Z` tại commit đã kiểm tra. Nếu chưa bật SignPath, gói đầu ra `kenamic-windows-N` chỉ chứa hai bản ZIP giống nhau cho Kenamic và HeiuNG. Không công bố các tệp trung gian.

## Kết nối SignPath Foundation

Đăng ký tại https://signpath.org/apply và tuân thủ [điều kiện](https://signpath.org/terms). Tất cả thành viên phải dùng xác thực đa yếu tố. Sau khi được chấp thuận, liên kết dự án với GitHub.com trong Trusted Build Systems và giới hạn trong kho heiung/dynamic-island. Chỉ cho phép yêu cầu từ workflow Windows với tag phát hành đã kiểm tra. Chỉ định người phê duyệt theo [Code signing policy](../CODE_SIGNING.md).

- Khai báo hai Artifact Configuration có slug `launcher` và `setup` theo [launcher.xml](signpath/launcher.xml) và [setup.xml](signpath/setup.xml). Cả hai nhận cùng tham số version, tên sản phẩm Kenamic và chỉ ký đúng một EXE.
- Trong Settings → Secrets and variables → Actions, thêm secret `SIGNPATH_API_TOKEN` của tài khoản chỉ có quyền gửi yêu cầu. Thêm các biến `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`, `SIGNPATH_POLICY_SLUG` theo cấu hình đã duyệt. Chỉ đặt `SIGNPATH_ENABLED=true` khi quy trình đã sẵn sàng.
- Mỗi tag mới tự gửi yêu cầu khi đã bật ký. Với tag có sẵn, chọn Run workflow, chọn tag và bật sign. Kiểm tra commit và phê duyệt từng tệp trong SignPath trong vòng một giờ cho mỗi yêu cầu. Nếu ký hoặc xác thực thất bại, workflow dừng. Không dùng lại tag đã công bố để thay đổi nội dung.
- Kiểm tra chữ ký, dấu thời gian và trạng thái Windows trên máy bật Smart App Control. Thử riêng bốn tổ hợp chạy ứng dụng và tạo lối tắt Desktop, cài lại khi bật hoặc tắt Clipboard, rồi gỡ trong môi trường thử nghiệm.

## Ký bản cập nhật trên máy phát hành

Kiểm tra commit, nguồn và nhật ký của lần chạy theo tag. Tải riêng gói `kenamic-windows-N` vào thư mục trống rồi đối chiếu SHA-256 với nhật ký. Chép các tệp đã kiểm tra vào `dist` của đúng commit. Với bản chỉ có ZIP, chạy PowerShell như sau.

```powershell
python distribution/test_archive.py
.\distribution\sign.ps1 -ZipOnly -Notes "Nội dung thay đổi"
python tests/updates.py --signed --zip-only
```

Với bản có EXE tin cậy, bỏ cả `-ZipOnly` và `--zip-only`. Khóa ECDSA P-256 `HeiuNG.Release.v1` nằm trong kho CNG trên máy phát hành và không xuất được. Không chuyển khóa này lên GitHub. Cần phát hành bản chuyển tiếp có khóa công khai mới trước khi đổi máy.

Tạo bản nháp GitHub Release tại đúng tag. Đính kèm `Kenamic-Windows11-x64.zip`, `HeiuNG-Windows11-x64.zip`, `update.json` và chỉ thêm `Kenamic-Setup.exe` nếu đã ký, kiểm tra và đưa mã băm vào manifest. Ghi rõ trạng thái ký và liên kết Code signing policy, quyền riêng tư. Đối chiếu SHA-256 trên GitHub trước khi công bố. Xác minh lại bằng `python -c "import update_core as c; print(c.latest()[0]['version'])"` và kiểm tra nâng cấp từ bản cũ.

Riêng v1.4.0 có thêm bộ cài tự ký cho người tải thủ công. Đóng gói bằng `distribution/build-exe.ps1` từ ZIP đã kiểm tra. Kiểm tra chứng chỉ và dấu thời gian của cả hai EXE. Ghi mã SHA-256 của bộ cài, commit đóng gói và cảnh báo Smart App Control trong ghi chú phát hành. Vẫn dùng `-ZipOnly` và `--zip-only` vì trình cập nhật chỉ nhận ZIP.

Trình tự cập nhật giữ tùy chỉnh, không thay lối tắt cũ, Kenamic.exe hoặc trình gỡ cài đặt. Muốn thay các thành phần này cần chạy lại bộ cài tương ứng. Khi thử cục bộ, `build-exe.ps1` có thể tự ký. Với chứng chỉ CA riêng, đặt `KENAMIC_CODESIGN_THUMBPRINT` và dùng `-RequireTrusted`.
