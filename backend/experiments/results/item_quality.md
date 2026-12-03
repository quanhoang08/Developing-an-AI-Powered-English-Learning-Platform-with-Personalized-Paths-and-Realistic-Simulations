# Chất lượng câu hỏi nghe hiểu (solver độc lập: `llama3.1:8b`)

| Model sinh | lượt OK | câu hợp lệ | trích nguyên văn | đồng thuận solver | vị trí đáp án A/B/C/D | chi² (df=3) | thời gian sinh TB (s) |
|---|---|---|---|---|---|---|---|
| lumina-fast-gemma | 18/18 | 90/90 | 90/90 | 76/90 | 2/41/37/10 | 50.18 | 24.7 |
| qwen3:4b-instruct-2507-q4_K_M | 18/18 | 90/90 | 90/90 | 36/90 | 35/22/18/15 | 10.36 | 28.4 |
