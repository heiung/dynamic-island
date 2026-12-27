# Quyền riêng tư của Kenamic

Áp dụng từ phiên bản 1.4.0 trên Windows. Khi cài, chọn “Tắt kiểm tra cập nhật nền và định vị IQAir” để tắt hai tính năng này, kể cả khi cài lại.

## Dữ liệu trên máy

Kenamic đọc phiên phát, trạng thái thiết bị và các sự kiện Windows để hiển thị điều khiển, thông báo và tiến độ tải tệp. Cài đặt, mục yêu thích, tệp lời, bộ nhớ đệm không khí và nhật ký lỗi nằm trong thư mục ứng dụng. Hãy kiểm tra nhật ký trước khi chia sẻ.

Lịch sử Clipboard mặc định tắt. Khi bật, ứng dụng giữ tối đa 20 mục trong RAM trong 30 phút. Tắt tính năng hoặc thoát ứng dụng để xóa lịch sử này. Kenamic không gửi nội dung Clipboard, thông báo hoặc lịch sử phát tới máy chủ của dự án.

Tiện ích trình duyệt tùy chọn đọc thông tin bài hát, lời, phụ đề và thời gian phát trên YouTube, YouTube Music và Spotify. Tiện ích gửi dữ liệu này đến Kenamic trên cùng máy qua 127.0.0.1 cổng 49378. Gỡ hoặc tắt tiện ích trong trình duyệt để dừng.

## Khi ứng dụng kết nối mạng

- Cập nhật. Mặc định Kenamic kiểm tra GitHub khi mở và mỗi sáu giờ. Tắt “Tự kiểm tra phiên bản mới” trong thẻ Cập nhật để dừng kiểm tra nền. Mở thẻ này vẫn kiểm tra thủ công. GitHub và hạ tầng tải tệp nhận địa chỉ IP, phiên bản ứng dụng và yêu cầu tải xuống. Tự cài khi rảnh mặc định tắt. [Chính sách GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).
- Không khí. Khi bạn cho phép, Kenamic lấy vị trí từ Windows và gửi tọa độ, khóa API (khóa phát hành tích hợp sẵn từ 1.4.4 hoặc khóa riêng bạn cấu hình) và phiên bản ứng dụng qua HTTPS đến IQAir để tra thời tiết và AQI. Ứng dụng làm mới mỗi giờ và có thể thử lại khi lỗi. Kết quả gần nhất được lưu trong air_cache.json. Chọn “Tắt định vị IQAir” trong menu chuột phải để dừng và xóa bộ nhớ đệm. Xóa khóa riêng trong biến môi trường hoặc tệp .iqair_key nếu không dùng nữa. [IQAir](https://www.iqair.com/privacy-policy) và [Microsoft](https://privacy.microsoft.com/privacystatement).
- Tìm kiếm. Khi bạn bấm tìm bài, trình duyệt mở kết quả với tên bài và nghệ sĩ trên [Spotify](https://www.spotify.com/legal/privacy-policy/) hoặc [YouTube](https://policies.google.com/privacy).

## Gỡ và xóa dữ liệu

Thoát Kenamic, mở **Gỡ cài đặt Kenamic** trong Start và gỡ tiện ích trình duyệt nếu đã thêm. Trình gỡ của bản ZIP giữ lại tùy chỉnh, khóa cá nhân, lời bài hát và các tệp ngoài gói. Để xóa hẳn dữ liệu, hãy sao lưu những gì cần giữ rồi xóa thư mục cài đặt còn lại và biến môi trường `IQAIR_API_KEY` nếu có. Câu hỏi chung có thể gửi qua [GitHub Issues](https://github.com/heiung/dynamic-island/issues). Không đăng khóa, tọa độ hay dữ liệu cá nhân lên trang công khai.
