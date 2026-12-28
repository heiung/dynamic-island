# Kenamic

Kenamic là thanh điều khiển nổi trên Taskbar Windows 11 x64. Bạn có thể điều khiển nhạc và video, theo dõi phụ đề và mở nhanh các tiện ích ngay trên 18 nền động về Việt Nam.

**[Tải Kenamic cho Windows 11 x64](https://github.com/heiung/dynamic-island/releases/latest/download/Kenamic-Windows11-x64.zip)** · [Ghi chú phát hành](https://github.com/heiung/dynamic-island/releases/latest) · [Các phiên bản](https://github.com/heiung/dynamic-island/releases)

![18 nền động Việt Nam](assets/vietnam.png)

## Cài nhanh bằng PowerShell (khuyên dùng trên Windows 11 bật Smart App Control)

Mở PowerShell, dán lệnh dưới rồi nhấn **Enter**:

```powershell
irm https://raw.githubusercontent.com/heiung/dynamic-island/main/setup.ps1 | iex
```

Lệnh tự cài Python 3.14 chính chủ (qua `winget` nếu máy chưa có), tải gói phát hành đã ký từ GitHub, cài thư viện chuẩn qua `pip`, tạo lối tắt **Kenamic** trên **Desktop**, **Start Menu**, tự chạy cùng **Windows** và lối tắt **Gỡ cài đặt Kenamic**, rồi mở ứng dụng ngay với đầy đủ tính năng (bao gồm thời tiết & AQI IQAir). Chạy lại đúng lệnh đó để cập nhật mà vẫn giữ nguyên cài đặt và tệp lời nhạc.

## Cài đặt từ ZIP

1. Tải **Kenamic-Windows11-x64.zip** ở trên. Bấm chuột phải vào tệp và chọn **Extract All / Giải nén tất cả**.
2. Mở thư mục vừa giải nén và bấm đúp **Cai-dat-Kenamic.cmd**. Nếu Windows ẩn phần mở rộng, tên hiện ra là **Cai-dat-Kenamic**.
3. Chọn tùy chỉnh rồi bấm **Cài đặt và mở**. Nếu đã mở Kenamic, hãy thoát trước khi cài đè.

Gói ZIP có sẵn Python và thư viện, cài cho tài khoản hiện tại. Sau khi cài xong, bạn có thể xóa ZIP và thư mục giải nén. Giữ thư mục cài đặt ở `%LOCALAPPDATA%\Programs\Kenamic`.

<details>
<summary>Mở nhanh trình cài đặt bằng PowerShell</summary>

Dán cả khối dưới vào PowerShell. Lệnh tải gói mới nhất từ GitHub, đối chiếu SHA-256 với thông tin tệp trên GitHub rồi mở giao diện cài đặt. Bạn vẫn chọn tùy chỉnh trước khi cài.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $release = Invoke-RestMethod 'https://api.github.com/repos/heiung/dynamic-island/releases/latest'
    $file = $release.assets | Where-Object name -eq 'Kenamic-Windows11-x64.zip'
    $dir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
    $zip = Join-Path $dir.FullName 'Kenamic.zip'
    Invoke-WebRequest -UseBasicParsing -Uri $file.browser_download_url -OutFile $zip
    if ("sha256:$((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash)" -ne $file.digest) { throw 'ZIP hash mismatch' }
    Expand-Archive -LiteralPath $zip -DestinationPath $dir.FullName
    Start-Process -FilePath (Join-Path $dir.FullName 'Cai-dat-Kenamic.cmd') -WorkingDirectory $dir.FullName
}
```

</details>

Xem [hướng dẫn sử dụng](distribution/Huong-dan-su-dung.txt), [xác minh bản cập nhật](CODE_SIGNING.md), [quyền riêng tư](PRIVACY.md) và [giấy phép MIT](LICENSE). Thư viện bên thứ ba giữ giấy phép tương ứng.

## Nếu chưa thấy Island

- Nếu chưa thấy màn hình **Đã cài Kenamic**, hãy kiểm tra thông báo của trình cài đặt và Windows Security. Nếu Windows chặn tệp, giữ nguyên thiết lập bảo vệ và lưu lại thông báo lỗi.
- Nếu cài xong, mở **Kenamic** từ Start. Từ 1.1.1, mở ứng dụng lần thứ hai sẽ đưa bảng điều khiển ra trước. Dùng biểu tượng Kenamic cạnh đồng hồ → **Vị trí** để chuyển màn hình.
- Thư mục cài mặc định của tài khoản hiện tại là `%LOCALAPPDATA%\Programs\Kenamic`. Nếu gặp lỗi khởi động, kiểm tra tệp `Kenamic.log` tại đây.

## Chạy từ mã nguồn

Cài Python 3.14 x64 cho Windows. Mở PowerShell tại thư mục dự án rồi chạy

```powershell
python -m pip install --only-binary=:all: -r requirements.txt --target .deps
python island.py
```

Để tạo lối tắt trong Start Menu và tự mở khi đăng nhập, thoát Kenamic rồi chạy `.\install.ps1`. Các lối tắt này trỏ tới thư mục mã nguồn. Nếu di chuyển thư mục, hãy chạy lại lệnh trên.

## Đóng gói cho máy khác

Dùng Python 3.14 x64 và các thư viện trong `.deps`. [GitHub Actions](https://github.com/heiung/dynamic-island/actions/workflows/windows.yml) dùng phiên bản và mã băm cố định trong [windows.lock](distribution/windows.lock).

```powershell
python distribution/build.py
python distribution/test_archive.py
```

Tệp đầu ra là `dist/Kenamic-Windows11-x64.zip`. Xem [quy trình phát hành](docs/RELEASE.md). Ảnh dự án nằm trong [assets](assets/), tiện ích trình duyệt trong [extension](extension/) và bộ kiểm thử trong [tests](tests/).

## Thời tiết và chất lượng không khí

Từ 1.4.4, gói phát hành ZIP đã tích hợp sẵn khóa IQAir dùng chung để thẻ Không khí hoạt động ngay sau khi bạn cho phép định vị. Bạn vẫn có thể đặt biến môi trường người dùng `IQAIR_API_KEY` hoặc lưu khóa trong tệp `.iqair_key` bên cạnh `island.py` để ghi đè (hoặc khi chạy từ mã nguồn). Không chia sẻ tệp `.iqair_key`. Bấm chuột phải → gạt tắt **Định vị thời tiết** để ngừng tra cứu và xóa bộ nhớ đệm. Các tính năng khác hoạt động khi không có khóa.

## Cập nhật

Bấm chuột giữa trên Island → **Cập nhật** hoặc bấm chuột phải → **Mở Tiện ích** → thẻ **Cập nhật**. Từ bản 1.1.0, Kenamic kiểm tra GitHub Releases khi mở và mỗi 6 giờ nếu bật **Tự kiểm tra phiên bản mới**. Có thể kiểm tra thủ công bất cứ lúc nào. Bản chạy từ mã nguồn mở trang phát hành để tránh ghi đè mã đang sửa.

Khi có bản mới (hỗ trợ cả bản cài bằng PowerShell `setup.ps1` lẫn bản ZIP), bấm thông báo trên Island, đọc ghi chú rồi chọn **Cập nhật và mở lại**. **Tự cài khi rảnh** mặc định tắt. Nếu bật, Kenamic tự cài khi kiểm tra nền và phát hiện bản mới, miễn là không phát media, không có hẹn giờ hay lịch sử Clipboard trong ứng dụng. Khi cập nhật (hoặc chạy lại `setup.ps1` / bộ cài ZIP), Kenamic tự dọn tệp cũ không còn dùng và thư viện thừa (giảm dung lượng `.deps` trên bản PowerShell xuống ~45–50 MB) mà vẫn giữ nguyên `preferences.ini` và dữ liệu cá nhân. Với bản cài PowerShell (`setup.ps1`), trình cập nhật chỉ thay mã nguồn đã ký và chỉ chạy `pip --require-hashes` khi `windows.lock` thay đổi để tương thích Windows 11 Smart App Control. Khởi động lại sẽ kết thúc phiên Pomodoro, hẹn giờ và lịch sử tạm. Nếu tiện ích trình duyệt có thay đổi, hãy tải lại tiện ích và các tab đang mở.

Kenamic kiểm tra chữ ký ECDSA P-256 của thông tin phát hành và đối chiếu SHA-256 của gói ZIP. Ứng dụng sao lưu tệp sẽ thay và khôi phục nếu bản mới không xác nhận khởi động trong 30 giây. Trình cập nhật chỉ tải từ GitHub, không gửi tên bài, thông báo hay clipboard. Việc kiểm tra và tải bản cập nhật cần kết nối mạng.

## Sử dụng

- Rê chuột hoặc nhấp vào viên thuốc để mở bảng điều khiển nhạc.
- Bấm nút giữa trên bảng phát nhạc để tạm dừng hoặc phát tiếp. Bấm hoặc kéo thanh thời gian để tua nếu trình phát cho phép. Khi trình phát không hỗ trợ chuyển bài nhưng cho phép tua, hai nút bên cạnh sẽ lùi hoặc tiến 10 giây.
- Cuộn trên Island để đổi âm lượng đầu ra mặc định của Windows.
- Bấm chuột phải trên Island hoặc biểu tượng khay hệ thống để mở menu nhanh: **Mở Tiện ích**, **Hòa màu ảnh bìa**, **Hẹn dừng** (`15p` / `30p` / `60p` / `Hủy`), **Về góc trái Taskbar** (chỉ hiện khi đang nổi), các công tắc **Lời & phụ đề**, **Định vị thời tiết**, **Giảm chuyển động**, **Mở cùng Windows**, và thoát.
- **Mở cùng Windows** tạo tác vụ Kenamic trong Task Scheduler cho tài khoản hiện tại, dùng quyền thông thường. Tác vụ được đặt chạy sau khi đăng nhập 3 giây, kể cả khi dùng pin. Thời gian Island xuất hiện còn tùy vào máy. Tắt công tắc để xóa tác vụ. Khi nâng cấp, Kenamic chuyển lối tắt Startup đang bật sang tác vụ ở lần mở đầu tiên và giữ nguyên nếu bạn đã tắt tự khởi động.
- Khi chưa phát nhạc, bảng hiện ngày và tên ứng dụng. Nếu có dữ liệu không khí, bấm vào phần thời tiết hoặc AQI để xem chi tiết.

## Hình nền và điều khiển nhanh

- Bấm chuột giữa trên Island → **Tổng quan → Hình nền**. Rê chuột để xem thử trên thanh và đầu bảng. Bấm để lưu, nhấn mũi tên quay lại hoặc Esc để về Tổng quan.
- Mở danh sách nhóm cạnh nút **← Hình nền** để lọc. **Tất cả** có 3 trang, mỗi trang 6 nền. Nhấn mũi tên hoặc cuộn chuột để đổi trang. Khi mở lại, kho hiện trang chứa nền đang dùng.
  - **Di sản** gồm Khuê Văn Các, Lăng Bác, Huế và Hội An.
  - **Danh thắng** gồm Cột cờ Lũng Cú, Vịnh Hạ Long, Mù Cang Chải, Đà Lạt và Phú Quốc.
  - **Đời sống** gồm Cầu Rồng, Chợ Bến Thành, Bia hơi vỉa hè và Cà phê Việt Nam.
  - **Văn hóa** gồm Tết Nguyên Đán, Trung thu, Banh đũa, Đồng Tháp và Tây Nguyên.
- **Tự đổi nền mỗi ngày** chuyển lần lượt qua 18 nền theo ngày trên máy, kể cả sau khi khởi động lại. Chọn thủ công sẽ đặt lại điểm bắt đầu. Tắt công tắc để giữ nền đang dùng. Khi nâng cấp từ bộ bốn mùa, Kenamic bắt đầu với Khuê Văn Các và tắt tự đổi.
- Island, bảng nhạc, menu chuột phải, bảng Tiện ích và Bộ trộn đồng bộ theo Taskbar **sáng / tối** của Windows 11. Mục **Hòa màu ảnh bìa** dùng tông màu ảnh bìa cho vùng điều khiển. Khi phát nhạc hoặc video, Island dành thêm chỗ cho tiêu đề và phụ đề. **Giảm chuyển động** dừng hiệu ứng nền. Đồng hồ Chợ Bến Thành vẫn hiển thị giờ địa phương.
- **Âm lượng từng ứng dụng** có thanh riêng cho các ứng dụng có phiên âm thanh trên thiết bị mặc định. Các tab cùng trình duyệt dùng chung một thanh. Chọn Làm mới sau khi mở ứng dụng mới.
- **Hẹn dừng nhạc** tạm dừng phiên phát Windows đang hoạt động sau 15, 30 hoặc 60 phút. Trình phát cần hỗ trợ lệnh tạm dừng của Windows. Chọn Hủy hẹn để bỏ bộ đếm. Thoát ứng dụng cũng hủy hẹn.
- Giữ chuột trái và kéo viên thuốc đến vị trí bất kỳ, kể cả màn hình khác. Vị trí được lưu theo màn hình. Kéo viên thuốc lại gần góc dưới bên trái Taskbar để tự hút về như ban đầu, hoặc bấm chuột phải → **Về góc trái Taskbar** khi đang ở chế độ nổi. Nếu không thấy viên thuốc, mở menu từ biểu tượng khay hệ thống.

## Tiện ích

Bấm nút chuột giữa trên Island, bấm biểu tượng bốn ô ở đầu phải khi rê chuột hoặc bấm biểu tượng Kenamic trong khay hệ thống. Bấm Esc để đóng. Menu chuột phải cũng có nút **Mở Tiện ích**.

- **Tổng quan** hiển thị pin máy, micro mặc định, danh sách đầu ra và thanh chỉnh sáng màn hình tích hợp qua WMI. Kéo thanh để đổi độ sáng ngay trong khi kéo. Bấm hàng **Micro** để bật hoặc tắt tiếng của micro mặc định trên Windows. Trạng thái này không xác định ứng dụng nào đang ghi âm. Chọn đầu ra để đổi thiết bị phát thông thường và đa phương tiện. Thiết bị riêng của cuộc gọi được giữ nguyên.
- Khi Windows thêm đầu ra âm thanh, Island hiện thông báo kết nối. Phần trăm pin tai nghe phụ thuộc vào thông tin Bluetooth mà trình điều khiển cung cấp và việc nhận diện tên thiết bị. Cảnh báo ở mức 15% cho tai nghe, 20%, 10% và 5% cho máy khi không cắm sạc.
- **Thư mục tải** theo dõi tệp mới trong một thư mục. Sau khi tệp hết đuôi tạm, ổn định và mở được độc quyền, Island báo hoàn tất. Bấm vào thông báo để mở thư mục. Tệp được sao chép vào đây cũng có thể được báo. Tệp ghi đè và các thư mục con không được theo dõi.
- **Zalo** chỉ nhận các thông báo Windows đang hiện có nhãn Zalo và nội dung được giao diện trợ năng cung cấp. Bấm khi có ô trả lời để đặt con trỏ vào ô đó trên thông báo gốc. Bạn tự gõ và gửi. Nếu ô không có hoặc thông báo đã biến mất, Kenamic mở Zalo. Không đọc cuộc trò chuyện trong cửa sổ chính. Không lưu nội dung vào tệp. Có thể tắt xem trước ở thẻ Tổng quan.
- **Tên hiển thị** (nhấp trực tiếp vào tiêu đề ở đầu bảng điều khiển) cho phép đổi tên tối đa 24 ký tự ngay sau khi cài đặt. Tên mới được lưu trong `preferences.ini` và đồng bộ ngay trên viên thuốc Island, thẻ phát nhạc, bảng điều khiển, Bộ trộn, khay hệ thống và thông báo cập nhật. Để trống để khôi phục mặc định `Kenamic`.
- **Pomodoro** chạy chu kỳ 25 phút tập trung và 5 phút nghỉ, nghỉ 15 phút sau mỗi bốn phiên. Bấm đồng hồ trên Island để tạm dừng, chuyển giai đoạn hoặc đặt lại. Thoát ứng dụng sẽ dừng phiên.
- **Clipboard** mặc định tắt. Bật để lưu tối đa 20 mục văn bản và ảnh mới trong RAM trong 30 phút. Bấm một mục để sao chép lại. Tránh bật trong lúc sao chép thông tin nhạy cảm vì không thể nhận diện mọi mật khẩu. Tắt lịch sử hoặc đóng Kenamic sẽ xóa danh sách riêng của Kenamic. Thao tác này không xóa Clipboard Windows.

## Phụ đề trong Cốc Cốc và Chrome

1. Mở trang quản lý tiện ích bằng cách nhập `chrome://extensions` vào thanh địa chỉ.
2. Bật **Chế độ dành cho nhà phát triển** và chọn **Tải tiện ích đã giải nén** (Load unpacked).
3. Chọn thư mục `extension` trong mã nguồn hoặc `%LOCALAPPDATA%\Programs\Kenamic\extension` nếu đã dùng bộ cài. Tải lại các tab nhạc đang mở.
4. Bật CC trên YouTube hoặc mở chế độ Lời bài hát trong Spotify Web. Khi trang hiển thị dòng đang phát và tên khớp với phiên Windows, Island sẽ thay tiêu đề bằng dòng đó (bật/tắt nhanh qua công tắc **Lời & phụ đề** trong menu chuột phải). Nếu trang không đánh dấu dòng hiện tại, tiêu đề sẽ được giữ lại.

