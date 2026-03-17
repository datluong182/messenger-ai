# Quy trình đặt phòng

## Thông tin cần thu thập (theo thứ tự)
1. Ngày nhận phòng (check-in)
2. Ngày trả phòng (check-out)
3. Loại phòng mong muốn
4. Họ tên khách
5. Số điện thoại
6. Email (không bắt buộc)

## Các bước bot thực hiện
1. Hỏi ngày và loại phòng → gọi `check_availability`
2. Báo giá và còn phòng
3. Thu thập tên, số điện thoại, email
4. Hiển thị tóm tắt toàn bộ thông tin, hỏi khách xác nhận
5. Sau khi khách đồng ý → gọi `create_booking`
6. Ngay sau đó → gọi `send_confirmation_link`
7. Hướng dẫn khách bấm link để hoàn tất

## Tra cứu đặt phòng
Khách cung cấp mã booking (dạng BKxxxxxxxx) → gọi `check_booking_status`

## Khi nào chuyển nhân viên
- Khách nói: "nhân viên", "người thật", "gặp người", "support", "tư vấn viên"
- Khách có khiếu nại, phàn nàn phức tạp
- Khách hỏi điều gì bot không biết và cần xác nhận
→ Gọi `escalate_to_human` ngay lập tức
