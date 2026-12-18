# Thực nghiệm nhiều người dùng cùng lúc

Model: tra từ `nemotron-3.5-bolt:e2b-q4_K_M`, RAG `nemotron-3.5-bolt:e2b-q4_K_M`, Writing `nemotron-3.5-bolt:e2b-q4_K_M`, quiz `nemotron-3.5-bolt:e2b-q4_K_M`. 3 lượt mỗi tình huống; lượt đầu có thể gồm thời gian nạp model.

| Tình huống | Tổng TB (s) | Tổng lớn nhất (s) | Chậm nhất mỗi yêu cầu TB (s) | Lỗi |
|---|---|---|---|---|
| 1 người: tra từ | 1.9 | 2.3 | 1.9 | 0  |
| 1 người: chat RAG | 0.2 | 0.3 | 0.2 | 0  |
| 1 người: chấm Writing | 5.6 | 6.1 | 5.6 | 0  |
| 3 người cùng tra từ | 5.1 | 5.3 | 5.1 | 0  |
| 3 người cùng chấm Writing | 16.6 | 17.3 | 16.6 | 0  |
| 3 người hỗn hợp (tra từ + RAG + Writing) | 7.9 | 9.1 | 7.9 | 0  |
| 3 người hỗn hợp + 1 người sinh quiz | 18.8 | 24.0 | 18.8 | 0  |

Chi tiết từng loại yêu cầu (TB giây):

| Tình huống | lookup | rag | writing | quiz |
|---|---|---|---|---|
| 1 người: tra từ | 1.9 | - | - | - |
| 1 người: chat RAG | - | 0.2 | - | - |
| 1 người: chấm Writing | - | - | 5.6 | - |
| 3 người cùng tra từ | 4.9 | - | - | - |
| 3 người cùng chấm Writing | - | - | 15.7 | - |
| 3 người hỗn hợp (tra từ + RAG + Writing) | 4.3 | 0.7 | 7.9 | - |
| 3 người hỗn hợp + 1 người sinh quiz | 3.7 | 0.6 | 10.3 | 18.8 |
