# Truy hồi trên kho lớn (271 đoạn) + reranker

| Bộ truy hồi | Kiểu câu hỏi | hit@1 | hit@3 | hit@5 | MRR@5 | Giây truy hồi/câu |
|---|---|---|---|---|---|---|
| bm25 | orig | 46/59 (78%, CI 66–87) | 57/59 (97%, CI 88–99) | 59/59 (100%, CI 94–100) | 0.88 | 0.00 |
| bm25 | para | 10/59 (17%, CI 9–28) | 16/59 (27%, CI 17–40) | 19/59 (32%, CI 22–45) | 0.23 | 0.00 |
| bm25 | cross | 0/59 (0%, CI 0–6) | 0/59 (0%, CI 0–6) | 0/59 (0%, CI 0–6) | 0.00 | 0.00 |
| dense | orig | 29/59 (49%, CI 37–62) | 41/59 (69%, CI 57–80) | 49/59 (83%, CI 72–91) | 0.61 | 0.00 |
| dense | para | 17/59 (29%, CI 19–41) | 24/59 (41%, CI 29–53) | 29/59 (49%, CI 37–62) | 0.36 | 0.00 |
| dense | cross | 16/59 (27%, CI 17–40) | 25/59 (42%, CI 31–55) | 33/59 (56%, CI 43–68) | 0.36 | 0.00 |
| hybrid | orig | 41/59 (69%, CI 57–80) | 54/59 (92%, CI 82–96) | 58/59 (98%, CI 91–100) | 0.82 | 0.00 |
| hybrid | para | 12/59 (20%, CI 12–32) | 23/59 (39%, CI 28–52) | 37/59 (63%, CI 50–74) | 0.34 | 0.00 |
| hybrid | cross | 1/59 (2%, CI 0–9) | 2/59 (3%, CI 1–12) | 3/59 (5%, CI 2–14) | 0.03 | 0.00 |
| rerank | orig | 35/59 (59%, CI 47–71) | 50/59 (85%, CI 73–92) | 54/59 (92%, CI 82–96) | 0.73 | 12.73 |
| rerank | para | 27/59 (46%, CI 34–58) | 39/59 (66%, CI 53–77) | 42/59 (71%, CI 59–81) | 0.56 | 4.06 |
| rerank | cross | 24/59 (41%, CI 29–53) | 38/59 (64%, CI 52–75) | 41/59 (69%, CI 57–80) | 0.52 | 3.47 |

## Câu trả lời end-to-end (top-3)

| Bộ truy hồi | Kiểu | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) |
|---|---|---|---|
| dense | orig | 42/59 (71%, CI 59–81) | 13/20 (65%, CI 43–82) |
| dense | para | 24/59 (41%, CI 29–53) | - |
| rerank | orig | 49/59 (83%, CI 72–91) | 14/20 (70%, CI 48–85) |
| rerank | para | 38/59 (64%, CI 52–75) | - |

## So sánh cặp rerank − dense (bootstrap ghép cặp 95%; ★ = không chứa 0)

| Kiểu | Δ đúng end-to-end |
|---|---|
| orig | +11.9 điểm % [+1.7, +22.0] ★ |
| para | +23.7 điểm % [+13.6, +35.6] ★ |

## Recall của tập ứng viên (giới hạn trên cho reranker; n = 59 mỗi dòng)

| Tập ứng viên | Kiểu câu hỏi | gold trong tập |
|---|---|---|
| dense@5 | orig | 49/59 (83%, CI 72–91) |
| dense@10 | orig | 54/59 (92%, CI 82–96) |
| dense@20 | orig | 58/59 (98%, CI 91–100) |
| hybrid@10 | orig | 59/59 (100%, CI 94–100) |
| dense5+bm25-5 | orig | 59/59 (100%, CI 94–100) |
| dense@5 | para | 29/59 (49%, CI 37–62) |
| dense@10 | para | 45/59 (76%, CI 64–85) |
| dense@20 | para | 53/59 (90%, CI 80–95) |
| hybrid@10 | para | 43/59 (73%, CI 60–83) |
| dense5+bm25-5 | para | 32/59 (54%, CI 42–66) |
| dense@5 | cross | 33/59 (56%, CI 43–68) |
| dense@10 | cross | 43/59 (73%, CI 60–83) |
| dense@20 | cross | 52/59 (88%, CI 77–94) |
| hybrid@10 | cross | 7/59 (12%, CI 6–23) |
| dense5+bm25-5 | cross | 33/59 (56%, CI 43–68) |
