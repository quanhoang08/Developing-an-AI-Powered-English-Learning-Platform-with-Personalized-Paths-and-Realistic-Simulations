# Chất lượng câu hỏi nghe hiểu (solver độc lập: `llama3.1:8b`)

| Model sinh | lượt OK | câu hợp lệ | trích nguyên văn | đồng thuận solver | vị trí đáp án A/B/C/D | chi² (df=3) | thời gian sinh TB (s) |
|---|---|---|---|---|---|---|---|
| nemotron-3.5-bolt:e2b-q4_K_M | 18/18 | 90/90 | 90/90 | 88/90 | 16/52/22/0 | 63.07 | 20.9 |
| lumina-fast-gemma | 17/18 | 85/85 | 78/85 | 71/85 | 3/31/40/11 | 41.64 | 28.5 |
