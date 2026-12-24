# Mô phỏng người học nhiều ngày trên pipeline thật (12 người học x 4 nhánh, 12 ngày)

| Nhánh | Số buổi TB | Lỗi sinh đề | Điểm kiểm tra ngay | Điểm kiểm tra trễ 3 ngày | Câu nhắm đúng khái niệm yếu | Số khái niệm yếu đã luyện (/6) | Giây mỗi đề |
|---|---|---|---|---|---|---|---|
| none | 0.0 | 0 | 0.262 | 0.256 | - | 0.0 | - |
| generic | 9.2 | 0 | 0.388 | 0.350 | 23% | 5.0 | 0.0 |
| random | 9.2 | 0 | 0.597 | 0.546 | 87% | 5.7 | 31.2 |
| adaptive | 9.2 | 0 | 0.558 | 0.516 | 85% | 5.7 | 21.2 |

Chênh điểm kiểm tra trễ theo cặp (cùng người học), trung bình [khoảng tin cậy bootstrap 95%]:

- adaptive − none: +0.260 [+0.228, +0.290], adaptive hơn ở 12/12 người học
- adaptive − generic: +0.166 [+0.141, +0.191], adaptive hơn ở 12/12 người học
- adaptive − random: -0.030 [-0.063, +0.002], adaptive hơn ở 4/12 người học
- random − generic: +0.196 [+0.156, +0.239], random hơn ở 12/12 người học
- generic − none: +0.094 [+0.071, +0.118], generic hơn ở 12/12 người học

Độ thuần thục TB (6 khái niệm) theo ngày:

| Ngày | none | generic | random | adaptive |
|---|---|---|---|---|
| 0 | 0.256 | 0.296 | 0.350 | 0.358 |
| 3 | 0.121 | 0.209 | 0.368 | 0.368 |
| 6 | 0.057 | 0.184 | 0.398 | 0.400 |
| 9 | 0.027 | 0.179 | 0.441 | 0.413 |
| 11 | 0.016 | 0.184 | 0.462 | 0.410 |
