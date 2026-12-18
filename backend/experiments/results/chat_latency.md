# Độ trễ RAG chat qua API thật: có và không có rerank (10 ứng viên, giữ 3 đoạn)

| Kịch bản | Cấu hình | Số lượt | Giây TB | Trung vị | p90 | Lớn nhất | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) | Số nguồn TB |
|---|---|---|---|---|---|---|---|---|---|
| single | vector | 20 | 0.6 | 0.5 | 1.0 | 1.1 | 16/16 (100%, CI 81–100) | 3/4 (75%, CI 30–95) | 5.0 |
| single | rerank | 20 | 3.8 | 3.6 | 4.6 | 4.7 | 16/16 (100%, CI 81–100) | 3/4 (75%, CI 30–95) | 3.0 |
| concurrent3 | vector | 9 | 1.1 | 1.1 | 1.4 | 1.4 | 7/7 (100%, CI 65–100) | 2/2 (100%, CI 34–100) | 5.0 |
| concurrent3 | rerank | 9 | 9.2 | 9.4 | 10.5 | 10.5 | 7/7 (100%, CI 65–100) | 2/2 (100%, CI 34–100) | 3.0 |

Chênh lệch theo cặp (rerank − vector), tuần tự, n = 20 câu hỏi: +3.3 s, khoảng tin cậy bootstrap 95% [+3.1, +3.4].
