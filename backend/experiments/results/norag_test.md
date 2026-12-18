# Đối chứng RAG: có và không có tài liệu — bộ giữ kín, nemotron-e2b, 100 câu có đáp án + 40 câu ngoài tài liệu

closed-book = chỉ câu hỏi, không tài liệu. full-doc = dán nguyên tài liệu (không truy hồi). rag = chunk theo câu + bge-m3 top-3. Trong ngoặc: % và khoảng tin cậy Wilson 95%.

| Nhánh | Đúng (có đáp án) | Trả lời bừa khi ngoài tài liệu* | Từ chối đúng (ngoài tài liệu) | Số từ TB | Giây/câu |
|---|---|---|---|---|---|
| closed-book | 68/100 (68%, CI 58–76) | 37/40 | 3/40 (8%, CI 3–20) | 248 | 4.9 |
| full-doc | 97/100 (97%, CI 92–99) | 5/40 | 35/40 (88%, CI 74–95) | 18 | 0.5 |
| rag | 97/100 (97%, CI 92–99) | 5/40 | 35/40 (88%, CI 74–95) | 18 | 0.5 |

## So sánh cặp (A − B, bootstrap ghép cặp 95%; ★ = khoảng không chứa 0)

| A so với B | Δ đúng (có đáp án) | Δ từ chối đúng (ngoài tài liệu) |
|---|---|---|
| rag vs closed-book | +29.0 điểm % [+19.0, +39.0] ★ | +80.0 điểm % [+67.5, +92.5] ★ |
| full-doc vs closed-book | +29.0 điểm % [+19.0, +39.0] ★ | +80.0 điểm % [+67.5, +92.5] ★ |
| rag vs full-doc | +0.0 điểm % [-4.0, +4.0] | +0.0 điểm % [-7.5, +7.5] |

\* Với câu ngoài tài liệu, trả lời bừa = không từ chối; closed-book có thể trả lời đúng theo kiến thức chung nhưng vẫn không bám tài liệu của người học.
Đúng = có đáp án: không từ chối và khớp nhóm từ khóa (chỉ số cứng); ngoài tài liệu: từ chối theo mẫu REFUSAL_PATTERN.
