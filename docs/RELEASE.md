# Phát hành Kenamic cho Windows 11 x64

## Chuẩn bị mã nguồn

1. Đặt `VERSION` dạng X.Y.Z trong `update_core.py`. Giữ nguyên tên gói và thư mục `Kenamic/` để trình cập nhật cũ đọc được.
2. Dùng Python 3.14.7 x64. Khi thay thư viện, đồng bộ phiên bản trong `requirements.txt`, mã SHA-256 của wheel trong `distribution/windows.lock` và thông báo giấy phép trong `distribution/build.py`. Cài vào thư mục `.deps` sạch bằng lệnh dưới.
3. Từ thư mục gốc, chạy kiểm thử cục bộ. Phép thử đăng nhập tạo tác vụ tạm cho tài khoản hiện tại, chạy chương trình thử và gỡ tác vụ khi kết thúc. Phép thử độ sáng tạm đổi hai điểm phần trăm rồi khôi phục.

```powershell
python -m pip install --only-binary=:all: --require-hashes --no-deps --target .deps -r distribution/windows.lock
python -m py_compile (Get-ChildItem -File *.py,distribution/*.py,tests/*.py).FullName
node tests/captions.cjs
foreach ($test in 'logon','startup','visibility','updates','idle_card','panel','hub_test','features','air_test','http_test') {
    python "tests/$test.py"
    if ($LASTEXITCODE) { throw $test }
}
python tests/windows_live.py --brightness
python distribution/build.py
python distribution/test_archive.py
```

Kiểm tra tệp tạm, khóa cá nhân, nhật ký, cấu hình máy và dữ liệu người dùng trước khi đẩy mã lên main. Tạo tag `vX.Y.Z` trên commit đã kiểm tra và đẩy tag đó. Không di chuyển tag đã công bố.

## Đối chiếu và ký

Chờ [Kenamic Windows](https://github.com/heiung/dynamic-island/actions/workflows/windows.yml) chạy thành công trên tag. Kiểm tra commit, nguồn tải thư viện và nhật ký. Tải artifact `kenamic-windows-N` của lần chạy trên tag vào thư mục trống. Đối chiếu SHA-256 với dòng `Archive verified.` rồi chép tệp ZIP vào `dist` của đúng commit.

```powershell
python distribution/test_archive.py
.\distribution\sign.ps1 -ZipOnly -Notes "Nội dung thay đổi"
python tests/updates.py --signed --zip-only
Get-FileHash -LiteralPath dist/Kenamic-Windows11-x64.zip,dist/update.json
```

Khóa ECDSA P-256 `HeiuNG.Release.v1` nằm trong Windows CNG trên máy phát hành và không xuất được. Không đưa khóa lên GitHub. Cần phát hành bản chuyển tiếp có khóa công khai mới trước khi đổi máy.

## Công bố

Tạo bản nháp tại đúng tag. Chỉ đính kèm `Kenamic-Windows11-x64.zip` và `update.json`. Ghi các thay đổi, hướng dẫn cài đặt và SHA-256. Đối chiếu mã băm từng tệp trên GitHub, sau đó công bố bản ổn định và chọn Latest. Kiểm tra lại từ đường dẫn công khai.

```powershell
python -c "import update_core as c; print(c.latest()[0])"
```

Xác minh tải ZIP, nâng cấp từ bản trước, giữ cài đặt và lời cá nhân. Thử cài mới, cài lại và gỡ trên thư mục thử. Xem [cơ chế xác minh](../CODE_SIGNING.md).
