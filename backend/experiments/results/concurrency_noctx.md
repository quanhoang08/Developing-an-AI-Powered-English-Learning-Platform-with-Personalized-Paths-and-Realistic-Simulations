# Thực nghiệm nhiều người dùng cùng lúc

Model: tra từ `nemotron-3.5-bolt:e2b-q4_K_M`, RAG `nemotron-3.5-bolt:e2b-q4_K_M`, Writing `nemotron-3.5-bolt:e2b-q4_K_M`, quiz `nemotron-3.5-bolt:e2b-q4_K_M`. 3 lượt mỗi tình huống; lượt đầu có thể gồm thời gian nạp model.

| Tình huống | Tổng TB (s) | Tổng lớn nhất (s) | Chậm nhất mỗi yêu cầu TB (s) | Lỗi |
|---|---|---|---|---|
| 1 người: tra từ | 2.2 | 2.5 | 2.2 | 0  |
| 1 người: chat RAG | 5.7 | 16.6 | 5.7 | 0  |
| 1 người: chấm Writing | 10.1 | 18.6 | 10.1 | 0  |
| 3 người cùng tra từ | 3.5 | 3.8 | 3.5 | 0  |
| 3 người cùng chấm Writing | 17.3 | 18.0 | 17.3 | 0  |
| 3 người hỗn hợp (tra từ + RAG + Writing) | 25.3 | 35.6 | 25.3 | 0  |
| 3 người hỗn hợp + 1 người sinh quiz (gemma) | 47.2 | 50.5 | 47.2 | 0  |

Chi tiết từng loại yêu cầu (TB giây):

| Tình huống | lookup | rag | writing | quiz |
|---|---|---|---|---|
| 1 người: tra từ | 2.2 | - | - | - |
| 1 người: chat RAG | - | 5.7 | - | - |
| 1 người: chấm Writing | - | - | 10.1 | - |
| 3 người cùng tra từ | 3.3 | - | - | - |
| 3 người cùng chấm Writing | - | - | 16.0 | - |
| 3 người hỗn hợp (tra từ + RAG + Writing) | 11.4 | 19.7 | 15.4 | - |
| 3 người hỗn hợp + 1 người sinh quiz (gemma) | 30.3 | 14.3 | 39.9 | 47.2 |
