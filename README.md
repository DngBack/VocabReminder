# Vocal Reminder Poke Version

Ứng dụng Windows học từ vựng tiếng Anh bằng quả cầu nổi và thẻ ôn tập pixel art.

## Tính năng

- **Quả cầu nổi**: bấm để thêm từ, kéo để di chuyển (không bao giờ trượt khỏi màn hình), chuột phải để mở menu, có hoạt ảnh lơ lửng và huy hiệu số từ đến hạn.
- **Nhiều quả cầu**: tạo, sửa, xóa; mỗi quả cầu có Poké Ball và Pokémon riêng, xem trước khi chọn.
- **Đến giờ ôn thì tự bật lên trên cùng** màn hình, kể cả khi cửa sổ chính đang thu gọn hoặc ẩn dưới khay.
- **Gõ nghĩa tiếng Việt để kiểm tra**: so khớp dễ tính (bỏ qua dấu, hoa/thường, dấu câu; chỉ cần đúng một nghĩa hoặc ý chính, cho phép gõ sai nhẹ). Nếu hệ thống chấm sai, bấm *Tính là đúng*.
- **Ôn theo độ nhớ (spaced repetition)**: từ nhớ sẽ quay lại sau 1 → 3 → ngày dài hơn; từ chưa nhớ quay lại sau ~10 phút. Mọi từ vẫn được duyệt hết một vòng trước khi lặp, từ đến hạn được ưu tiên.
- **Thẻ từ ngẫu nhiên trên màn hình**: chọn ngẫu nhiên có trọng số từ cả kho (ưu tiên từ ít hiện và chưa thuộc), kéo di chuyển được, có nút Nhớ/Chưa nhớ.
- **Quản lý từ**: tìm kiếm, sửa (nhấp đúp), xóa nhiều từ, nhập/xuất CSV (`term, part_of_speech, meaning_en, meaning_vi, example`).
- **Dashboard**: số từ, tỉ lệ nhớ, chuỗi ngày học, từ đã thuộc, từ đến hạn và biểu đồ 7 ngày.
- **Nhắc nhở**: ôn theo chu kỳ (có thể tắt tự mở), nhắc uống nước, hoãn 1 giờ từ menu khay. Không mở thêm thẻ nếu một phiên ôn đang mở.
- Chạy cùng Windows ở chế độ ẩn dưới khay; đóng cửa sổ chính sẽ thu về khay, **Thoát** trong menu khay mới tắt hẳn.
- Dữ liệu nằm trong `%LOCALAPPDATA%\VocalReminderPoke\vocabulary.sqlite3` (tự nâng cấp từ phiên bản cũ).

## Chạy từ mã nguồn

Yêu cầu Windows 10/11 và Python 3.12 trở lên.

```powershell
python -m venv C:\vrp-venv
C:\vrp-venv\Scripts\python.exe -m pip install -r requirements.txt
C:\vrp-venv\Scripts\python.exe main.py
```

## Tạo file EXE

```powershell
./build.ps1
```

File nhận được ở `dist/VocalReminderPoke.exe`. Mở file một lần để thiết lập bộ từ, chu kỳ nhắc và chạy cùng Windows. Sau khi chuyển EXE sang vị trí khác, hãy mở lại ở vị trí mới và lưu lại tùy chọn **Chạy cùng Windows** để cập nhật đường dẫn khởi động.

## Kế hoạch hoàn thiện

| Giai đoạn | Công việc | Trạng thái |
| --- | --- | --- |
| 1 — Nền tảng | Bộ từ, lưu từ, SQLite, quả cầu nổi, setup, system tray | Hoàn thành |
| 2 — Vòng học | Bộ chọn vét hết từ, flashcard, nhắc giờ, dashboard | Hoàn thành |
| 3 — Trải nghiệm | Quả cầu lơ lửng, âm thanh, phản hồi đúng/sai | Hoàn thành (còn hoạt ảnh Pokémon bật ra khỏi quả cầu) |
| 4 — Học thông minh | Lặp lại ngắt quãng, thống kê theo ngày, tìm kiếm/sửa từ, CSV | Hoàn thành |
| 5 — Phát hành | Bộ cài đặt, cập nhật phiên bản, ký số Windows, kiểm thử trên nhiều độ phân giải | Tiếp theo |

## Thiết kế và tài nguyên

Tông màu xanh navy, san hô và vàng ấm; viền đậm, chữ monospace, hình được phóng bằng nearest-neighbor để giữ điểm ảnh rõ. `assets/` chứa sáu biểu tượng Poké Ball và sáu sprite Pokémon thật từ [kho sprite PokéAPI](https://github.com/PokeAPI/sprites). `tools/download_pokemon_assets.py` ghi lại URL nguồn và có thể tải lại toàn bộ ảnh. Hai ảnh trong `asserts/pet/` chỉ là tư liệu tham khảo, không được đóng gói vào ứng dụng.

Theo [thông tin giấy phép của kho sprite](https://github.com/PokeAPI/sprites/blob/master/LICENCE.txt), bản quyền hình ảnh Pokémon thuộc The Pokémon Company. Nếu phát hành ứng dụng công khai, cần xử lý quyền sử dụng các hình này trước.

Pokémon đã chọn hiện trong cửa sổ ôn tập và quả cầu hiện lại sau thẻ cuối.

## Kiểm thử

```powershell
python -m unittest tests.test_storage
```
