# Kết quả sinh câu trả lời — bộ phát triển (dev): 24 câu có đáp án + 7 câu ngoài tài liệu

Pipeline RAG: sentence-o1/120 từ + bge-m3, top-3. Trong ngoặc là % và khoảng tin cậy Wilson 95%.

| Biến thể | Đúng (có đáp án) | Từ chối nhầm | Từ chối đúng (ngoài tài liệu) | Đúng ngôn ngữ | Bám tài liệu* | Số từ TB | Giây/câu |
|---|---|---|---|---|---|---|---|
| qwen2.5-7b/base | 23/24 (96%, CI 80–99) | 1/24 | 7/7 (100%, CI 65–100) | 26/31 (84%, CI 67–93) | 0.834 | 19.6 | 3.8 |
| qwen2.5-7b/base+rules | 22/24 (92%, CI 74–98) | 0/24 | 7/7 (100%, CI 65–100) | 30/31 (97%, CI 84–99) | 0.729 | 18.3 | 2.0 |
| qwen2.5-7b/modelfile | 22/24 (92%, CI 74–98) | 0/24 | 6/7 (86%, CI 49–97) | 30/31 (97%, CI 84–99) | 0.745 | 19.2 | 1.6 |
| llama3.1-8b/base | 23/24 (96%, CI 80–99) | 1/24 | 7/7 (100%, CI 65–100) | 29/31 (94%, CI 79–98) | 0.843 | 16.3 | 3.0 |
| llama3.1-8b/base+rules | 20/24 (83%, CI 64–93) | 1/24 | 7/7 (100%, CI 65–100) | 31/31 (100%, CI 89–100) | 0.734 | 18.5 | 2.5 |
| llama3.1-8b/modelfile | 22/24 (92%, CI 74–98) | 0/24 | 6/7 (86%, CI 49–97) | 31/31 (100%, CI 89–100) | 0.722 | 15.4 | 1.6 |
| mistral-7b/base | 23/24 (96%, CI 80–99) | 0/24 | 6/7 (86%, CI 49–97) | 22/31 (71%, CI 53–84) | 0.59 | 32.3 | 2.9 |
| mistral-7b/modelfile | 23/24 (96%, CI 80–99) | 0/24 | 3/7 (43%, CI 16–75) | 31/31 (100%, CI 89–100) | 0.751 | 27.7 | 3.0 |
| nemotron-e2b/base | 22/24 (92%, CI 74–98) | 2/24 | 7/7 (100%, CI 65–100) | 27/31 (87%, CI 71–95) | 0.977 | 16.3 | 1.0 |
| nemotron-e2b/base+rules | 23/24 (96%, CI 80–99) | 1/24 | 7/7 (100%, CI 65–100) | 31/31 (100%, CI 89–100) | 0.812 | 20.4 | 1.1 |
| nemotron-e2b/modelfile | 23/24 (96%, CI 80–99) | 1/24 | 7/7 (100%, CI 65–100) | 31/31 (100%, CI 89–100) | 0.815 | 19.3 | 0.5 |

## So sánh cặp trên cùng câu hỏi (hiệu = A − B; khoảng tin cậy 95% bootstrap ghép cặp; nếu khoảng chứa 0 thì KHÔNG khác biệt có ý nghĩa)

| A so với B | Δ đúng (có đáp án) | Δ từ chối đúng (ngoài tài liệu) | Δ đúng ngôn ngữ |
|---|---|---|---|
| qwen2.5-7b/modelfile vs qwen2.5-7b/base | -4.2 điểm % [-12.5, +0.0] | -14.3 điểm % [-42.9, +0.0] | +12.9 điểm % [+3.2, +25.8] ★ |
| qwen2.5-7b/modelfile vs qwen2.5-7b/base+rules | +0.0 điểm % [-12.5, +12.5] | -14.3 điểm % [-42.9, +0.0] | +0.0 điểm % [+0.0, +0.0] |
| qwen2.5-7b/base+rules vs qwen2.5-7b/base | -4.2 điểm % [-16.7, +8.3] | +0.0 điểm % [+0.0, +0.0] | +12.9 điểm % [+3.2, +25.8] ★ |
| llama3.1-8b/modelfile vs llama3.1-8b/base | -4.2 điểm % [-12.5, +0.0] | -14.3 điểm % [-42.9, +0.0] | +6.5 điểm % [+0.0, +16.1] |
| llama3.1-8b/modelfile vs llama3.1-8b/base+rules | +8.3 điểm % [+0.0, +20.8] | -14.3 điểm % [-42.9, +0.0] | +0.0 điểm % [+0.0, +0.0] |
| llama3.1-8b/base+rules vs llama3.1-8b/base | -12.5 điểm % [-29.2, +0.0] | +0.0 điểm % [+0.0, +0.0] | +6.5 điểm % [+0.0, +16.1] |
| mistral-7b/modelfile vs mistral-7b/base | +0.0 điểm % [-12.5, +12.5] | -42.9 điểm % [-85.7, -14.3] ★ | +29.0 điểm % [+12.9, +45.2] ★ |

★ = khác biệt có ý nghĩa thống kê (khoảng tin cậy không chứa 0).
\* Bám tài liệu = tỉ lệ từ nội dung (>=5 ký tự) của câu trả lời có mặt trong đoạn trích — chỉ là chỉ số gần đúng.
Đúng = có đáp án: không từ chối và khớp nhóm từ khóa; ngoài tài liệu: từ chối. Chỉ số từ khóa khá cứng nên có thể chấm sai một số câu trả lời đúng.
