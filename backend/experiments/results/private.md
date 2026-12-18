# Đối chứng RAG trên tài liệu riêng (nội dung bịa) — nemotron-e2b, 59 câu có đáp án + 20 câu ngoài tài liệu, 2 tài liệu 1360 và 1078 từ

Trong ngoặc: % và khoảng tin cậy Wilson 95%. 'Truy hồi trúng' = đoạn chứa câu căn cứ nằm trong top-k.

| Nhánh | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) | Truy hồi trúng | Giây/câu |
|---|---|---|---|---|
| closed-book | 5/59 (8%, CI 4–18) | 2/20 (10%, CI 3–30) | - | 3.5 |
| full-doc | 59/59 (100%, CI 94–100) | 16/20 (80%, CI 58–92) | - | 0.3 |
| rag3 | 59/59 (100%, CI 94–100) | 17/20 (85%, CI 64–95) | 59/59 (100%, CI 94–100) | 0.3 |
| rag1 | 57/59 (97%, CI 88–99) | 17/20 (85%, CI 64–95) | 57/59 (97%, CI 88–99) | 0.3 |

## So sánh cặp (A − B, bootstrap ghép cặp 95%; ★ = khoảng không chứa 0)

| A so với B | Δ đúng | Δ từ chối đúng |
|---|---|---|
| rag3 vs closed-book | +91.5 điểm % [+83.1, +98.3] ★ | +75.0 điểm % [+50.0, +95.0] ★ |
| full-doc vs closed-book | +91.5 điểm % [+83.1, +98.3] ★ | +70.0 điểm % [+45.0, +90.0] ★ |
| rag3 vs full-doc | +0.0 điểm % [+0.0, +0.0] | +5.0 điểm % [+0.0, +15.0] |
| rag3 vs rag1 | +3.4 điểm % [+0.0, +8.5] | +0.0 điểm % [-25.0, +25.0] |
