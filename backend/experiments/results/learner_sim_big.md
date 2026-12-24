# Mô phỏng người học nhiều ngày trên pipeline thật (12 người học x 6 nhánh, 12 ngày)

| Nhánh | Số buổi TB | Lỗi sinh đề | Điểm kiểm tra ngay | Điểm kiểm tra trễ 3 ngày | Câu nhắm đúng khái niệm yếu | Số khái niệm yếu đã luyện (/số lỗi của hồ sơ) | Giây mỗi đề |
|---|---|---|---|---|---|---|---|
| none | 0.0 | 0 | 0.262 | 0.256 | - | 0.0 | - |
| generic | 9.4 | 0 | 0.299 | 0.281 | 18% | 6.5 | 0.0 |
| random | 9.4 | 0 | 0.418 | 0.378 | 86% | 14.4 | 19.1 |
| adaptive | 9.4 | 0 | 0.399 | 0.368 | 87% | 9.8 | 19.6 |
| rest | 9.4 | 0 | 0.402 | 0.369 | 89% | 11.9 | 28.1 |
| mastery | 9.4 | 0 | 0.403 | 0.375 | 89% | 7.2 | 19.9 |

Chênh điểm kiểm tra trễ theo cặp (cùng người học), trung bình [khoảng tin cậy bootstrap 95%]:

- mastery − adaptive: +0.007 [-0.002, +0.015], mastery hơn ở 9/12 người học
- mastery − random: -0.003 [-0.016, +0.011], mastery hơn ở 5/12 người học
- mastery − generic: +0.094 [+0.076, +0.112], mastery hơn ở 12/12 người học
- mastery − none: +0.119 [+0.101, +0.137], mastery hơn ở 12/12 người học
- rest − adaptive: +0.001 [-0.013, +0.014], rest hơn ở 8/12 người học
- adaptive − none: +0.113 [+0.098, +0.127], adaptive hơn ở 12/12 người học
- adaptive − generic: +0.087 [+0.074, +0.100], adaptive hơn ở 12/12 người học
- adaptive − random: -0.009 [-0.020, +0.000], adaptive hơn ở 5/12 người học
- random − generic: +0.097 [+0.084, +0.108], random hơn ở 12/12 người học
- generic − none: +0.025 [+0.019, +0.032], generic hơn ở 12/12 người học

Độ thuần thục TB (mọi khái niệm yếu) theo ngày:

| Ngày | none | generic | random | adaptive | rest | mastery |
|---|---|---|---|---|---|---|
| 0 | 0.249 | 0.257 | 0.286 | 0.284 | 0.284 | 0.291 |
| 3 | 0.118 | 0.136 | 0.211 | 0.202 | 0.206 | 0.211 |
| 6 | 0.056 | 0.089 | 0.204 | 0.187 | 0.197 | 0.189 |
| 9 | 0.026 | 0.076 | 0.215 | 0.188 | 0.201 | 0.194 |
| 11 | 0.016 | 0.065 | 0.224 | 0.198 | 0.203 | 0.203 |