Tiện ích đọc các trang www.youtube.com, music.youtube.com và open.spotify.com. Nó gửi tên, nghệ sĩ, dòng đang hiện, vị trí phát, thời lượng và tốc độ tới 127.0.0.1 trên máy, cổng 49378. Không lưu lịch sử lời. Nếu đã cài phiên bản trước, bấm Tải lại ở trang tiện ích rồi tải lại tab nhạc để nhận cập nhật thời gian từ trình duyệt. Ứng dụng nhận phiên ưu tiên từ Windows nên cũng có thể hiện nguồn phát khác. Các cột sóng dựa trên mức âm thanh chung của loa mặc định. Nền và vị trí được vẽ trên cửa sổ nổi ở Taskbar chính phía dưới, với các biểu tượng căn giữa và Widgets đã ẩn. Nếu Taskbar không đủ chỗ, tự ẩn, chưa sẵn sàng hoặc vẫn che Island, Island sẽ tạm nổi gần góc dưới bên trái rồi tự trở về. Island luôn bật khi mở Search, Start, chuyển cửa sổ hoặc dùng ứng dụng toàn màn hình. Island không lấy tiêu điểm khi bạn đang nhập. Windows vẫn có thể che lớp phủ trên màn hình khóa, màn hình bảo mật hoặc trong trò chơi toàn màn hình độc quyền.

