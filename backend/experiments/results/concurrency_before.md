# Thực nghiệm nhiều người dùng cùng lúc

Model: tra từ `nemotron-3.5-bolt:e2b-q4_K_M`, RAG `lumina-rag-nemotron`, Writing `nemotron-3.5-bolt:e2b-q4_K_M`, quiz `lumina-fast-gemma`. 3 lượt mỗi tình huống; lượt đầu có thể gồm thời gian nạp model.

| Tình huống | Tổng TB (s) | Tổng lớn nhất (s) | Chậm nhất mỗi yêu cầu TB (s) | Lỗi |
|---|---|---|---|---|
| 1 người: tra từ | 5.7 | 13.7 | 5.7 | 0  |
| 1 người: chat RAG | 5.0 | 14.6 | 5.0 | 0  |
| 1 người: chấm Writing | 10.2 | 20.8 | 10.2 | 0  |
| 3 người cùng tra từ | 3.4 | 4.2 | 3.4 | 0  |
| 3 người cùng chấm Writing | 17.4 | 18.8 | 17.4 | 0  |
| 3 người hỗn hợp (tra từ + RAG + Writing) | 26.7 | 31.5 | 26.7 | 0  |
| 3 người hỗn hợp + 1 người sinh quiz (gemma) | 64.1 | 79.3 | 64.1 | 0  |

Chi tiết từng loại yêu cầu (TB giây):

| Tình huống | lookup | rag | writing | quiz |
|---|---|---|---|---|
| 1 người: tra từ | 5.7 | - | - | - |
| 1 người: chat RAG | - | 5.0 | - | - |
| 1 người: chấm Writing | - | - | 10.2 | - |
| 3 người cùng tra từ | 3.2 | - | - | - |
| 3 người cùng chấm Writing | - | - | 16.7 | - |
| 3 người hỗn hợp (tra từ + RAG + Writing) | 18.6 | 14.8 | 22.6 | - |
| 3 người hỗn hợp + 1 người sinh quiz (gemma) | 27.2 | 43.7 | 18.7 | 64.1 |
