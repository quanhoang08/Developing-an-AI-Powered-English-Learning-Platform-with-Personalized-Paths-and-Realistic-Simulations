# Cá nhân hóa: đề thích ứng so với đề chung, và mô phỏng hàng đợi ưu tiên

## A. Đề sinh ra có nhắm đúng lỗi của người học không (6 hồ sơ × 3 lần × 6 câu; giám khảo llama3.1:8b, độc lập với nemotron sinh đề)

| Đề | Số câu hợp lệ | Câu luyện một trong 6 lỗi của hồ sơ | Câu luyện ĐÚNG lỗi được trỏ tới (source_index) | Số lỗi khác nhau được phủ / 6 (TB mỗi đề) |
|---|---|---|---|---|
| adaptive | 84 | 56/84 (67%, CI 56–76) | 56/84 (67%, CI 56–76) | 2.9 |
| generic | 91 | 62/91 (68%, CI 58–77) | - | 2.3 |

### A2. Chỉ số không cần giám khảo (thêm sau khi xem giám khảo nhầm; xem hạn chế)

| Đề | Câu chứa cặp từ của MỘT lỗi từ vựng bất kỳ trong hồ sơ (hồ sơ có lỗi từ khóa) | Câu chứa cặp từ của ĐÚNG lỗi được trỏ tới | Câu chép nguyên câu sai của người học |
|---|---|---|---|
| adaptive | 23/84 (27%, CI 19–38) | 23/23 (100%, CI 86–100) | 14/84 (17%, CI 10–26) |
| generic | 5/91 (5%, CI 2–12) | - | 0/91 (0%, CI 0–4) |

Chú ý: đề `generic` là đề chung của app cho người dùng chưa có lỗi (2 chủ đề rộng); mức trùng ngẫu nhiên với 6 lỗi của hồ sơ là cái giá của việc KHÔNG cá nhân hóa.

## B. Mô phỏng hàng đợi ưu tiên (200 người học giả lập × 12 buổi × 8 câu; 18 lỗi mỗi người)

Giả định (tham số tự đặt, KHÔNG đo từ người thật): đúng với xác suất 0.25 + 0.75 × mức thành thạo; thành thạo tăng 0.15 × (1 − m) khi đúng và 0.05 × (1 − m) khi sai; app tăng level lỗi khi đúng (như `submit_quiz_attempt`).

| Chính sách chọn lỗi | Thành thạo TB sau buổi 4 | sau buổi 8 | sau buổi 12 |
|---|---|---|---|
| priority | 0.347 | 0.462 | 0.562 |
| newest | 0.340 | 0.429 | 0.489 |
| random | 0.346 | 0.457 | 0.556 |