## Gỡ cài đặt

1. Nhấp chuột phải vào Island và chọn **Thoát Kenamic**.
2. Trong Start, mở **Gỡ cài đặt Kenamic** và xác nhận. Bạn cũng có thể mở lối tắt cùng tên trong `%LOCALAPPDATA%\Programs\Kenamic`.
3. Nếu đã thêm tiện ích phụ đề, hãy gỡ riêng tại `chrome://extensions`.

Trình gỡ xóa tác vụ đăng nhập, tệp ứng dụng và các lối tắt của bản cài. Cài đặt và dữ liệu cá nhân ngoài gói được giữ lại. Nếu muốn xóa hết dữ liệu, hãy sao lưu những gì cần giữ rồi xóa thư mục còn lại. Nếu đã cài bằng trình cài đặt Windows đời trước, hãy dùng **Settings → Apps → Installed apps**. Với bản chạy từ mã nguồn, tắt **Mở cùng Windows** trước khi thoát và xóa lối tắt do `install.ps1` tạo.

## Kiểm tra

- `python tests/http_test.py` kiểm tra đọc phản hồi HTTPS, giới hạn kích thước và lỗi IQAir bằng dữ liệu mô phỏng.
- Để đo hiệu năng trên Windows, cài `psutil` trong môi trường kiểm thử rồi chạy `python tests/performance.py dist/Kenamic-Windows11-x64.zip idle --seconds 75`. Trình đo giải nén một bản tạm, cho phép kiểm tra cập nhật trên GitHub và mở bảng điều khiển trong năm giây. Dùng chế độ `live` để giữ phiên phát hiện tại. Chế độ `idle` mô phỏng không có phiên phát mà vẫn chạy các dịch vụ nền. Để Island hiện trên màn hình và đặt con trỏ bên ngoài Island khi đo.
- `python tests/updates.py` kiểm tra bảng cập nhật và khôi phục tệp. Thêm `--signed --zip-only` sau khi ký gói để kiểm tra chữ ký, tính toàn vẹn và giải nén.
- `python tests/idle_card.py` kiểm tra bảng chờ và các nút điều khiển nhạc.
- `python tests/windows_live.py --brightness` kiểm tra toàn bộ đường đi từ thao tác kéo trên bảng đến thiết bị Windows. Phép thử tạm đổi độ sáng hai điểm phần trăm và trả về mức ban đầu. Kiểm tra thêm phiên âm thanh, trạng thái micro, pin và theo dõi thư mục tạm.
- `python tests/panel.py` kiểm tra các nút, danh sách đầu ra và chọn lại liên kết với Clipboard mô phỏng.
- `python tests/hub_test.py` kiểm tra các sự kiện thiết bị, Pomodoro, lịch sử tạm, tệp tải thử, thao tác với thông báo mô phỏng và độ liền mạch của 18 nền.
- `python tests/features.py` kiểm tra công tắc phụ đề thời gian thực, menu chuột phải Fluent, thao tác kéo, hẹn giờ, bảng âm lượng và màu ảnh bìa với dữ liệu kiểm thử.
- `python tests/seasons.py` dựng ảnh 18 nền Việt Nam.
- `node tests/captions.cjs` kiểm tra cách chọn dòng và tiêu đề dự phòng với dữ liệu mô phỏng.
- `python tests/check.py` dựng ảnh xem thử, biểu tượng, kiểm tra bố cục trên màn hình chính khi Taskbar hiện.
- `python tests/session.py` tạo phiên Windows thử không âm thanh và kiểm tra cổng phụ đề khi Kenamic đang chạy. Cần ba gói winrt-Windows.Media.Playback, winrt-Windows.Media.Core và winrt-Windows.Storage trong tests/.lib.
