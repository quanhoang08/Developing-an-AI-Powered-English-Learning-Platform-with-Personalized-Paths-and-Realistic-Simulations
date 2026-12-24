# Thực nghiệm định lượng bổ sung (2026-10-13)

> Bổ sung cho `thuc_nghiem_rag_ollama.md` (RAG, model nhỏ cho tra từ/quiz). Mã và dữ liệu thô: `backend/experiments/` (`run_writing_eval.py`, `writing_eval_set.json`, `run_structure_eval.py`, `results/`). Máy: RTX 4050 Laptop 6 GB, Ollama, mô hình lượng tử hóa 4 bit.

## ⚠️ Điều phải nói rõ khi đưa vào báo cáo

- **Cả hai bộ dữ liệu dưới đây do trợ lý AI (Claude) soạn, không phải bài của người học thật và không phải do giám khảo chấm.** Bộ 12 bài Writing có mức A2/B1/B2/C1 do người soạn *gán* theo độ phức tạp cú pháp/vốn từ/mật độ lỗi; bộ 40 câu cấu trúc câu được gán nhãn bởi chính người viết câu. Vì vậy các số liệu chỉ đo **độ ổn định và độ phân biệt** của bộ chấm, KHÔNG đo độ chính xác tuyệt đối so với giám khảo thật. Nếu có thể, nhờ giảng viên/giáo viên tiếng Anh chấm lại 12 bài (hoặc gán lại mức) để có chuẩn con người.
- Khi chạy lần đầu, 2 câu của bộ cấu trúc câu bị gán thiếu nhãn "bị động"; đã rà các dương tính giả, sửa nhãn và ghi lại điều này ngay trong `results/structure_eval.md` — báo cáo nên ghi trung thực việc nhãn được sửa sau lần chạy đầu.
- Các lần chạy diễn ra cùng lúc với job dựng ngân hàng đề (cũng dùng Ollama/GPU) nên cột "giây/bài" bị nhiễu; chỉ so sánh chất lượng, không so sánh tốc độ.

## 1. Bộ đếm cấu trúc câu bằng luật (không LLM) — `app/utils/text_metrics.sentence_structures`

40 câu (14 đơn, 10 ghép, 10 phức, 6 ghép-phức; có câu hỏi, bị động, quan hệ, điều kiện). Kết quả (`results/structure_eval.md`):

| Chỉ số | Kết quả |
|---|---|
| Độ chính xác loại câu | **38/40 (95%)** |
| Recall: đơn / ghép / phức / ghép-phức | 100% / 90% / 90% / 100% |
| Điều kiện, quan hệ (who/which/whose), câu hỏi | precision 100%, recall 100% |
| Bị động | recall 100%, **precision 62%** (5 đúng, 3 sai) |

Lỗi thật của luật (đáng nêu trong phần hạn chế):
1. *"She said that she was tired."* → luật coi là câu đơn (không nhận mệnh đề `that`).
2. *"Prices rose sharply and the government acted quickly."* → bỏ sót câu ghép khi chủ ngữ thứ hai là cụm danh từ và động từ không phải trợ động từ.
3. Tính từ phân từ như *"tired"* (*"He is tired"*, *"he was tired"*) bị nhận nhầm là bị động — nguyên nhân của 3/8 dương tính giả.

Kết luận: dùng được làm chỉ báo thô độ đa dạng cấu trúc (đúng với ghi chú `ponytail` trong mã), không nên dùng để chấm điểm.

## 2. Bộ chấm Writing (`llm_service.grade_open_essay`, rubric 4 tiêu chí kiểu IELTS Task 2)

Thiết kế: 12 bài (3 đề × 4 mức), mỗi bài chấm 3 lần ở cùng cấu hình thật của ứng dụng (chỉ đổi `ollama_model_name`). Chỉ số: Spearman giữa mức gán và điểm tổng; số nhóm (đề, lần chạy) mà điểm tăng đúng thứ tự A2<B1<B2<C1; SD điểm giữa các lần chạy lặp cùng một bài; độ khớp nhãn CEFR.

### 2.1 Qwen 2.5 7B (mô hình mặc định) — `results/writing_eval.md`

| Chỉ số | Kết quả |
|---|---|
| Số lần gọi (lỗi) | 36 (2 lỗi, chưa phân loại nguyên nhân) |
| Spearman (mức gán, điểm tổng) | **0,89** |
| Điểm tăng đúng thứ tự A2<B1<B2<C1 | nghiêm ngặt 4/7 nhóm; không giảm 5/7 nhóm |
| Độ ổn định giữa lần chạy lặp | SD trung bình **2,3 điểm** (biên độ trung bình 5,3 điểm / 100) |
| Nhãn CEFR đúng chính xác / lệch ≤ 1 mức | **32% / 94%** |
| Điểm trung bình theo mức gán A2 / B1 / B2 / C1 | **57,7 / 75,9 / 83,8 / 85,0** |

Đọc kết quả:
- **Xếp hạng tốt, hiệu chuẩn kém.** Bộ chấm phân biệt rõ A2 với B1/B2 (Spearman 0,89, SD thấp) nhưng **chấm quá dễ**: bài A2 (có nhiều lỗi ngữ pháp rõ) vẫn được ~58/100, còn B2 và C1 gần như không phân biệt (83,8 so với 85,0) → hiệu ứng trần ở nhóm điểm cao.
- Nhãn CEFR chỉ đúng chính xác 32%; chấp nhận lệch một mức mới đạt 94%. Vì vậy nhãn CEFR/band mà ứng dụng hiện hiển thị chỉ nên coi là ước lượng (khớp với cách báo cáo mô tả band IELTS/CEFR là "ước lượng").
- Độ lệch giữa các lần chấm lặp nhỏ (≈2 điểm) → chấm lại cùng một bài không đổi kết quả đáng kể ở nhiệt độ mặc định.

### 2.2 Llama 3.1 8B (mô hình chấm riêng `OLLAMA_JUDGE_MODEL_NAME`) so với Qwen 2.5 7B — cùng bộ bài, cùng 3 lần chạy

| Chỉ số | Qwen 2.5 7B (đang dùng chấm Writing) | Llama 3.1 8B |
|---|---|---|
| Số lần gọi (lỗi) | 36 (2) | 36 (0) |
| Spearman | 0,89 | **0,94** |
| Tăng đúng thứ tự A2<B1<B2<C1 (nghiêm ngặt) | 4/7 nhóm | **8/9 nhóm** |
| SD giữa lần chạy lặp / biên độ | **2,3** / **5,3** | 5,1 / 12,2 |
| Nhãn CEFR đúng chính xác / lệch ≤ 1 mức | 32% / 94% | **61% / 100%** |
| Điểm TB A2 / B1 / B2 / C1 | 57,7 / 75,9 / 83,8 / 85,0 | **30,7 / 54,2 / 80,9 / 87,8** |

Thêm **Gemma 3 4B** (model 3,4 GB, vừa trọn GPU 6 GB), cùng bộ bài và 3 lần chạy: 36 lần gọi (2 lỗi), Spearman **0,94**, tăng đúng thứ tự nghiêm ngặt 5/8 nhóm (không giảm 8/8), SD giữa lần chạy lặp chỉ **0,6** (biên độ 1,3 — ổn định nhất), nhãn CEFR đúng chính xác **74%** và lệch ≤ 1 mức **100%**, điểm trung bình A2 / B1 / B2 / C1 = 51,6 / 67,4 / 78,7 / 81,2 (bài A2 vẫn được hơi cao và B2/C1 ít tách nhau). Cột "giây/bài" 63 giây bị nhiễu vì chạy cùng job dựng đề trên GPU, không dùng để so tốc độ.

Thêm **Qwen3 4B instruct-2507** (2,5 GB): 36 lần gọi (2 lỗi), Spearman **0,97** (cao nhất), tăng đúng thứ tự nghiêm ngặt **7/7** nhóm, SD 2,7 (biên độ 6,2), nhãn CEFR đúng chính xác 68% và lệch ≤ 1 mức 100%, điểm trung bình A2 / B1 / B2 / C1 = **39,3 / 63,3 / 85,1 / 91,0** (tách mức rõ nhất, hiệu chuẩn tốt hơn Qwen 2.5 7B).

Đọc kết quả: Llama phân biệt mức tốt hơn rõ (bài A2 ~31 điểm thay vì ~58, B2 và C1 tách được; CEFR chính xác gần gấp đôi, không lỗi), nhưng kém ổn định hơn giữa các lần chấm lặp (SD 5,1 so với 2,3). Hiện `grade_open_essay` dùng mô hình mặc định (Qwen) chứ không dùng mô hình chấm riêng; đổi sang Llama là một thay đổi nhỏ nhưng làm model luân phiên trong 6 GB GPU (Llama 8B chỉ nằm ~57% trên GPU), nên chưa đổi — xem quyết định ở cuối tài liệu này. Giới hạn như mục đầu: bộ bài do AI soạn và gán mức.

## 3. Cải thiện Ollama trên GPU 6 GB — thử hai model 4B mới

Bối cảnh: model 7B (5,8 GB khi nạp) chỉ nằm ~70% trên GPU, phần còn lại phải chạy bằng CPU nên chậm (tra từ ~10 giây, quiz ~21 giây theo `small_model.md`). Hướng thử: model ~4B vừa trọn GPU (gemma3:4b 3,4 GB; qwen3:4b-instruct-2507 2,5 GB), dùng đúng bộ benchmark đã có (tra từ 40 ca × 2 lần, quiz thích ứng 13 kịch bản, chấm Writing 12 bài × 3 lần). Tiêu chí quyết định đổi model mặc định: **không kém Qwen 7B về chất lượng** (tra từ nghĩa đúng ≥ 79%, quiz đủ số câu ≥ 92%, Writing Spearman ≥ 0,85) và nhanh hơn rõ rệt.

*(Kết quả điền ở mục 4.)*

## 4. Kết quả chạy model mới

Cùng bộ benchmark `run_small_model.py` đã dùng ở `thuc_nghiem_rag_ollama.md` (tra từ 40 ca × 2 lần; quiz thích ứng 13 kịch bản), thêm hai model 4B. Số liệu thô: `backend/experiments/results/small_model/`, bảng đầy đủ `results/small_model.md`.

| Chỉ số | Qwen 2.5 7B (mặc định) | Gemma3 4B | Qwen3 4B instruct |
|---|---|---|---|
| Tra từ: lượt thành công | **100%** | 49% | 89% |
| Tra từ: nghĩa đầu tiên đúng (trên 80 lượt) | **79%** | 44% | 71% |
| Tra từ: từ đa nghĩa đúng | **66%** | 38% | 66% |
| Tra từ: thời gian TB / p95 (giây) | **9,9 / 13,9** | 33,8 / 86,3 | 35,2 / 120,1 |
| Quiz: đủ số câu yêu cầu | 92% | **100%** | 85% |
| Quiz: lựa chọn không trùng nhau | **98%** | 84% | 90% |
| Quiz: đáp án khớp mô hình 7B chấm | **88%** | 78% | 43% |
| Quiz: thời gian TB (giây) | 20,8 | 74,2 | **11,3** |
| Chấm Writing: Spearman / CEFR đúng chính xác | 0,89 / 32% | 0,94 / 74% | **0,97** / 68% |

**Kết luận: giữ Qwen 2.5 7B làm mô hình mặc định cho tra từ và quiz; chưa đổi.**
- Tra từ: không model 4B nào đạt Qwen 7B. Gemma3 chỉ thành công 49% (nhiều lượt hết thời gian chờ hoặc "ai_unavailable"); Qwen3 đạt 71% nhưng vẫn có lượt hết thời gian chờ.
- Quiz: Qwen3 4B nhanh nhất (11 giây) nhưng đáp án chỉ khớp bộ chấm 43% và đáp án đúng dồn vào vị trí A (24/49), nên chất lượng câu hỏi đáng ngờ. Gemma3 đủ câu 100% nhưng đáp án khớp chỉ 78% và rất chậm trong lần đo này.
- Điểm sáng duy nhất: **chấm Writing** — Qwen3 4B và Gemma3 4B xếp hạng bài tốt hơn Qwen 7B (mục 2). Đây là ứng viên thay model cho riêng tác vụ Writing, cần đo thêm (nhất là độ ổn định, vì mỗi model có 2/36 lần lỗi).

**Giới hạn quan trọng — không dùng cột thời gian và tỉ lệ thành công của tra từ để kết luận cuối:** trong lúc chạy, GPU còn bị chia với job dựng ngân hàng đề TOEIC (cũng gọi Ollama), nên các lượt hết thời gian chờ 120 giây và thời gian trung bình của hai model 4B bị thổi phồng (Gemma3 74 giây cho quiz so với 8–11 giây ở model cùng cỡ khi GPU rảnh). Cột chất lượng của các lượt thành công đáng tin hơn. Muốn có phép so sánh sạch phải dừng job dựng đề rồi chạy lại. Ngoài ra, bộ chấm đáp án quiz ("khớp mô hình 7B") do chính Qwen 7B làm nên thiên lệch có lợi cho 7B (hạn chế đã nêu ở báo cáo mục 6.3.5).

## 3. Kiểm chứng lại trên dữ liệu thật (2026-10-13)

Hai bộ tự soạn ở trên được thay/bổ sung bằng dữ liệu của bên thứ ba. **Kết quả thật kém hơn nhiều so với bộ AI tự soạn; các số 95% (cấu trúc câu) và Spearman 0,97 (Writing) ở trên không nên dùng làm kết luận chính.**

### 3.1 Cấu trúc câu — Universal Dependencies English-EWT (CC BY-SA 4.0), `experiments/run_structure_eval_ud.py`
993 câu thật. Nhãn đơn/ghép/phức/ghép-phức được **suy ra bằng luật** từ cây cú pháp do người chú thích (người không gán trực tiếp loại câu). Kết quả (`results/structure_eval_ud.md`): đúng **75%** (740/993); recall câu đơn 93%, ghép 68%, **phức 41%**, ghép-phức 41%; mệnh đề quan hệ recall 30%, bị động precision 86%/recall 70%, điều kiện và câu hỏi tốt. Lỗi chính: bỏ sót mệnh đề `that` và mệnh đề quan hệ trong câu dài. Kết luận "chỉ báo thô, không dùng để chấm điểm" vẫn đúng và nên nhấn mạnh hơn.

### 3.2 Chấm Writing — bài thật của người học, Cambridge English Write & Improve (BEA-2019), `experiments/make_bea_set.py`
40 bài (10 bài/mức A2, B1, B2, C1; 120–300 từ; seed 42), mức CEFR do người chú thích của Cambridge gán. Model: qwen3:4b-instruct-2507 (model Writing hiện tại), 1 lần chạy, `results/writing_eval_bea.md`:

| Chỉ số | Bộ AI tự soạn (mục 2) | Bài thật BEA |
|---|---|---|
| Spearman (mức, điểm) | 0,97 | **0,37** |
| Điểm TB A2/B1/B2/C1 | tách rõ | 48 / 53 / 53 / 56 |
| CEFR đúng / ±1 mức | - | 29% / 74% |
| Lỗi | - | 2/40 (1 hết thời gian chờ) |

So sánh 3 model trên cùng 40 bài thật (1 lần chạy mỗi model):

| Model | Spearman | CEFR đúng | CEFR ±1 mức | Điểm TB A2/B1/B2/C1 | Lỗi |
|---|---|---|---|---|---|
| qwen3:4b-instruct-2507 | 0,37 | 29% | 74% | 48 / 53 / 53 / 56 | 2 |
| qwen2.5:7b-instruct | 0,33 | 22% | 82% | 62 / 66 / 65 / 70 | 0 |
| llama3.1:8b | 0,27 | 23% | 77% | 43 / 45 / 51 / 53 | 1 |

Cả ba đều chỉ xếp hạng yếu (Spearman 0,27–0,37), chênh nhau nằm trong sai số của mẫu 40 bài nên **không kết luận được model nào chấm tốt hơn**; thứ hạng khác hẳn bộ AI tự soạn (Qwen3 > Llama > Qwen 7B). Điểm tuyệt đối khác nhau nhiều (Qwen 7B chấm cao hơn ~15 điểm) nhưng chênh giữa các mức đều nhỏ.

**Độ ổn định trên bài thật (Qwen3 4B, 3 lần chạy lặp × 40 bài, chạy riêng một lượt sau các lượt 1-lần ở trên; `--repeats 3`):** 120 lần gọi, 9 lỗi (cả 9 là `ollama_timeout`). Spearman gộp 0,31, nhưng **từng lượt chạy rất khác nhau: 0,27 / 0,17 / 0,48**; lượt 1-lần trước đó cho 0,37, nên con số 0,37 ở bảng trên chỉ là một mẫu trong khoảng này. Độ lệch chuẩn điểm giữa các lần chấm lặp cùng một bài trung bình **3,6–3,9 điểm** (33 bài có đủ 3 điểm), biên độ trung bình 8,7 điểm; 10/33 bài chênh từ 10 điểm trở lên, lớn nhất 35 điểm. CEFR đúng 26%, sai không quá một mức 69%. Điểm TB A2/B1/B2/C1 = 48 / 52 / 57 / 55 (B2 > C1). Tức là Qwen3 4B kém ổn định hơn trên bài thật so với số SD 2,3 của Qwen 7B trên bộ AI tự soạn (mục 2.1), và chênh lệch giữa các model ở bảng 3 model trên (Spearman 0,27–0,37) nhỏ hơn dao động giữa các lần chạy của chính một model. Hai model còn lại chưa chạy lặp.

Bộ chấm phân biệt thô được bài yếu và bài mạnh nhưng gần như không tách B1/B2/C1 trên bài thật; có bài B2 bị chấm 5 điểm. Giới hạn: đề gốc không có trong dữ liệu nên dùng một đề chung (tiêu chí bám đề bị ảnh hưởng); bài là thư/truyện/ý kiến chứ không chỉ Task 2; chỉ 1 lần chạy, 1 model; dữ liệu BEA chỉ dùng phi thương mại, không đưa vào repo (đã `.gitignore`).

### 3.3 Slang — xem `docs/doi_chieu_slang_tu_dien.md`
42/80 cụm đối chiếu được với Oxford Learner's Dictionaries/Wiktionary; Cambridge và Merriam-Webster chặn truy cập tự động nên chưa kiểm chứng phần còn lại.

### 3.4 Tốc độ model — đo sạch (2026-10-13)
Đo bằng bộ đếm thời gian của chính Ollama (`/api/generate`, `temperature 0`, 200 token sinh, 1 bài BEA cố định làm prompt, 1 lần nguội + 5 lần nóng mỗi model). Trước **mỗi** lần gọi: GPU 0% và không có model nào khác đang nạp (đã dỡ hết model trước mỗi lượt). Một job Gemini của phiên khác vẫn chạy nên không dùng GPU; Epic Games Launcher có mặt trên GPU nhưng ở 0%.

| Model | Nạp nguội (s) | Tốc độ sinh, trung vị 5 lần nóng (token/s) | Khoảng | Prompt (token/s) | VRAM / kích thước (GB) |
|---|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | 13.9 (nạp 6.8) | 41.0 | 38.9–41.8 | 2498 | 4.25 / 5.35 |
| gemma3:4b | 15.6 (nạp 9.0) | 46.5 | 45.4–48.3 | 985 | 3.18 / 4.02 |
| qwen2.5:7b-instruct-q4_K_M | 22.3 (nạp 9.9) | 20.0 | 16.3–20.5 | 1933 | 4.09 / 5.83 |

Đọc kết quả: Gemma3 4B nhanh hơn Qwen3 4B khoảng 12%, cả hai nhanh gấp đôi Qwen 2.5 7B (7B không nằm trọn trong GPU 6 GB). Chênh nhau giữa các lần nóng nhỏ (trừ một lần 16,3 token/s của Qwen 7B). Thời gian 40–50 giây/bài trong bảng BEA ở mục 3.2 **không phải tốc độ model**: gọi `grade_open_essay` thật mất 49,5 giây cho một bài trong khi sinh 200 token chỉ mất ~7 giây; nguyên nhân chưa được đo (nhiều khả năng đầu ra chấm điểm dài hơn 200 token và/hoặc có gọi lặp; chưa kiểm số token thực tế) (cột "Giây/bài" ở mục 3.2 cần bỏ qua).

### 3.5 Xác nhận đường chấm Writing thật dùng Qwen3
Gọi `llm_service.grade_open_essay` trong container api **không ghi đè cấu hình**: `ollama_writing_model_name = qwen3:4b-instruct-2507-q4_K_M`, `ollama_model_name = qwen2.5:7b-instruct-q4_K_M`. Trong lúc gọi, `/api/ps` của Ollama chỉ thấy `qwen3:4b-instruct-2507-q4_K_M` được nạp (49,5 giây, điểm 55, CEFR B1). Lưu ý: đây chỉ xác nhận cho cấu hình mặc định hiện tại, không xác nhận cho môi trường khác ghi đè `OLLAMA_WRITING_MODEL_NAME`.

## 4. Chất lượng câu hỏi nghe hiểu do model local sinh (2026-11-22) — `experiments/run_item_quality.py`

Cách đo: 6 transcript viết tay (hội thoại/thông báo kiểu TOEIC), mỗi transcript sinh 5 câu bằng đúng prompt `generate_listening_questions` ở dạng THÔ (chưa kiểm chứng, chưa xáo lựa chọn); solver độc lập là `llama3.1:8b` (khác họ cả hai model sinh). Kết quả thô: `results/item_quality.jsonl`, bảng: `results/item_quality.md`.

| Model sinh | câu hợp lệ | trích căn cứ nguyên văn | đồng thuận solver | vị trí đáp án A/B/C/D | chi² (df=3, ngưỡng 7.815) |
|---|---|---|---|---|---|
| lumina-fast-gemma | 30/30 | 30/30 | 24/30 (80%) | 0/17/9/4 | 21.47 (lệch có ý nghĩa) |
| qwen3:4b-instruct-2507 | 30/30 | 30/30 | 10/30 (33%) | 11/7/6/6 | 2.27 (đều) |

Phát hiện: (1) gemma không bao giờ đặt đáp án ở vị trí A và dồn vào B, nên người học đoán B sẽ đúng 57% — đã sửa bằng `_shuffle_key` trong `llm_service._verified_mcq` (xáo lựa chọn sau kiểm chứng, có test). (2) Qwen3 đồng thuận thấp với solver llama (33%): chưa thể kết luận câu sai khoá hay solver yếu, cần người chấm mẫu; vì vậy gemma vẫn là model sinh mặc định. (3) Cột thời gian KHÔNG dùng để kết luận: ba model (gemma, qwen3, llama) thay nhau nạp trên GPU 6 GB nên mỗi lượt gồm 6–10 giây nạp model. Hạn chế: solver là LLM chứ không phải người học, chỉ 6 transcript, 1 lần chạy, chưa có khoảng tin cậy.

### 4.1 Chạy lại 3 lần (n = 90 câu mỗi model, 18 lượt)

| Model sinh | câu hợp lệ | trích nguyên văn | đồng thuận solver (khoảng tin cậy Wilson 95%) | vị trí đáp án A/B/C/D | chi² (df=3) |
|---|---|---|---|---|---|
| lumina-fast-gemma | 90/90 | 90/90 | 76/90 = 84% (76–91%) | 2/41/37/10 | 50.18 |
| qwen3:4b-instruct-2507 | 90/90 | 90/90 | 36/90 = 40% (30–50%) | 35/22/18/15 | 10.36 |

Cả hai model đều lệch vị trí đáp án có ý nghĩa (chi² > 7.815), gemma nặng hơn nhiều; `_shuffle_key` xử lý cho cả hai. Gemma đồng thuận với solver cao hơn rõ rệt (hai khoảng tin cậy không chồng nhau). Vẫn là đồng thuận với một LLM chứ không phải độ đúng tuyệt đối; thời gian bị nhiễu do nạp model nên không dùng.

### 4.2 Thử đổi thứ tự trường trong schema: viết `evidence_quote` trước khi chọn đáp án (bị loại)

Giả thuyết: buộc model trích căn cứ trước rồi mới chọn đáp án sẽ làm đúng khoá hơn. Kết quả gemma, cùng bộ 6 transcript × 3 lần (`results/item_quality_evfirst.*`): 16/18 lượt OK (baseline 18/18), đồng thuận solver 62/80 = 77,5% (baseline 76/90 = 84%), vị trí đáp án vẫn lệch (chi² 45,5). Không cải thiện, thậm chí kém hơn và tăng lỗi JSON, nên giữ schema gốc. Đây là kết quả âm, nên ghi vào báo cáo như một giả thuyết đã kiểm và bị bác bỏ (cỡ mẫu nhỏ, chưa kiểm định thống kê giữa hai biến thể).

## 5. Chấm tay mù 30 câu: độ tin cậy của khoá đáp án và của solver (2026-11-23) — `experiments/grading_sheet.py`

Cách làm: gemma sinh 60 câu thô (6 transcript × 2 lần); solver `llama3.1:8b` giải; lấy mẫu 30 câu (toàn bộ 6 câu solver không đồng ý + 24 câu solver đồng ý, xáo trộn); một người chấm (tác giả) chọn đáp án đúng A–D, hoặc X nếu không có/hơn một đáp án đúng, KHÔNG biết khoá sinh hay ý kiến solver. Dữ liệu: `results/grading_key.json`, `results/grading_answers.txt`.

| Chỉ số | Kết quả |
|---|---|
| Khoá sinh trùng người chấm trong 24 câu solver giữ lại | 21/24 = 87,5% |
| Khoá sinh trùng người chấm trong 6 câu solver loại | 1/6 (5 câu sai khoá thật, 1 câu bị loại nhầm) |
| Độ nhạy của solver (giữ câu đúng) | 0,95 (21/22) |
| Độ đặc hiệu của solver (loại câu sai) | 0,62 (5/8) |
| Cohen's kappa (solver, người) | 0,63 |

Ước lượng tỉ lệ đúng khoá toàn bộ 60 câu, giả định 24 câu đồng ý là mẫu đại diện của 54 câu đồng ý: (54 × 0,875 + 1) / 60 ≈ 80% trước lọc, 87,5% sau lọc. Vậy bước kiểm chứng `_verified_mcq` nâng tỉ lệ đúng khoá khoảng 7 điểm phần trăm, đổi lại loại nhầm khoảng 1/22 câu đúng; còn khoảng 1/8 câu sau lọc vẫn sai khoá (3/24).

Lưu ý khi ghi vào báo cáo: (1) một người chấm, không có độ đồng thuận giữa người chấm; (2) mẫu nhỏ (chỉ 8 câu sai khoá) nên độ đặc hiệu có khoảng tin cậy rộng (≈ 0,31–0,86 theo Wilson); (3) người chấm đánh X cho 5 câu, nên "sai khoá" gồm cả câu mơ hồ; (4) phiếu đã được người chấm sửa lỗi nhập (câu 2 = B, câu 21 = C).

## 6. Đo bước kiểm chứng `_verified_mcq` trên đường chạy thật (2026-11-23) — `experiments/verify_cost.py`

Cách đo: gọi `generate_listening_questions` thật (sinh 7 câu, giữ 5) trên 6 transcript × 3 lần = 18 lượt; giai đoạn sinh chỉ chạy gemma nên thời gian không dính phí nạp model; sau đó solver ĐỘC LẬP `llama3.1:8b` chấm 5 câu đầu của 7 (nếu không kiểm chứng) và các câu được trả về (nếu có kiểm chứng). Kết quả: `results/verify_cost.md`, `results/verify_cost.jsonl`.

| Chỉ số | Giá trị |
|---|---|
| Thời gian sinh TB | 35,4 s |
| Thời gian kiểm chứng TB | 7,9 s (+22%) |
| Rơi về bản chưa kiểm chứng | 0/18 |
| Câu sinh dư bị loại TB | 1,9 / lượt |
| Đồng thuận solver độc lập TRƯỚC lọc | 76/90 = 84% |
| Đồng thuận solver độc lập SAU lọc | 83/88 = 94% |

Kết luận: kiểm chứng tốn thêm ~8 giây (+22%) và nâng đồng thuận với solver độc lập từ 84% lên 94% (so hai tỉ lệ độc lập xấp xỉ z ≈ 2,1, p ≈ 0,04; hai mẫu thực ra ghép cặp theo lượt nên chỉ mang tính tham khảo). Kết hợp mục 5 (chấm tay: solver giữ 87,5% đúng khoá, loại nhầm ~1/22 câu đúng), bước này là đánh đổi có lợi cho chất lượng đề nghe.

Lưu ý: (1) 35 giây cho một lần sinh chậm hơn hẳn số đo cũ ở mục 3.4 (3–4 giây cho 1–2 luồng), có thể do GPU đang bị tranh với tiến trình khác hoặc Ollama chạy `NUM_PARALLEL=1` nên hai nửa bị xếp hàng — cần đo lại khi máy rảnh trước khi dùng con số tốc độ; (2) 2/18 lượt trả về dưới 5 câu sau lọc (88 thay vì 90); (3) đồng thuận với solver LLM chỉ là đại diện cho độ đúng khoá, xem mục 5 để biết độ tin cậy của solver.

### 6.1 Đo lại tốc độ sinh khi máy rảnh và kiểm tra `OLLAMA_NUM_PARALLEL` (2026-11-23)

Máy rảnh (GPU 0%, VRAM trống 8 MiB), cùng 12 payload thật của `generate_listening_questions` (6 bài × 2 nửa chạy song song, gemma tùy biến), gửi thẳng tới Ollama bằng HTTP.

| Cấu hình | Thời gian sinh 7 câu (TB) | Tốc độ giải mã | Model trên GPU |
|---|---|---|---|
| `OLLAMA_NUM_PARALLEL=4` (cấu hình máy) | 15,4 s | 36,9 tok/s | 3,19 / 4,04 GB (~79%) |
| `OLLAMA_NUM_PARALLEL=2` (Ollama phụ, `127.0.0.1:11435`) | 17,2 s | 36,7 tok/s | 3,06 / 3,06 GB (100%) |

Kết luận: (1) số 35 giây ở mục 6 là do máy bận; khi rảnh còn ~15–17 giây. (2) Giả thuyết "NUM_PARALLEL=4 đẩy model sang CPU làm chậm" bị bác bỏ: với giá trị 2 model nằm hẳn trên GPU nhưng tốc độ giải mã gần như y hệt (36,7 so với 36,9 tok/s), nên không nên đổi cấu hình. (3) Thời gian chủ yếu quyết định bởi số token sinh (~600 token mỗi nửa), tức đòn bẩy thật là rút ngắn đầu ra (ví dụ `trap_note` ngắn hơn), không phải cấu hình Ollama. Hạn chế: mỗi cấu hình đo 1 lần, 12 lượt; có vài phản hồi HTTP 500 (hai lượt ở cấu hình 4, ba lượt ở cấu hình 2) bị bỏ qua nên thời gian là của các lượt thành công; chưa tìm nguyên nhân lỗi 500 (app có thử lại 1 lần).

### 6.2 Tách `trap_note` thành giai đoạn riêng sau kiểm chứng (2026-11-24) — `experiments/run_e2e_listening.py`

Phân bổ số ký tự đầu ra của một câu nghe (gemma, 21 câu): `trap_note` 40%, lựa chọn 32%, `evidence_quote` 14%, câu hỏi 14%. Đổi cách sinh: giai đoạn 1 sinh phần lõi (không `trap_note`) rồi kiểm chứng đáp án; giai đoạn 2 viết `trap_note` cho các câu đã được giữ, dựa trên đáp án đã kiểm chứng (2 lời gọi song song, lỗi thì dùng câu căn cứ làm ghi chú dự phòng).

Đo end-to-end khi máy rảnh, 6 transcript × 3 lần = 18 lượt:

| Chỉ số | Kết quả |
|---|---|
| Thời gian tổng TB / trung vị / lớn nhất | 24,6 s / 23,0 s / 39,7 s |
| Mốc cũ (sinh 16,8 s + kiểm chứng 7,9 s, mục 6 và 6.1) | ≈ 24,7 s |
| `trap_note` không dùng "option N" | 85/85 |
| `trap_note` không phải bản dự phòng | 85/85 |
| `trap_note` nhắc đúng chữ một lựa chọn sai | 36/85 (42%) |

Kết luận: tổng thời gian KHÔNG đổi (24,6 so với ≈24,7 s) vì bước viết ghi chú bù đúng phần token đã bỏ ở giai đoạn 1; lợi ích là chất lượng (ghi chú bám đáp án đã kiểm chứng, không tốn token cho câu bị loại). Chưa có bằng chứng định lượng rằng ghi chú mới TỐT HƠN ghi chú cũ: chỉ số "nhắc đúng chữ lựa chọn sai" là thước đo khắt khe (ghi chú diễn đạt lại vẫn bị tính trượt) và chưa đo trên bản cũ để so. Một lần chạy đầu bị nhiễu (tổng 82 s do máy bận) nên bị loại. Hướng giảm thời gian thật: trả đề ngay sau kiểm chứng và viết `trap_note` nền (ước tính chờ còn ≈18 s), cần sửa luồng lưu bài.

### 6.3 Ghi chú chạy nền có làm chậm việc khác không? Đo qua API web thật (2026-11-24)

Cách đo: tài khoản test mới đăng ký, upload `chat_demo.docx`, tạo podcast, rồi gọi đúng các endpoint web dùng (`POST /api/writing/submissions` + `/submit` cho chấm Writing, `POST /api/listening/podcasts/{id}/comprehension` cho đề nghe). Mỗi lượt bắt đầu bằng gỡ mọi model rồi nạp gemma (như người học vừa làm xong đề nghe) và đo thời gian chấm Writing trong ba tình huống, mỗi tình huống 3 lượt.

| Tình huống | Thời gian chấm Writing (s) | TB |
|---|---|---|
| A: chỉ chấm bài | 32,6 / 61,0 / 72,2 | 55,3 |
| B: chấm bài lúc 2 lời gọi gemma giống việc viết ghi chú đang chạy | 24,4 / 64,2 / 34,7 | 41,1 |
| C: chấm bài lúc cả đề nghe đang được tạo qua web | 68,1 / 41,4 / lỗi 504 `ollama_timeout` | 54,8 (2 lượt) |

Kết luận: (1) tải ghi chú nền KHÔNG cho thấy làm chậm chấm bài (B không chậm hơn A), nhưng sai khác giữa các lượt (A dao động 33–72 s dù không có tải nào khác) lớn hơn nhiều so với hiệu ứng cần phát hiện, nên với n = 3 chỉ loại trừ được ảnh hưởng lớn (cỡ gấp đôi trở lên), không chứng minh là không ảnh hưởng. (2) Khi cả đề nghe chạy cùng lúc (tình huống C, nặng hơn nhiều so với ghi chú), một trong ba lượt chấm bị quá thời gian chờ của app (504). (3) Phát hiện phụ: chấm Writing qua web mất 26–72 s và rất dao động, cần điều tra riêng (nghi do nạp model qwen3 sau gemma và độ dài đầu ra). Hạn chế: tải ghi chú ở tình huống B được mô phỏng bằng lời gọi Ollama trực tiếp vì tính năng chạy nền chưa được cài; một lần chạy trước đó bị dừng giữa chừng vì 504 nên đã chạy lại.

### 6.4 Vì sao chấm Writing chậm và thử giới hạn số `insights` (2026-11-24)

Chẩn đoán từ log Ollama của các lần chấm qua web: tốc độ giải mã ổn định 30–37 token/giây nhưng số token sinh ra cho cùng một bài dao động 440–1877 (gấp ~4 lần), cộng thời gian nạp qwen3 sau gemma 9–36 giây. Một lần nạp lạnh còn mất 66 giây khi máy chỉ còn 1,5 GB RAM trống trên 15,7 GB (file model bị đẩy khỏi bộ nhớ đệm), vượt giới hạn chờ 120 giây của app và làm cả đợt chạy đầu hết thời gian chờ. Điều kiện RAM của máy phải được ghi cùng mọi số đo thời gian.

Thử nghiệm: đổi prompt chấm sang "3–5 gợi ý quan trọng nhất, mỗi gợi ý mô tả một câu" và `maxItems: 5` cho `insights` (`llm_service.grade_open_essay`); chạy lại đúng bộ 12 bài × 3 lần với qwen3 (`run_writing_eval.py --tag _capped`), so với bản gốc:

| | Gốc | Giới hạn insights |
|---|---|---|
| Lượt lỗi (quá 120 s) | 2/36 | 1/36 |
| Spearman (mức gán so với điểm) | 0,97 | 0,95 |
| Tăng nghiêm ngặt A2<B1<B2<C1 | 7/7 | 7/8 |
| CEFR đúng / ±1 mức | 68% / 100% | 69% / 100% |
| Điểm TB A2 / B1 / B2 / C1 | 39,3 / 63,3 / 85,1 / 91,0 | 40,1 / 64,9 / 86,2 / 92,2 |
| Số insight TB / lớn nhất | 5,0 / 9 | 4,6 / 5 |
| Giây mỗi bài: TB / trung vị | 49,1 / 41,5 | 45,3 / 37,0 |

Kết luận: chất lượng chấm không đổi trong phạm vi nhiễu (Spearman 0,97 → 0,95 với cùng 36 lần gọi, CEFR gần như y hệt), thời gian giảm khoảng 8–11% và `insights` gọn hơn (tối đa 5 thay vì 9). Mức giảm này khiêm tốn: trung vị vẫn ~37 s và còn đuôi dài (tối đa 120 s, token sinh median 923, p90 1735) dù chỉ có ≤5 insight, cho thấy phần lớn thời gian nằm ở độ dài đầu ra của riêng lớp JSON/ngữ cảnh chứ không chỉ số insight. Chưa thử: giới hạn `num_predict` để cắt đuôi chạy lan, nạp sẵn qwen3 khi người học mở tab Writing. Hạn chế: hai điều kiện chạy ở hai thời điểm khác nhau (RAM khác nhau), mẫu nhỏ, chưa có khoảng tin cậy.

### 6.5. Hai hướng giảm đuôi chậm của chấm Writing: giới hạn `num_predict` và nạp sẵn model

**Hướng 1 – giới hạn `num_predict`.** Đặt trần 1400 token (trung vị đo được 923, p90 1735), 12 bài × 3 lần, qwen3 đã nạp sẵn, sau đó chạy lại có thử lại 1 lần với trần 2400 khi JSON bị cắt (`ai_bad_output`).

| Bản | Lượt lỗi | Giây trung bình | Trung vị | p90 | Điểm TB A2 / B1 / B2 / C1 |
|---|---|---|---|---|---|
| Gốc | 2 | 49,1 | 44,3 | 90,4 | 39,3 / 63,3 / 85,1 / 91,0 |
| Giới hạn insight (3–5) | 1 | 45,3 | 39,1 | 72,9 | 40,1 / 64,9 / 86,2 / 92,2 |
| + `num_predict`=1400, thử lại 2400 | 1 | 46,6 | 34,4 | 86,7 | 45,1 / 67,9 / 82,9 / 92,1 |

Lần chạy đầu (không thử lại) có trung bình 27,6 s nhưng 6/36 lượt hỏng vì JSON bị cắt. Khi có thử lại, 13/36 lượt chạm trần 1400, nên tiết kiệm bị mất vào lượt chạy lại; 1 lượt vẫn hỏng sau khi thử lại. **Kết luận: không có lợi, đã gỡ khỏi mã.** Các bài chạm trần là đầu ra dài thật hoặc chạy lan, không cắt an toàn được ở mức này.

**Hướng 2 – nạp sẵn qwen3 khi tạo đề Writing** (`warm_writing_model`, gọi nền trong `POST /writing/submissions`). Đo 3 cặp (gemma chiếm VRAM trước, rồi chấm cùng 1 bài; lạnh vs đã nạp sẵn): lạnh 57,3 / 40,2 / 65,9 s; nạp sẵn 12,6 / 69,7 / 33,2 s. Thời gian nạp ghi nhận trong log chỉ ~5,8 s ở máy lúc đó; chênh lệch còn lại giữa các lượt chủ yếu do độ dài đầu ra (435–2194 token). **Lợi ích chắc chắn chỉ bằng thời gian nạp (~6 s, tối đa 66 s khi thiếu RAM); mẫu n=3 không đủ để kết luận hơn.** Đổi lại gemma bị đẩy khỏi VRAM, nên lần dùng tính năng khác ngay sau đó phải nạp lại.

**Đo lại lúc RAM thấp** (trống 2,2 GB trước và 1,8 GB sau trên 15,7 GB; 4 cặp, gemma chiếm VRAM trước mỗi lần): thời gian nạp qwen3 ghi trong log là 5,8 / 5,8 / 6,0 / 5,9 s ở cả 4 lượt lạnh, 0 s ở lượt đã nạp sẵn. Tổng thời gian lạnh 21,9 / 32,3 / 30,6 / 31,6 s so với nạp sẵn 33,1 / 16,0 / 29,8 / 56,1 s: chênh lệch tổng bị độ dài đầu ra (573–1802 token) lấn át, nên nạp sẵn không cho thấy cải thiện tổng thời gian ở n=4. Trường hợp nạp 66 s ở lần đo trước **không tái hiện** (khi đó RAM trống chỉ ~1,5 GB và còn model khác chiếm bộ nhớ). Kết luận: lợi ích đo được của nạp sẵn là ~6 s mỗi lần nạp, ổn định; mức 66 s chỉ xảy ra khi bộ nhớ cạn hơn nhiều và chưa lặp lại được.

### 6.6. Model nhỏ hơn và model tùy biến cho chấm Writing (2026-11-28)

Điều kiện: máy RAM khả dụng khoảng 2,3–2,7 GB trên 15,7 GB, GPU 6 GB; 12 bài tự soạn × 3 lần mỗi model (`run_writing_eval.py`, đúng prompt thật của `grade_open_essay`).

**Thử model nhỏ hơn qwen3:4b (2,5 GB).**

| Model | Lỗi | Spearman | CEFR đúng / ±1 mức | Tăng đúng thứ tự A2<B1<B2<C1 | Giây/bài |
|---|---|---|---|---|---|
| qwen3:4b (mốc cũ, mục 6.4) | 2/36 | 0,97 | 68% / 100% | 7/7 | 49,1 |
| qwen2.5:3b | 0/36 | 0,51 | 25% / 75% | 1/9 | 7,9 |
| llama3.2:3b | 0/36 | 0,80 | 36% / 81% | 2/9 | 6,3 |

Hai model nhỏ nhanh gấp 6–8 lần nhưng không phân biệt được mức bài (qwen2.5:3b cho điểm B1 trung bình 78, gần B2 là 84 và cao hơn C1 là 78) và lệch quá một mức CEFR ở 19–25% số lượt, trong khi qwen3:4b không lệch quá một mức lượt nào. Kết luận: không dùng.

**Model tùy biến `lumina-writing-qwen`.** Cùng qwen3:4b, Modelfile cố định `num_ctx` 3072 và một câu `SYSTEM` ngắn của giám khảo (`modelfiles/create_models.py`). Không đặt `num_predict` vì giới hạn token đã thử và gỡ ở mục 6.5. So với bản gốc chạy liền ngay sau, cùng điều kiện máy:

| | qwen3:4b gốc | `lumina-writing-qwen` |
|---|---|---|
| Lượt lỗi (quá 120 s) | 1/36 | 0/36 |
| Giây/bài: trung bình / trung vị / p90 / lớn nhất | 32,0 / 26,2 / 43,7 / 120,1 | 14,1 / 13,6 / 16,4 / 22,5 |
| Spearman | 0,96 | 0,97 |
| Tăng đúng thứ tự A2<B1<B2<C1 | 8/8 | 9/9 |
| CEFR đúng / ±1 mức | 74% / 100% | 53% / 100% |
| Điểm TB A2 / B1 / B2 / C1 | 45,1 / 65,6 / 84,9 / 92,0 | 50,0 / 65,0 / 83,3 / 91,6 |
| Độ lệch giữa các lần chạy (SD TB) | 3,30 | 1,99 |

Kết luận: thời gian giảm khoảng 2,3 lần ở trung bình và lượt chậm nhất từ 120,1 s xuống 22,5 s, khả năng phân biệt mức bài giữ nguyên, điểm ổn định hơn giữa các lần chạy. Đổi lại CEFR đúng giảm từ 74% xuống 53% (vẫn không lệch quá một mức) và điểm A2 cao hơn (50 so với 45), tức chấm bài yếu hơi dễ tay. Đã đổi mặc định `ollama_writing_model_name` sang `lumina-writing-qwen` (`app/core/config.py`).

Hạn chế: chưa rõ vì sao nhanh hơn nhiều dù VRAM chỉ chênh 0,04 GB (4,13 so với 4,17 GB; tổng kích thước 5,36 so với 4,74 GB); giả thuyết là `SYSTEM` ngắn làm đầu ra ngắn hơn, chưa đo số token. Cả hai bản vẫn chỉ giữ được một model trong VRAM, gemma bị đẩy ra khi nạp model chấm, nên tùy biến không giải quyết việc nạp lại model sinh đề. Bộ 12 bài tự soạn có nhãn do người soạn gán, mẫu nhỏ, chưa có khoảng tin cậy; chênh lệch CEFR đúng 74% so với 53% ở n = 36 chưa chắc ngoài nhiễu. Chưa kiểm trên bài thật BEA-2019 (mục 3), nơi Spearman của qwen3:4b gốc chỉ 0,37.

### 6.7. Ba sửa lỗi khi đo sinh đề trên web (2026-11-28)

- **`trap_note` lệch hàng** (đề nghe): model nhỏ đôi khi gán ghi chú câu này cho câu kia trong cùng một lời gọi. `_with_trap_notes` nay thay ghi chú bằng câu căn cứ khi nó nhắc lựa chọn của câu khác mà không nhắc lựa chọn nào của chính câu mình. Trên 48 câu thật, bước kiểm kích hoạt 9 lần (cận trên vì phép đo có thể bắt nhầm khi hai câu có chữ trùng), thêm 2 lần dự phòng do lỗi gọi model. Thử viết ghi chú riêng từng câu: chậm hơn khoảng 4 s ở trung bình (19,0 so với 14,6 s, mỗi bên 9 lượt), ghi chú dự phòng 2 so với 5, nên giữ cách hiện tại.
- **Nhúng tài liệu bị treo khi gemma đang nằm trong VRAM** (upload báo `failed`): nạp bge-m3 treo quá 150 s; gỡ các model khác thì nhúng chỉ mất khoảng 5 s. `_embed_ollama_sync` nay đặt timeout 30 s và khi timeout thì gỡ model khác rồi nhúng lại một lần. Nhánh gỡ model chưa chạy trên thật vì lần kiểm Ollama tự đổi model, chưa tái hiện được tình huống treo.
- **Đo lần 1 rất chậm** (Skim/Scan 105–137 s, Listening 52–77 s) là do thiếu RAM: đo lại khi máy khá hơn, Skim/Scan còn 9–28 s, Listening 14–35 s. Lượt chấm Writing quá hạn 120 s ở lần đo đầu và lần đo thứ hai lúc RAM thấp; chấm Writing xong 17–45 s ở lần đo sau cùng.

## 7. Chuyển model nhanh, tra từ, RAG và Writing sang nemotron-3.5-bolt:e2b-q4_K_M (2026-12)

Model: `nemotron-3.5-bolt:e2b-q4_K_M` (4,1 GB, kiến trúc gemma4, "effective 2B", model suy luận: mặc định có "nghĩ" trước khi trả lời). Máy đo: RTX 4050 Laptop 6 GB VRAM, 15,7 GB RAM, Ollama 0.40.22, `OLLAMA_NUM_PARALLEL=4`. Mọi lời gọi qua Ollama đặt `think=False`, trừ các tác vụ nêu rõ bên dưới; `num_ctx` thống nhất 4096 (`ollama_num_ctx`).

### 7.1. Kết quả đã đo trước khi đổi model

| Tác vụ | Nemotron | Mốc so sánh |
|---|---|---|
| Tra từ (80 lượt) | top-1 đúng 96%, 2,1 s | qwen2.5:7b: 79%, 9,9 s |
| RAG (100 câu có đáp án, 40 câu ngoài tài liệu) | modelfile và base+luật đều ~97% đúng, 88% từ chối đúng, 98–99% đúng ngôn ngữ, 0,4–0,5 s | lumina-rag-qwen: 97% / 82% / 100%, 1,2 s |
| Writing, bộ tự soạn | Spearman 0,97, tăng đúng thứ tự 9/9, CEFR đúng 53%, 6,7 s | lumina-writing-qwen: 0,97 / 53% / 14,1 s |
| Writing, bài thật BEA-2019 (40 bài × 3 lần) | Spearman 0,65 (khoảng tin cậy xấp xỉ 0,42–0,80), CEFR ±1 mức 92%, đúng 33% | qwen3 0,31; qwen2.5:7b 0,33; llama 0,27 |
| Câu hỏi nghe hiểu | 18/18 câu hợp lệ, solver đồng ý khoá 88/90 (98%), trích dẫn nguyên văn 100%, 20,9 s | lumina-fast-gemma: 17/18, 71/85 (84%), 92%, 28,5 s |
| Quiz thích ứng (13 ca × 2) | thinking tắt: khoá đồng ý 57%, 8,2 s; thinking bật: 77%, 18,2 s | lumina-fast-gemma: 78%, 22,1 s |

Ghi chú:
- Quiz thích ứng: bootstrap theo ca cho hiệu "bật trừ tắt" là +20 điểm phần trăm, khoảng tin cậy [+2, +38]. Vì vậy `generate_adaptive_quiz` bật thinking.
- Với RAG, đóng gói luật thành Modelfile không hơn việc gửi cùng luật qua API: luật nay nằm ở `app/utils/rag_rules.py` và gửi theo từng lời gọi.
- Đã loại: lfm3:1.7b (18/18 lượt tra từ hỏng đầu ra), mistral:7b (modelfile bịa ở 4/7 câu ngoài tài liệu), bản tùy biến nemotron cho Writing (Spearman 0,52 trên BEA, thua bản gốc 0,65), cùng các model cũ gemma2:2b, llama3.2:3b, qwen2.5:3b, qwen3:4b, gemma3:4b.
- Hạn chế: n = 40 bài BEA nhỏ và được chọn lọc, Spearman 0,65 có khoảng tin cậy rộng; trước khi chuyển tất cả lời gọi sang nemotron, chỉ khoảng 2 trên 12 điểm gọi model nhanh đã được đo, phần còn lại được đo ở mục 7.3.

### 7.2. Ba người dùng cùng lúc (`experiments/run_concurrency.py`)

Sau khi thống nhất `num_ctx` (trước đó RAG đặt 4096 còn nemotron mặc định 65536, Ollama nạp lại model mỗi lần đổi nên bị giật):

| Kịch bản | Thời gian |
|---|---|
| 1 người: tra từ / RAG / Writing | 1,9 s / 0,2 s / 5,6 s |
| 3 người tra từ cùng lúc | khoảng 5 s |
| 3 người chấm Writing cùng lúc | 14–17 s (gấp khoảng 3 lần chạy một mình; chưa kiểm lý do) |
| 3 người hỗn hợp | 7–9 s (trước khi sửa `num_ctx`: 19–32 s) |
| 3 người hỗn hợp có quiz | 14–24 s (trước: 55–79 s) |

Hạn chế: so sánh trước/sau bị lẫn vì đồng thời đổi `num_ctx`, model và thinking; không có mốc chạy lại bằng bộ model chuyên biệt cũ.

### 7.3. Tác vụ sinh bài của model nhanh (`experiments/run_gen_tasks.py`)

11 tác vụ mà app dùng model nhanh nhưng chưa đo: skim_passage, skim_questions, tfng, ielts_exam, free_topic_options, guess_challenge, word_family, rearrange_paragraph, grammar_blocks, story, movie_sentences. Mỗi tác vụ 4 đầu vào × 2 lượt, chạy với thinking tắt và bật; baseline là `lumina-fast-gemma` (gemma3:4b) chỉ chạy thinking tắt. Chỉ kiểm tra **cấu trúc** tự động, không đo độ hay hay đúng nghĩa.

Hai tỉ lệ "đạt": **theo app** là gọi thành công và qua các kiểm tra mà chính app tự ép hoặc lọc (đếm, định dạng, chữ khớp câu gốc, ký tự lạ); **đúng prompt** thêm các yêu cầu có trong prompt nhưng app không ép (tiền tố `spec_`: độ dài, cơ cấu đáp án, đủ 3 đề…). **Cách tách này được làm sau khi đã xem dữ liệu thô**, vì lần chạy đầu bộ kiểm của tôi chặt hơn chính app (ví dụ app so khớp chữ cái nên chịu được câu thiếu dấu chấm cuối); số liệu được tính lại từ kết quả đã lưu, không chạy lại model.

Đúng prompt, nemotron tắt thinking / nemotron bật thinking / gemma tắt thinking (đơn vị: % trên 8 lượt):

| Tác vụ | Nemotron tắt | Nemotron bật | Gemma tắt |
|---|---|---|---|
| skim_passage | 75 | 50 | 75 |
| skim_questions | 100 | 100 | 100 |
| tfng | 38 | 88 | 88 |
| ielts_exam | 100 | 88 | 100 |
| free_topic_options | 100 | 100 | 100 |
| guess_challenge | 0 | 12 | 0 |
| word_family | 100 | 100 | 100 |
| rearrange_paragraph | 100 | 100 | 100 |
| grammar_blocks | 38 | 25 | 0 |
| story | 0 | 75 | 100 |
| movie_sentences | 100 | 100 | 88 |

Thời gian trung bình mỗi lượt: nemotron tắt khoảng 1–7 s, bật khoảng 6–17 s; gemma khoảng 2–11 s. Theo app (thinking tắt), nemotron đạt 100% ở mọi tác vụ trừ guess_challenge (0%) và grammar_blocks (88%).

Ba lỗi thật của nemotron được xử lý:
- **guess_challenge**: model hay không thay từ đích bằng chỗ trống (nemotron lỗi `ai_bad_output` 6/8 lượt tắt, 7/8 lượt bật; gemma 2/8), hoặc viết nghĩa/đồng nghĩa thay từ đích, hoặc bọc `**` quanh chỗ trống. Đã sửa ở service: tự thay lần xuất hiện đầu của từ đích (cho phép đuôi -s/-ed/-ing), gỡ `**`, và thử lại tối đa 3 lần. Đo sau sửa: 7/8 lượt đạt (88%), 11,5 s mỗi lượt do thử lại; 1 lượt vẫn lỗi sau 3 lần. Lỗi của bộ kiểm cũng được sửa trên đường: biểu thức nhận markdown coi chính chỗ trống `_____` là markdown.
- **story**: tắt thinking, nemotron viết 38–67 từ cho mục tiêu 80/150 (0/8 đủ dài). Bật thinking cho `generate_story`: 8/8 đạt, 5,7 s.
- **tfng**: tắt thinking, cơ cấu đáp án đúng yêu cầu chỉ 38%. Bật thinking cho `generate_tfng_questions`: 75% trong lần đo sau sửa (88% ở lần đo bật thinking trước đó), 15,9 s.

Hạn chế:
- Mỗi ô chỉ 8 lượt, không có khoảng tin cậy; chênh 75% so với 88% ở tfng nằm trong nhiễu.
- Các số "sau sửa" đo trên mã đã đổi, nên so với số "trước" không phải cặp thử nghiệm độc lập; riêng guess_challenge có ba thay đổi gộp chung (tự thay từ đích, gỡ `**`, thử lại) chưa tách đóng góp từng thay đổi.
- Baseline gemma chỉ có thinking tắt. Với skim_passage, thinking bật còn kém thinking tắt (50% so với 75%), nên bật thinking không phải lúc nào cũng tốt.
- Kiểm tra cấu trúc không bắt được chất lượng nội dung: ví dụ từ gây nhiễu của "meticulous" gồm "careful", "precise", vốn đúng nghĩa với từ đích.
- `solve_toeic_items` cũng dùng model nhanh và vẫn chưa đo.

Dữ liệu thô và báo cáo: `backend/experiments/results/gen_tasks.{jsonl,md}`, `gen_tasks_gemma.*`, `gen_tasks_after.*` (sau sửa guess_challenge bước đầu, chưa thử lại), `gen_tasks_after2.*` (guess_challenge bản cuối); các mục 7.1–7.2 ở `small_model.md`, `generation.md`, `writing_eval*.md`, `item_quality_nemotron.md`, `concurrency.md` cùng thư mục.

### 7.4. Đối chứng RAG có và không có tài liệu (`experiments/run_no_rag.py`, `results/norag_test.md`)

Câu hỏi: tài liệu của người học có thật sự cải thiện câu trả lời so với LLM thuần? Bộ giữ kín (100 câu có đáp án + 40 câu ngoài tài liệu, 10 tài liệu), model nemotron-e2b, ba nhánh trên cùng 140 câu: **closed-book** (chỉ câu hỏi, model không thấy tài liệu; prompt hệ thống chung "trợ lý học tiếng Anh", temperature 0,7), **full-doc** (dán nguyên tài liệu vào prompt cùng luật SYSTEM và few-shot của dự án, không truy hồi) và **rag** (chunk theo câu + bge-m3 top-3, lấy lại kết quả `nemotron-e2b/base+rules` ở mục 7.1).

| Nhánh | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) | Số từ TB | Giây/câu |
|---|---|---|---|---|
| closed-book | 68/100 (68%, CI 58–76) | 3/40 (8%, CI 3–20) | 248 | 4,9 |
| full-doc | 97/100 (97%, CI 92–99) | 35/40 (88%, CI 74–95) | 18 | 0,5 |
| rag | 97/100 (97%, CI 92–99) | 35/40 (88%, CI 74–95) | 18 | 0,5 |

Bootstrap ghép cặp: rag so với closed-book +29,0 điểm % về độ đúng [+19,0, +39,0] và +80,0 điểm % về từ chối đúng [+67,5, +92,5], cả hai có ý nghĩa; rag so với full-doc chênh 0,0 [−4,0, +4,0] và 0,0 [−7,5, +7,5].

Kết luận và hạn chế, cần nêu rõ trong báo cáo:
- Có tài liệu thì độ đúng tăng từ 68% lên 97% và hành vi "chỉ trả lời theo tài liệu, ngoài tài liệu thì từ chối" từ 8% lên 88%. Closed-book trả lời bừa 37/40 câu ngoài tài liệu, nhưng một phần có thể đúng theo kiến thức chung; chỉ số này đo việc **không bám tài liệu**, không đo sai sự thật.
- **Closed-book đạt tới 68% vì các tài liệu trong bộ test nói về chủ đề phổ thông** (IELTS Speaking, Pomodoro, mạo từ, câu điều kiện…), model đã biết sẵn. Bộ này vì thế **đánh giá thấp lợi ích của RAG** so với tài liệu riêng của người học (giáo trình, ghi chú, tài liệu nội bộ) mà model không thể biết. Cần bộ tài liệu có nội dung riêng, không có trong dữ liệu huấn luyện, để đo đúng lợi ích này.
- **RAG và full-doc cho kết quả giống hệt** vì mỗi tài liệu chỉ 280–340 từ, top-3 đoạn 120 từ đã gần như bao trọn tài liệu. Bộ này **không kiểm chứng được giá trị của khâu truy hồi**; muốn kiểm chứng phải dùng tài liệu dài hơn ngữ cảnh hoặc nhiều tài liệu gộp chung.
- Hai nhánh closed-book và có tài liệu khác nhau cả prompt hệ thống lẫn tham số sinh (closed-book không dùng luật SYSTEM, few-shot và tham số của dự án), nên chênh lệch là tác động chung của "tài liệu + luật", không tách riêng riêng tài liệu. Chỉ số đúng bằng từ khóa khá cứng; câu trả lời closed-book dài (248 từ so với 18) nên dễ trúng từ khóa hơn.

### 7.5. Đối chứng RAG trên tài liệu riêng có nội dung bịa (`experiments/run_private.py`, `results/private.md`)

Mục 7.4 bị hạn chế vì tài liệu nói về chủ đề phổ thông và quá ngắn. Mục này khắc phục hai điểm đó. Tạo hai tài liệu có nội dung **bịa hoàn toàn** (sổ tay học viên của "Trung tâm Anh ngữ Hoa Mai", tiếng Việt, 1360 từ; và "Northgate Language Academy", tiếng Anh, 1078 từ), mỗi tài liệu gồm 30 mục chứa một sự kiện cụ thể (số, tên người, mật khẩu, giờ giấc…) xen câu đệm chung chung. Mỗi tài liệu ~10 đoạn 120 từ nên top-3 phủ khoảng 30% tài liệu. Có 59 câu có đáp án (đáp án nằm đúng một câu trong tài liệu, nhóm từ khóa soạn sẵn) và 20 câu ngoài tài liệu (hỏi đúng loại thông tin nhưng tài liệu không nêu, ví dụ học phí lớp không có trong sổ tay). Bốn nhánh trên cùng 79 câu, nemotron-e2b, `think=False`, `num_ctx` 8192.

| Nhánh | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) | Truy hồi trúng đoạn căn cứ | Giây/câu |
|---|---|---|---|---|
| closed-book | 5/59 (8%, CI 4–18) | 2/20 (10%, CI 3–30) | - | 3,5 |
| full-doc | 59/59 (100%, CI 94–100) | 16/20 (80%, CI 58–92) | - | 0,3 |
| rag3 (top-3) | 59/59 (100%, CI 94–100) | 17/20 (85%, CI 64–95) | 59/59 (100%) | 0,3 |
| rag1 (top-1) | 57/59 (97%, CI 88–99) | 17/20 (85%, CI 64–95) | 57/59 (97%) | 0,3 |

Bootstrap ghép cặp: rag3 so với closed-book +91,5 điểm % về độ đúng [+83,1, +98,3] và +75,0 điểm % về từ chối đúng [+50,0, +95,0], cả hai có ý nghĩa; rag3 so với full-doc 0,0 [0,0, 0,0] về độ đúng và +5,0 [0,0, +15,0] về từ chối đúng; rag3 so với rag1 +3,4 [0,0, +8,5].

Nhận xét:
- Với tài liệu model không thể biết, không có tài liệu thì gần như không trả lời đúng (8%, mức trúng có thể do đoán số) và hầu như không từ chối (10%); có tài liệu qua RAG thì 100% đúng. Đây là bằng chứng trực tiếp cho lợi ích của RAG trên tài liệu riêng, lớn hơn nhiều so với 68% → 97% của mục 7.4.
- RAG ngang full-doc ở độ đúng (100%) nhưng gọn hơn: prompt chỉ 3 đoạn thay vì cả tài liệu, nên quy mô tài liệu lớn hơn ngữ cảnh model vẫn dùng được; trên bộ này độ trễ hai nhánh như nhau (0,3 s).

Hạn chế:
- **Truy hồi quá dễ:** 100% trúng ở top-3 và 97% ở top-1 vì câu hỏi viết bám sát từ ngữ của câu căn cứ (cùng người soạn) và tài liệu chỉ 10 đoạn. Chưa kiểm được truy hồi khi câu hỏi diễn đạt khác hẳn (paraphrase), tài liệu dài hàng chục trang, hoặc nhiều tài liệu gộp chung; vì vậy mục này chưa chứng minh giá trị của bge-m3 so với các cách truy hồi khác (đã so ở `thuc_nghiem_rag_ollama.md`).
- Tài liệu và câu hỏi do cùng một người soạn bằng mẫu câu, một sự kiện mỗi mục, đều là sự kiện đơn giản; chưa phản ánh tài liệu thật (giáo trình, bài báo) có nhiều ý liên kết. Mẫu nhỏ: 59 + 20 câu, khoảng tin cậy phần từ chối rộng (CI 64–95).
- Từ chối đúng vẫn chỉ 80–85%: 3–4 câu ngoài tài liệu vẫn bị trả lời (có thể bịa); chưa xem tay từng câu.
- Nhánh closed-book khác các nhánh còn lại cả về prompt hệ thống lẫn tham số, như ở 7.4.

### 7.6. Truy hồi khó: kho gộp, câu hỏi diễn đạt lại và khác ngôn ngữ (`experiments/run_hard_retrieval.py`, `results/hard_retrieval.md`)

Mục 7.5 cho truy hồi trúng 97–100% vì câu hỏi bám sát từ ngữ tài liệu và chỉ có một tài liệu trong kho. Mục này làm khó hơn hai điểm: (1) **gộp 12 tài liệu vào một kho** (hai tài liệu riêng của 7.5 và 10 tài liệu của `corpus_test`), truy hồi không biết câu hỏi thuộc tài liệu nào; (2) **ba kiểu câu hỏi** cho 59 câu có đáp án: `orig` (như 7.5), `para` (nemotron diễn đạt lại, yêu cầu tránh từ đặc trưng, cùng ngôn ngữ) và `cross` (nemotron dịch sang ngôn ngữ còn lại: câu hỏi tiếng Việt cho tài liệu tiếng Anh và ngược lại). Độ trùng từ (từ ≥ 4 ký tự) giữa câu hỏi và câu căn cứ: orig 0,72, para 0,19, cross 0,02. Chunk theo câu, 120 từ, chồng lấp 1 câu như hệ thống; so BM25, dense (bge-m3) và hybrid (RRF).

| Bộ truy hồi | Kiểu câu hỏi | hit@1 | hit@3 | hit@5 | MRR@5 |
|---|---|---|---|---|---|
| bm25 | orig | 95% | 100% | 100% | 0,97 |
| bm25 | para | 37% | 56% | 63% | 0,47 |
| bm25 | cross | 0% | 3% | 3% | 0,01 |
| dense | orig | 90% | 95% | 98% | 0,93 |
| dense | para | 66% | 90% | 95% | 0,78 |
| dense | cross | 46% | 85% | 97% | 0,67 |
| hybrid | orig | 98% | 100% | 100% | 0,99 |
| hybrid | para | 64% | 86% | 97% | 0,76 |
| hybrid | cross | 2% | 12% | 17% | 0,07 |

(n = 59 mỗi ô; khoảng tin cậy Wilson 95% đầy đủ ở `hard_retrieval.md`, ví dụ dense para hit@3 90% có CI 80–95, bm25 para hit@3 56% có CI 43–68.)

Câu trả lời end-to-end (top-3 của kho gộp, cùng luật SYSTEM và few-shot như 7.5):

| Bộ truy hồi | Kiểu | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu, 20 câu) |
|---|---|---|---|
| dense | orig | 55/59 (93%, CI 84–97) | 15/20 (75%, CI 53–89) |
| dense | para | 52/59 (88%, CI 77–94) | - |
| hybrid | orig | 59/59 (100%, CI 94–100) | 14/20 (70%, CI 48–85) |
| hybrid | para | 49/59 (83%, CI 72–91) | - |

Nhận xét:
- Khi câu hỏi không dùng đúng từ ngữ của tài liệu, truy hồi theo từ khóa gục: BM25 tụt từ 100% xuống 56% (hit@3) với câu diễn đạt lại và 3% với câu khác ngôn ngữ, còn **dense bge-m3 giữ 90% và 85%**. Với người học hỏi bằng tiếng Việt về tài liệu tiếng Anh (hoặc ngược lại), dense là lựa chọn duy nhất dùng được trong ba cách, đây là lý do cụ thể cho việc hệ thống dùng truy hồi vector đa ngữ.
- Hybrid RRF hơn dense ở câu `orig` (98% so với 90% hit@1) nhưng **kém rõ rệt ở câu khác ngôn ngữ** (hit@3 12% so với 85%) vì thứ hạng BM25 gần như ngẫu nhiên kéo xuống khi hợp nhất, và ngang dense ở câu diễn đạt lại. Kết quả này khớp nhận định ở `thuc_nghiem_rag_ollama.md` rằng hybrid không cải thiện tổng thể, nên hệ thống giữ dense.
- Độ đúng cuối cùng giảm theo độ khó: dense 93% (orig) và 88% (para); hybrid 100% và 83%. Khi truy hồi sót đoạn căn cứ ở top-3 thì câu trả lời sai hoặc bị từ chối. Từ chối đúng với câu ngoài tài liệu giảm từ 85% (một tài liệu, mục 7.5) xuống 70–75% khi kho gộp, vì truy hồi trả về các đoạn gần nghĩa của tài liệu khác khiến model dễ trả lời bừa.

Hạn chế:
- Câu `para` và `cross` do nemotron sinh, **chưa kiểm tay từng câu**. Có câu bị lệch ý (ví dụ "IELTS Nền tảng" thành "IELTS cơ bản", "Giao tiếp Cơ bản" thành "Giao tiếp nền tảng"); độ khó thực của bộ vì thế có phần nhiễu và có thể đánh giá thấp truy hồi khi câu hỏi đã đổi tên khóa học. Người học thật diễn đạt khác hơn model.
- Kho chỉ 12 tài liệu (~44 đoạn), tài liệu riêng theo mẫu câu một sự kiện mỗi mục; mẫu 59 câu, một lần chạy, không lặp. Chưa thử kho lớn (hàng trăm tài liệu) nên chưa biết dense còn giữ được mức này không.
- Chỉ xét chunk theo câu 120 từ (đã chọn ở thuc_nghiem_rag_ollama.md); chưa thử reranker hay sinh nhiều câu hỏi (query rewriting) để cải thiện hit@1 của dense (66% ở câu diễn đạt lại).
- Các phép đo ở 7.5–7.6 chạy qua Ollama 0.40.22 và 0.40.24: Ollama tự cập nhật giữa hai lần chạy; số đo bước truy hồi (embedding bge-m3) không bị ảnh hưởng, nhưng chưa kiểm xem câu trả lời sinh ra có khác giữa hai phiên bản.

### 7.7. Đo cá nhân hóa của Adaptive Learning Engine (`experiments/run_personalization.py`, `results/personalization.md`)

Cá nhân hóa của hệ thống là bộ máy ôn lỗi thích ứng: `priority_queue_service.error_priority` xếp lỗi theo mức ưu tiên (level thấp, lỗi mới, loại lỗi hay lặp), `adaptive_service.generate_quiz` lấy tối đa 8 lỗi đầu hàng đợi, `llm_service.generate_adaptive_quiz` sinh đề nhắm vào các lỗi đó, và `submit_quiz_attempt` tăng level khi làm đúng. Có hai phép đo.

**A. Đề sinh ra có nhắm đúng lỗi của người học không.** 6 hồ sơ người học giả lập (A2/B1/B2), mỗi hồ sơ 6 lỗi theo định dạng app ghi vào `user_errors` (ngữ pháp, từ vựng gần nghĩa, chính tả, phát âm, lịch sự…). Hai loại đề, mỗi hồ sơ 3 lần × 6 câu, nemotron-e2b với thinking bật như đường chạy thật: **adaptive** (sinh từ 6 lỗi của hồ sơ) và **generic** (đề dự phòng 2 chủ đề rộng mà app dùng cho người dùng chưa có lỗi, tức là không cá nhân hóa). Thu được 84 câu adaptive và 91 câu generic hợp lệ sau bước kiểm chứng đáp án.

Chỉ số **không cần giám khảo**: với lỗi từ vựng/chính tả có cặp từ rõ ràng (11 trong 36 lỗi, ví dụ make/do, borrow/lend, say/tell), câu hỏi coi là nhắm đúng lỗi nếu chứa đủ các từ của cặp.

| Đề | Câu chứa cặp từ của một lỗi từ vựng bất kỳ trong hồ sơ | Câu chứa cặp từ của đúng lỗi được trỏ tới | Câu chép nguyên câu sai của người học |
|---|---|---|---|
| adaptive | 23/84 (27%, CI 19–38) | 23/23 (100%, CI 86–100) | 14/84 (17%, CI 10–26) |
| generic | 5/91 (5%, CI 2–12) | - | 0/91 (0%, CI 0–4) |

- Khi model được giao một lỗi từ vựng cụ thể, câu sinh ra luôn chứa đúng cặp từ đó (23/23); đề generic chỉ chạm cặp từ của hồ sơ ở 5% số câu. Đây là bằng chứng rằng đề cá nhân hóa thật sự khác đề chung ở các lỗi có thể kiểm bằng từ khóa.
- **Khuyết điểm tìm được:** 17% câu adaptive chép nguyên câu sai của người học (ví dụ câu hỏi chỉ là "She is a engineer." hoặc "My brother is much more taller than I am.") dù prompt ghi "do not copy the learner's sentence"; đề generic không có hiện tượng này. Cần sửa prompt hoặc thêm bộ lọc loại câu chứa nguyên văn lỗi.

**Giám khảo tự động (llama3.1:8b, khác họ với nemotron) không đáng tin nên không dùng làm bằng chứng.** Nó cho biết câu có luyện một trong 6 lỗi của hồ sơ không: adaptive 56/84 (67%), generic 62/91 (68%), tức là không phân biệt được hai loại đề. Xem tay một mẫu 28 câu cho thấy giám khảo sai cả hai chiều: bỏ sót câu thì quá khứ thuộc lỗi "tenses" của đề adaptive (trả −1), và gán nhầm câu "is/are" của đề generic cho lỗi "so sánh hơn" (trả chỉ số 0). Vì vậy chỉ số này nhiễu và **không kết luận được** về lỗi ngữ pháp, nơi không có cặp từ để kiểm bằng từ khóa. Việc xem tay mẫu do trợ lý đọc, không phải người chấm độc lập.

**B. Mô phỏng hàng đợi ưu tiên (không dùng LLM).** 200 người học giả lập × 12 buổi × 8 câu, 18 lỗi mỗi người, so ba cách chọn lỗi: `priority` (đúng hàm `error_priority` của app), `newest` (lỗi mới nhất trước) và `random`. Mô hình người học là **giả định tự đặt**, không đo từ người thật: đúng với xác suất 0,25 + 0,75 × m; m tăng 0,15 × (1 − m) khi đúng và 0,05 × (1 − m) khi sai; app tăng level lỗi khi đúng.

| Chính sách | Thành thạo TB sau buổi 4 | sau buổi 8 | sau buổi 12 |
|---|---|---|---|
| priority | 0,347 | 0,462 | 0,562 |
| newest | 0,340 | 0,429 | 0,489 |
| random | 0,346 | 0,457 | 0,556 |

Sau buổi 12, `priority` hơn `random` +0,006 (khoảng tin cậy bootstrap 95% theo người học giả lập [+0,003, +0,008]) và hơn `newest` +0,073 [+0,072, +0,075]. Nghĩa là hàng đợi ưu tiên hơn rõ cách chỉ ôn lỗi mới nhất, nhưng **chỉ hơn chọn ngẫu nhiên một chút xíu** trong mô hình này (chênh lệch có ý nghĩa thống kê nhưng nhỏ về thực tế), vì với 18 lỗi và 8 câu mỗi buổi thì chọn ngẫu nhiên cũng phủ gần hết lỗi. Kết quả phụ thuộc hoàn toàn vào giả định người học, nên chỉ là kiểm tra hợp lý của thuật toán.

Hạn chế chung và cách trình bày trong báo cáo:
- Cả hai phép đo dùng hồ sơ người học giả lập (6 hồ sơ soạn tay, 11 lỗi có từ khóa); **chưa có bằng chứng trên người học thật** về việc cá nhân hóa giúp học tốt hơn (điểm số, độ giữ chân, tiến bộ theo thời gian). Muốn có bằng chứng đó cần thử nghiệm có đối chứng với người dùng thật (nhóm dùng đề thích ứng và nhóm dùng đề chung), vượt phạm vi các thực nghiệm này.
- Trục "cá nhân hóa" của hệ thống hiện là xếp hạng theo luật và sinh đề theo lỗi, phần "AI" là sinh đề; chưa có mô hình học máy riêng về người học (ví dụ ước lượng trình độ theo thời gian). Nên mô tả đúng như vậy trong báo cáo, tránh nói cá nhân hóa bằng AI nếu không có thêm bằng chứng.
- Chỉ số từ khóa thêm sau khi xem giám khảo nhầm, nên là phân tích hậu nghiệm; chỉ phủ 11 trong 36 lỗi.

**Sửa lỗi chép nguyên câu sai (2026-12).** `llm_service.generate_adaptive_quiz` nay bỏ các câu mà đề bài chứa nguyên văn `original_text` của một lỗi nguồn (so khớp không phân biệt hoa thường, dấu câu, khoảng trắng; chỉ xét `original_text` từ 8 ký tự trở lên). Chạy lại đề adaptive (6 hồ sơ × 3 lần, cùng cấu hình, kết quả ở `personalization_quiz_filtered.jsonl`):

| | Trước | Sau |
|---|---|---|
| Câu hợp lệ / TB mỗi đề (yêu cầu 6) | 84 / 4,67 | 76 / 4,22 |
| Đề bài chép nguyên câu sai | 12/84 (14%, CI 8–23) | 0/76 (0%, CI 0–5) |
| Đề bài hoặc lựa chọn chứa câu sai | 14/84 (17%, CI 10–26) | 8/76 (11%, CI 5–19) |
| Câu chứa cặp từ của một lỗi từ vựng của hồ sơ | 23/84 (27%) | 24/76 (32%) |

Đề bài chép nguyên câu sai biến mất (12 → 0). Phần còn lại ở dòng thứ ba là câu sai xuất hiện làm lựa chọn nhiễu, là cách ra đề hợp lệ nên không lọc. Cái giá: mỗi đề mất thêm khoảng 0,45 câu (4,67 → 4,22 trên 6 yêu cầu), vì app chỉ sinh dư 1 câu rồi mới lọc; sự thiếu hụt này đã có từ trước do bước kiểm chứng đáp án. Hai lần chạy khác nhau ngẫu nhiên nên chênh lệch 84 so với 76 câu nằm trong dao động chạy lại, chưa tách riêng tác động của bộ lọc lên số câu; chưa tăng số câu sinh dư để bù.

**Tăng số câu sinh dư từ 1 lên 2 (2026-12). [KẾT LUẬN NÀY ĐÃ BỊ BÁC Ở MỤC 7.8: đo xen kẽ cho thấy không thêm câu, đã hoàn lại 1.]** Hằng `_ADAPTIVE_EXTRA = 2` trong `llm_service.generate_adaptive_quiz` (trước đó cố định `num_questions + 1`). Cùng 6 hồ sơ × 3 lần (kết quả ở `personalization_quiz_extra2.jsonl`), yêu cầu 6 câu mỗi đề:

| | Sinh dư 1, không lọc | Sinh dư 1, có lọc chép câu sai | Sinh dư 2, có lọc |
|---|---|---|---|
| Số câu hợp lệ / TB mỗi đề | 84 / 4,67 | 76 / 4,22 | 86 / 4,78 |
| Đề đủ 6 câu | 6/18 | 2/18 | 9/18 |
| Đề bài chép nguyên câu sai | 12/84 (14%) | 0/76 (0%) | 0/86 (0%, CI 0–4) |
| Câu chứa cặp từ của lỗi từ vựng | 23/84 (27%) | 24/76 (32%) | 21/86 (24%, CI 17–34) |
| Giây mỗi đề | không đo | không đo | 23,4 |

Sinh dư 2 đưa số câu trung bình về 4,78 (nhỉnh hơn cả khi chưa lọc) và số đề đủ 6 câu từ 2/18 lên 9/18, vẫn không còn đề bài chép nguyên câu sai. Tỉ lệ câu chứa đúng cặp từ giữa ba lần chạy dao động 24–32% nên coi là không đổi (khoảng tin cậy chồng nhau). Hạn chế: thời gian mỗi đề chỉ có số của lần chạy cuối (23,4 s), chưa có mốc cùng điều kiện để biết chi phí thêm một câu sinh dư; mẫu 18 đề mỗi cột và mỗi cột là một lần chạy, chênh 9/18 so với 6/18 hay 2/18 chưa chắc ngoài dao động chạy lại; lần chạy trước có thể chịu cả khác biệt tải máy. Nửa số đề vẫn thiếu câu (TB 4,78/6), nguyên nhân chính là bước kiểm chứng đáp án loại câu, chưa xử lý.

### 7.8. Xử lý các hạn chế còn lại của mục 7.3–7.7 (2026-12)

**Đính chính mục 7.7 (sinh dư 2 câu).** Kết luận "sinh dư 2 tăng số câu mỗi đề" ở trên **sai**: nó dựa trên một lần chạy mỗi cột, và chênh lệch chỉ là dao động giữa các lần chạy. Đo lại bằng cách chạy **xen kẽ** sinh dư 1 và 2 trên cùng hồ sơ và lần (6 hồ sơ × 6 lần = 36 cặp, `personalization_ab.jsonl`, `run_personalization.py ab`):

| | Sinh dư 1 | Sinh dư 2 |
|---|---|---|
| Số câu hợp lệ TB mỗi đề (yêu cầu 6) | 4,83 | 4,75 |
| Đề đủ 6 câu | 14/36 | 15/36 |
| Đề bài chép nguyên câu sai | 0/174 (0%, CI 0–2) | 0/171 (0%, CI 0–2) |
| Câu chứa cặp từ của lỗi từ vựng | 50/174 (29%) | 45/171 (26%) |
| Giây mỗi đề (TB / trung vị / p90) | 20,6 / 20,8 / 23,3 | 23,5 / 23,1 / 27,5 |

Chênh số câu (2 − 1) theo cặp: −0,08 [−0,58, +0,39]; chênh thời gian +2,9 s [+1,9, +4,0]. Sinh dư 2 không thêm câu mà chậm thêm khoảng 2,9 s, nên **đã hoàn lại `_ADAPTIVE_EXTRA = 1`**. Bộ lọc chép câu sai giữ nguyên và vẫn cho 0% đề bài chép (cả hai mức). Bài học cho phương pháp: so sánh hai cấu hình phải chạy xen kẽ và lặp, không so hai lần chạy đơn lẻ.

**Kiểm tay câu hỏi truy hồi khó (mục 7.6).** Trợ lý đọc 59 cặp câu gốc/`para`/`cross`, gắn cờ các câu lệch ý: 9 câu `para` (ví dụ đổi tên khóa "Nền tảng" thành "cơ bản", "phòng luyện nói" thành "lớp học phát âm", "đường dây nóng" thành "liên lạc khẩn cấp", "nghỉ Tết" thành "cơ sở lưu trú dịp Tết", mất chữ "internal") và 5 câu `cross` (ví dụ "Ai" bị dịch thành "AI", "mock" bị mất, câu dịch lủng củng). Đây là đánh giá của một người đọc (trợ lý), không phải người chấm độc lập. Tính lại sau khi loại các câu đó:

| Bộ truy hồi | para hit@1 / hit@3 (n = 50) | cross hit@1 / hit@3 (n = 54) |
|---|---|---|
| bm25 | 38% / 58% | 0% / 4% |
| dense | 64% / 88% | 44% / 85% |
| hybrid | 68% / 86% | 2% / 13% |

Kết luận 7.6 không đổi (dense giữ ~88% và 85% ở hit@3 khi câu hỏi diễn đạt lại hoặc khác ngôn ngữ; BM25 gục; hybrid gục ở khác ngôn ngữ).

**Độ tin cậy của giám khảo ở mục 7.7.** Trợ lý chấm tay mẫu ngẫu nhiên 20 câu adaptive và 20 câu generic (xem câu hỏi, đáp án và 6 lỗi của hồ sơ, rồi quyết định câu luyện lỗi nào hay không lỗi nào; **không mù** vì biết đề thuộc loại nào, một người chấm duy nhất). Giám khảo llama3.1:8b khớp nhãn tay ở 16/20 câu adaptive (80%; cả 4 sai là bỏ sót) và 10/20 câu generic (50%; 9 trong 10 sai là gán nhầm lỗi). Theo nhãn tay, **câu luyện một lỗi của hồ sơ: adaptive 20/20 (100%, CI 84–100), generic 4/20 (20%, CI 8–42)**; giám khảo tự động cho 67% và 68%, tức là đã làm mờ chênh lệch thật. Vì vậy kết luận tin cậy hơn: đề thích ứng bám lỗi của người học, đề chung gần như không. Hạn chế: mỗi nhánh chỉ 20 câu, một người chấm không mù; cần người chấm độc lập và mẫu lớn hơn để chắc.

**Mẫu lớn hơn cho ba tác vụ sinh bài (mục 7.3).** Chạy lại với cấu hình hiện tại của app (`gen_tasks_reps6`, 4 đầu vào × 6 lượt = 24 lượt mỗi tác vụ):

| Tác vụ | Theo app | Đúng prompt | Giây/lượt | Ghi chú |
|---|---|---|---|---|
| tfng (thinking bật) | 100% | 96% (23/24) | 14,4 | 1 lượt lệch cơ cấu đáp án |
| story (thinking bật) | 100% | 75% (18/24) | 5,8 | 6 lượt độ dài ngoài khoảng |
| guess_challenge (thử lại 3 lần) | 83% (20/24) | 83% | 1,4 | 4 lượt vẫn lỗi `ai_bad_output` |

Hai số trước (tfng 75%, story 100%, mỗi số 8 lượt) dao động so với 24 lượt này, đúng như đã cảnh báo; tfng ổn ở khoảng 96% còn story chỉ đạt 75% đúng độ dài, tức là bật thinking chưa sửa hết lỗi viết quá ngắn/quá dài. guess_challenge vẫn thất bại khoảng 1/6 lượt dù thử lại (chủ yếu khi model viết nghĩa hoặc đồng nghĩa thay vì để chỗ trống).

**Chưa làm được (và vì sao):**
- **Thử nghiệm có đối chứng với người học thật** (đề thích ứng so với đề chung về điểm, tiến bộ, giữ chân): cần người dùng thật, ngoài phạm vi chạy tự động.
- **Mô phỏng hàng đợi ưu tiên** vẫn dựa trên mô hình người học giả định; chưa có dữ liệu để hiệu chỉnh tham số.
- **TOEIC solver (`solve_toeic_items`)** chưa đo vì chưa có bộ đáp án chuẩn độc lập; tự nhất quán của model không đủ làm thước đo.
- **Đo lại tải 3 người dùng cùng lúc với đối chứng cấu hình cũ** (mục 7.2): cần dựng lại cấu hình cũ (model chuyên biệt, `num_ctx` mặc định, thinking tắt) để so cùng điều kiện; chưa làm.
- **Truy hồi ở kho lớn, reranker hoặc viết lại truy vấn (mục 7.6):** chưa thử; kho thử nghiệm chỉ 12 tài liệu.
- **Câu adaptive còn thiếu so với yêu cầu** (TB 4,8/6): đã tìm ra nguyên nhân (mục 7.10) nhưng cách sửa bằng prompt không giúp; vẫn thiếu.

### 7.9. Truy hồi trên kho lớn và reranker (`experiments/run_large_store.py`, `results/large_store.md`)

Thiết lập: giữ 12 tài liệu của mục 7.6 và thêm **80 tài liệu gây nhiễu** (40 chủ đề × 2 ngôn ngữ) do nemotron sinh, cùng miền giáo dục (nội quy thư viện, học phí, thẻ học viên, giờ căng tin, lịch thi…), mỗi tài liệu ~300 từ có số liệu, giờ giấc, tên giả. Kho thành **271 đoạn** (kho 7.6 chỉ ~44 đoạn, gấp khoảng 6 lần). Tài liệu gây nhiễu **cố ý có thông tin gần giống nhưng khác giá trị** (ví dụ thư viện đóng cửa lúc khác) nên khó hơn kho "sạch". Cùng 59 câu có đáp án × 3 kiểu câu hỏi (orig, para, cross) như 7.6. Thêm bộ truy hồi **rerank**: lấy 10 đoạn đầu của dense, nemotron (thinking tắt, temperature 0) chấm điểm 0–10 cho từng đoạn xem có nêu đáp án không, xếp lại, lấy top-3.

| Bộ truy hồi | Kiểu | hit@1 | hit@3 | hit@5 | Giây truy hồi/câu |
|---|---|---|---|---|---|
| bm25 | orig | 78% | 97% | 100% | 0,00 |
| bm25 | para | 17% | 27% | 32% | 0,00 |
| bm25 | cross | 0% | 0% | 0% | 0,00 |
| dense | orig | 49% | 69% | 83% | 0,00 |
| dense | para | 29% | 41% | 49% | 0,00 |
| dense | cross | 27% | 42% | 56% | 0,00 |
| hybrid | orig | 69% | 92% | 98% | 0,00 |
| hybrid | para | 20% | 39% | 63% | 0,00 |
| hybrid | cross | 2% | 3% | 5% | 0,00 |
| rerank | orig | 59% | 85% | 92% | 12,7 |
| rerank | para | 46% | 66% | 71% | 4,1 |
| rerank | cross | 41% | 64% | 69% | 3,5 |

(n = 59 mỗi dòng; khoảng tin cậy Wilson đầy đủ ở `large_store.md`, ví dụ dense para hit@3 41% có CI 29–53, rerank para hit@3 66% có CI 53–77. Thời gian orig của rerank có kèm lần nạp model lúc bắt đầu nên cao hơn hai kiểu còn lại; thời gian truy hồi thuần của dense/bm25/hybrid không đáng kể so với thời gian gọi model.)

Câu trả lời end-to-end (top-3, cùng luật SYSTEM và few-shot như 7.5):

| Bộ truy hồi | Kiểu | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu, 20 câu) |
|---|---|---|---|
| dense | orig | 42/59 (71%) | 13/20 (65%) |
| dense | para | 24/59 (41%) | - |
| rerank | orig | 49/59 (83%) | 14/20 (70%) |
| rerank | para | 38/59 (64%) | - |

Rerank so với dense (bootstrap ghép cặp 95%): orig +11,9 điểm % [+1,7, +22,0], para +23,7 điểm % [+13,6, +35,6]; cả hai có ý nghĩa.

Giới hạn trên của reranker (gold có nằm trong tập ứng viên không, n = 59 mỗi ô):

| Tập ứng viên | orig | para | cross |
|---|---|---|---|
| dense top-5 | 83% | 49% | 56% |
| dense top-10 (tập reranker dùng) | 92% | 76% | 73% |
| dense top-20 | 98% | 90% | 88% |
| hybrid top-10 | 100% | 73% | 12% |
| dense top-5 + bm25 top-5 | 100% | 54% | 56% |

Nhận xét:
- **Kho lớn làm dense suy giảm đáng kể:** hit@3 của dense giảm từ 95% (orig), 90% (para), 85% (cross) ở kho 44 đoạn (mục 7.6) xuống 69%, 41% và 42% ở kho 271 đoạn. Tài liệu gây nhiễu cùng miền, cùng loại thông tin nên các đoạn gần nghĩa chen lên trên. Hai điều kiện khác nhau (kho sạch so với kho có nhiễu cố ý), nên đây là so sánh độ khó chứ không chỉ riêng kích thước kho.
- **BM25 mạnh với câu bám từ ngữ tài liệu** (hit@3 97% ở orig, hơn cả dense 69% và hybrid 92%) nhưng sụp ở `para` (27%) và `cross` (0%). Hybrid hơn dense ở orig và xấp xỉ ở para, nhưng gần như mất khả năng xuyên ngôn ngữ (3%). Với kho lớn, dense thuần không còn là lựa chọn tốt nhất cho câu hỏi cùng ngôn ngữ bám sát từ ngữ; đây là điều chỉnh so với kết luận ở 7.6 (kho nhỏ).
- **Reranker bằng LLM là cải thiện lớn nhất cho câu hỏi khó:** hit@3 từ 41% lên 66% (para) và từ 42% lên 64% (cross); end-to-end tăng 23,7 điểm % ở para. hit@5 của rerank (92%, 71%, 69%) gần chạm trần của tập ứng viên dense top-10 (92%, 76%, 73%), nên điểm nghẽn tiếp theo là tập ứng viên chứ không phải bộ xếp lại. Đổi lại mỗi câu hỏi tốn thêm khoảng 3,5–4 s (10 lời gọi model nhỏ).
- hit@1 vẫn thấp ở câu khó (46% para, 41% cross), đáp án nằm trong top-3 nhưng chưa luôn đứng đầu.

Hạn chế:
- Tài liệu gây nhiễu do nemotron sinh, có thể mâu thuẫn với tài liệu thật theo cách không thật sự gặp ở người học; "gold nằm trong top-k" chỉ đo đoạn có câu căn cứ, không đo việc đoạn nhiễu có đáp án khác nhưng hợp lý (khi đó câu trả lời end-to-end sai dù hit đúng).
- Reranker và bộ sinh câu trả lời cùng là nemotron; chưa thử reranker chuyên dụng (cross-encoder) hay model lớn hơn, và chưa chạy rerank với 20 ứng viên (trần 98%, 90%, 88%) nên chưa biết tăng ứng viên cải thiện được bao nhiêu và tốn bao nhiêu thời gian.
- Mẫu 59 câu, một lần chạy, một seed; câu `para` và `cross` do model sinh (đã lọc tay ở 7.8 nhưng mục này chưa loại các câu bị gắn cờ).
- **Chưa tích hợp vào ứng dụng:** đây là thực nghiệm; pipeline thật của app vẫn dùng dense top-3, chưa có bước rerank. Thêm rerank vào `rag_service` cần quyết định riêng vì tốn thêm vài giây mỗi câu hỏi.

**Rerank với 20 ứng viên (2026-12, cùng kho 271 đoạn, cùng 59 câu × 3 kiểu).** Chạy `LS_CANDIDATES=20` (kết quả `large_store_c20.jsonl`, so sánh `run_large_store.py compare`):

| Ứng viên | Kiểu | hit@1 | hit@3 | hit@5 | Giây/câu | Đúng end-to-end |
|---|---|---|---|---|---|---|
| 10 | orig | 59% | 85% | 92% | 12,7* | 83% |
| 10 | para | 46% | 66% | 71% | 4,1 | 64% |
| 10 | cross | 41% | 64% | 69% | 3,5 | - |
| 20 | orig | 61% | 90% | 97% | 8,9 | 88% (52/59) |
| 20 | para | 46% | 73% | 81% | 9,7 | 66% (39/59) |
| 20 | cross | 42% | 71% | 81% | 7,4 | - |

(*thời gian orig ở 10 ứng viên có kèm lần nạp model lúc bắt đầu chạy; so sánh thời gian đúng hơn ở hai kiểu para và cross.)

Δ đúng end-to-end (20 − 10) theo cặp: orig +5,1 điểm % [0,0, +11,9]; para +1,7 điểm % [−6,8, +10,2]; cả hai khoảng chứa 0 hoặc nằm sát 0, **chưa chứng minh được cải thiện đáng tin**. Truy hồi thì tăng ở hit@3 và hit@5 (para 66% → 73% và 71% → 81%; cross 64% → 71% và 69% → 81%; orig 85% → 90% và 92% → 97%), nhưng hit@1 gần như không đổi (46% para, 41–42% cross). Nghĩa là thêm ứng viên đưa thêm đoạn có đáp án vào top-5 chứ không đẩy nó lên đầu, và vì bộ sinh chỉ dùng top-3 nên lợi ích end-to-end rất nhỏ. Thời gian xấp xỉ gấp đôi (para 4,1 → 9,7 s, cross 3,5 → 7,4 s mỗi câu): **không đáng** với cấu hình này.

Hạn chế: lần chạy 20 ứng viên gặp lỗi `std::bad_alloc` của Ollama 0.40.24 với nemotron ở một vài đoạn cụ thể (lặp lại được, cả khi bỏ ràng buộc JSON), lúc máy còn rất ít RAM trống (~0,7–1 GB trên 16 GB). Script lùi về gọi không ràng buộc rồi lấy số nguyên đầu tiên, và chấm 0 khi vẫn lỗi; đoạn cuối của lần chạy ghi nhận ít nhất 3 lần lùi và 1 lần chấm 0 (số đếm của các đoạn chạy trước bị mất do phải chạy lại sau lỗi), nên kết quả 20 ứng viên có thể bị thiệt nhẹ ở vài câu. Các hạn chế khác như ở mục 7.9 (mẫu 59 câu, một lần chạy, reranker cùng là nemotron).

**Tích hợp vào ứng dụng (2026-12).** Rerank 10 ứng viên đã nằm trong đường chạy thật của RAG chat:
- `rag_service.retrieve_relevant_chunks(..., rerank=True)` lấy `rag_rerank_candidates` = 10 đoạn gần nhất bằng pgvector, `llm_service.rerank_passages` (nemotron, thinking tắt, temperature 0, cùng prompt đã đo) chấm 0–10 từng đoạn, và trả `rag_rerank_top_k` = 3 đoạn điểm cao nhất (bằng điểm giữ thứ tự vector). Cấu hình ở `app/core/config.py` (`RAG_RERANK_ENABLED`, `RAG_RERANK_CANDIDATES`, `RAG_RERANK_TOP_K`).
- `notebook_chat_service.send_message` chỉ bật rerank khi trả lời bằng model local (`provider` là ollama); chọn Gemini thì giữ top-5 theo vector như trước.
- **Đổi hành vi so với trước:** chat gửi 3 đoạn (đã rerank) thay vì 5 đoạn theo vector, đúng cấu hình đã đo (top-3 sau rerank 10).
- Khi rerank lỗi (Ollama tắt/timeout) thì lùi về thứ tự vector, không làm hỏng câu trả lời; đoạn nào Ollama trả lỗi 5xx (`bad_alloc` đã gặp ở 7.9) được chấm 0 thay vì hỏng cả lượt.
- Kiểm thử: `tests/test_rerank.py` (thứ tự theo điểm, giữ thứ tự khi bằng điểm, chấm 0 khi lỗi 5xx, lỗi khi Ollama tắt, lùi về thứ tự vector, tắt bằng cấu hình). Chạy thật với Ollama: rerank 10 đoạn mất 4,3 s khi model đã nóng (lần đầu sau khi khởi động 48 s do nạp model), đúng đoạn chứa đáp án lên đầu ở thử nghiệm một câu.
- **Chưa đo lại end-to-end qua API/web thật**: số liệu +23,7 điểm % là từ thực nghiệm offline (mục 7.9), chưa kiểm trên đường chạy của app với tài liệu người dùng tải lên; và chưa có cơ chế đo độ trễ chat thực tế sau khi thêm rerank.

**Độ trễ chat có rerank, đo qua API thật (2026-12, `experiments/run_chat_latency.py`, `results/chat_latency.md`).** Hai server cùng mã và cùng DB trong container: cổng 8000 bật rerank (mặc định) và cổng 8001 tắt (`RAG_RERANK_ENABLED=false`, top-5 theo vector). Mỗi bên có một người dùng và một tài liệu .docx là sổ tay tiếng Việt 1360 từ (khoảng 12 đoạn, đủ hơn 10 ứng viên nên rerank chạy thật), gọi `POST /api/documents/{id}/chat` với `provider=ollama`, gồm cả nhúng câu hỏi bằng bge-m3, pgvector, và sinh bằng nemotron. 16 câu có đáp án và 4 câu ngoài tài liệu, hai cấu hình xen kẽ thứ tự, mỗi bên chạy một lượt khởi động không tính. Có kịch bản 3 người hỏi cùng lúc (3 vòng).

| Kịch bản | Cấu hình | Số lượt | Giây TB | Trung vị | p90 | Lớn nhất | Đúng (có đáp án) | Số nguồn TB |
|---|---|---|---|---|---|---|---|---|
| tuần tự | vector (không rerank) | 20 | 0,6 | 0,5 | 1,0 | 1,1 | 16/16 | 5,0 |
| tuần tự | rerank | 20 | 3,8 | 3,6 | 4,6 | 4,7 | 16/16 | 3,0 |
| 3 người cùng lúc | vector | 9 | 1,1 | 1,1 | 1,4 | 1,4 | 7/7 | 5,0 |
| 3 người cùng lúc | rerank | 9 | 9,2 | 9,4 | 10,5 | 10,5 | 7/7 | 3,0 |

Chênh lệch theo cặp (rerank − vector), tuần tự, n = 20 câu hỏi: +3,3 s, khoảng tin cậy bootstrap 95% [+3,1, +3,4]. Rerank làm một câu hỏi chậm hơn khoảng 6 lần (0,6 → 3,8 s), khớp ước lượng offline ~3,5–4 s. Khi 3 người hỏi cùng lúc, độ trễ mỗi người lên 9,2 s (so với 1,1 s) vì 30 lời gọi chấm điểm của ba yêu cầu xếp hàng trên một GPU (mỗi yêu cầu vẫn chạy 10 lời gọi tuần tự); `OLLAMA_NUM_PARALLEL=4` không giúp được nhiều ở đây.

Hạn chế:
- Tài liệu này đơn giản (mỗi mục một sự kiện, câu hỏi bám từ ngữ) nên độ đúng đã chạm trần 100% ở cả hai cấu hình; đo này **chỉ cho biết chi phí độ trễ, không cho thấy lợi ích chất lượng của rerank** (lợi ích +23,7 điểm % chỉ có ở thực nghiệm offline trên kho lớn và câu hỏi diễn đạt lại).
- Một tài liệu, một người dùng mỗi bên, 20 câu hỏi; ba vòng đồng thời chỉ có 9 lượt mỗi cấu hình. Độ trễ ở kho lớn hơn có thể khác (rerank luôn chấm đúng 10 đoạn nên chi phí rerank gần cố định theo số ứng viên, còn truy hồi vector tăng chậm).
- Hai server dùng chung GPU và được đo xen kẽ, nhưng mỗi lượt vẫn có thể bị ảnh hưởng bởi trạng thái model (nạp lại bge-m3 và nemotron xen nhau).
- Phép đo để lại 2 tài khoản `lat_*@example.com` và 2 tài liệu trong DB dev; đã xóa sau đó.

**Quyết định:** vì chậm thêm 3,3 s (1 người) và 8 s (3 người cùng lúc) mà chưa đo được lợi ích trên tài liệu thật của người dùng, `RAG_RERANK_ENABLED` mặc định **tắt** (`false`); chat dùng top-5 vector như trước. Bật lại bằng `RAG_RERANK_ENABLED=true` khi kho tài liệu lớn hoặc câu hỏi hay diễn đạt lại.

### 7.10. Nguyên nhân đề adaptive thiếu câu (`experiments/run_adaptive_funnel.py`, `results/adaptive_funnel*.md`)

Bọc các hàm của `llm_service` để đếm số câu còn lại sau từng bước của `generate_adaptive_quiz` (6 hồ sơ, yêu cầu 6 câu, sinh 7). Hai lần chạy độc lập (24 đề và 18 đề):

| Bước | 24 đề | 18 đề |
|---|---|---|
| Model sinh ra | 7,00 | 7,00 |
| Sau lọc chép câu sai | 6,33 | 6,22 |
| Hợp lệ (4 lựa chọn khác nhau) | 4,83 | 5,22 |
| Giải lại khớp đáp án sinh | 3,38 | 4,17 |
| Trả về người học | 4,29 | 4,33 |
| Đề đủ 6 câu | 2/24 | 6/18 |

Nguyên nhân: mỗi đề mất khoảng 0,7 câu vì **chép nguyên câu sai** của người học (14 câu trong 18 đề, dù prompt cấm), khoảng 1,0–1,5 câu vì **lặp lại một lựa chọn** (`duplicate_options` chiếm 18/18 câu không hợp lệ; không có lý do nào khác như thiếu lựa chọn hay chỉ số sai), và khoảng 1,0–1,5 câu vì **giải lại không khớp**. Phần giải lại không khớp là bước kiểm chứng làm đúng việc: đọc các câu bị loại thấy nhiều câu đáp án sinh sai (ví dụ "I ___ that movie last week" khóa "have seen") hoặc nhiều đáp án chấp nhận được (fun/funny, bring/take, It's/Its). Vậy thiếu câu là do model nhỏ sinh câu hỏng, không phải lỗi pipeline; cả ba bước đều không có lỗi lập trình.

Thử sửa duplicate bằng prompt (thêm "4 lựa chọn phải khác nhau, không lặp lại câu hỏi làm lựa chọn"), đo xen kẽ 24 cặp (`adaptive_funnel_ab.md`): số câu trả về **3,54 so với 4,00** (chênh −0,46, khoảng tin cậy bootstrap [−1,25, +0,38]), đề lặp lựa chọn 1,83 so với 1,62 câu, chậm +2,1 s. Không có tác dụng (nếu có thì là xấu đi, nhưng khoảng tin cậy chứa 0), **đã gỡ khỏi prompt**. Giữa các lần chạy, cùng cấu hình cho 4,0–4,3 câu/đề, tức dao động tự nhiên khoảng ±0,3.

Hướng chưa thử: gọi bổ sung một lần sinh cho số câu còn thiếu (thêm khoảng 10–20 s khi thiếu, mà thiếu ở khoảng 70% đề), hoặc sinh từng câu riêng. Cả hai đổi thời gian lấy số câu; chưa làm vì chưa rõ người học cần đề đủ 6 câu hay đề nhanh hơn.
### 7.11. Mô phỏng người học nhiều ngày trên pipeline thật (`experiments/run_learner_sim.py`, `results/learner_sim.md`)

**Mục đích.** Các phép đo 7.7 và 7.8 chỉ xem từng đề riêng lẻ. Mục này chạy cả vòng của Adaptive Learning Engine nhiều ngày liền bằng **mã thật của app** trên **DB thật**: `generate_quiz` (xếp hạng lỗi theo `error_priority`, nemotron sinh đề, kiểm chứng đáp án), `submit_quiz_attempt` (chấm, tăng level lỗi làm đúng, ghi lỗi mới khi sai), và `error_priority` tính lại mỗi ngày sau khi "tuổi" lỗi tăng thêm 1 ngày. Chỉ phần **người học** là mô hình giả định.

**Mô hình người học (giả định, không phải dữ liệu thật).** 6 khái niệm yếu = 6 lỗi của hồ sơ (cùng 6 hồ sơ của 7.7), độ thuần thục ban đầu `m ~ Beta(2,6)` (trung bình 0,25), tốc độ học `eta` lognormal quanh 0,2. Trả lời đúng câu nhắm khái niệm `c` với xác suất `0,25 + 0,75·m[c]` (đoán 25%); câu không nhắm khái niệm nào đúng 85%. Mỗi câu luyện có phản hồi: `m[c] += eta·(1 − m[c])`. Quên: mỗi ngày `m[c] *= exp(−1/S)`, `S = 4·(1 + 0,6·số lần đã luyện c)` ngày, nên luyện nhiều lần giúp nhớ lâu hơn. Đi học 75% số ngày (lịch cố định theo người học), 12 ngày, 6 câu mỗi buổi. 8% câu hỏng (đáp án sinh sai hoặc mơ hồ, theo 7.10) làm đoán 25% và không học được gì. Kiểm tra cuối: bài 6 câu cố định (mỗi khái niệm một câu), chấm ngay và chấm trễ 3 ngày.

**Điểm lấy từ phép đo thật.** Tỉ lệ câu thực sự luyện đúng lỗi được gắn thẻ lấy từ nhãn tay ở 7.8: đề thích ứng 20/20 (dùng 0,9, bảo thủ), đề chung 4/20 (dùng 0,2). Hai số này là **đầu vào** của mô phỏng, nên chênh lệch thích ứng so với chung có một phần do chính chúng quyết định.

**Thiết kế.** 6 hồ sơ × 2 seed = 12 người học; mỗi người đi qua 4 nhánh với cùng tham số, cùng lịch đi học và nhiễu: `none` (không luyện), `generic` (28 đề chung có sẵn của app cho người chưa có lỗi), `random` (đúng đường chạy của app nhưng chọn ngẫu nhiên trong các lỗi thay vì theo ưu tiên), `adaptive` (app đầy đủ). So sánh theo cặp, bootstrap 95%.

| Nhánh | Số buổi TB | Lỗi sinh đề | Điểm kiểm tra ngay | Điểm kiểm tra trễ 3 ngày | Câu nhắm đúng khái niệm yếu | Khái niệm yếu đã luyện (/6) |
|---|---|---|---|---|---|---|
| none | 0 | 0 | 0,262 | 0,256 | - | 0,0 |
| generic | 9,2 | 0 | 0,388 | 0,350 | 23% | 5,0 |
| random | 9,2 | 0 | 0,597 | 0,546 | 87% | 5,7 |
| adaptive | 9,2 | 0 | 0,558 | 0,516 | 85% | 5,7 |

Chênh điểm kiểm tra trễ theo cặp (cùng người học): adaptive − none **+0,260** [+0,228, +0,290], hơn ở 12/12 người; adaptive − generic **+0,166** [+0,141, +0,191], hơn ở 12/12; random − generic +0,196 [+0,156, +0,239]; **adaptive − random −0,030 [−0,063, +0,002], adaptive hơn ở chỉ 4/12 người**.

**Diễn giải.**
- Toàn bộ 48 lượt chạy không có lần sinh đề nào lỗi, đề luôn có câu và app ghi nhận đúng lỗi mới, tăng level, tính lại hàng đợi qua 12 ngày. Pipeline chạy ổn định nhiều ngày liền, điều 7.7 chưa kiểm tra.
- Đề sinh từ lỗi của người học (random, adaptive) cho điểm kiểm tra trễ cao hơn đề chung khoảng 0,17–0,20 điểm (thang 0–1) và phủ 5,7/6 khái niệm yếu so với 5,0. Mức chênh này **đến chủ yếu từ việc đề chung chỉ trúng lỗi của người học 20% (đầu vào mô phỏng)**; mô phỏng cho biết hệ quả của tỉ lệ đó trên nhiều ngày chứ không chứng minh tỉ lệ đó.
- **Hàng đợi ưu tiên không có lợi thế so với chọn ngẫu nhiên** trong thiết lập này (−0,030, khoảng tin cậy chứa 0, adaptive kém hơn ở 8/12 người). Lý do: app chỉ đưa tối đa 8 lỗi vào prompt (`_MAX_SOURCE_ERRORS = 8`) mà mỗi hồ sơ chỉ có 6 lỗi (cộng ít lỗi mới sinh ra), nên hầu như mọi lỗi đều được chọn bất kể thứ tự. Hàng đợi chỉ có tác dụng khi người học có nhiều hơn 8 lỗi; chưa đo trường hợp đó.

**Hạn chế.** (1) Người học là mô hình giả định với tham số do người làm đặt (đoán 25%, tốc độ học, đường cong quên), chưa hiệu chỉnh bằng dữ liệu thật; đổi tham số có thể đổi độ lớn kết quả. (2) Tỉ lệ nhắm đúng khái niệm lấy từ mẫu 20 câu mỗi nhánh của một người chấm không mù. (3) "Khái niệm" bị đơn giản hóa thành đúng 6 lỗi của hồ sơ, không có chuyển giao giữa các khái niệm. (4) 12 người học (6 hồ sơ × 2 seed), khoảng tin cậy phản ánh dao động giữa các người học mô phỏng, không phải giữa người thật. (5) Không thay được thử nghiệm với người học thật. Một lần chạy đầu bị hỏng vì Ollama tự cập nhật giữa chừng nên 21 lượt lỗi kết nối bị loại và chạy lại; số liệu trên chỉ gồm các lượt hợp lệ.

### 7.12. Mô phỏng với người học có nhiều lỗi (18 lỗi > giới hạn 8 của app) (`SIM_PROFILES=big`, `results/learner_sim_big.md`)

**Câu hỏi.** Ở 7.11 hàng đợi ưu tiên không hơn chọn ngẫu nhiên, và tôi giải thích bằng việc mỗi hồ sơ chỉ có 6 lỗi nên app (tối đa 8 lỗi vào đề, `_MAX_SOURCE_ERRORS`) gần như dùng hết lỗi bất kể thứ tự. Mục này kiểm tra giải thích đó: ghép 3 hồ sơ cũ thành 4 hồ sơ **18 lỗi**, mỗi hồ sơ 3 seed = 12 người học, mọi thứ khác giữ nguyên 7.11 (cùng mô hình người học, 12 ngày, 4 nhánh, so sánh theo cặp). Với 18 lỗi mà mỗi đề chỉ chứa 8 lỗi, thứ tự ưu tiên giờ quyết định lỗi nào được luyện.

| Nhánh | Điểm kiểm tra ngay | Điểm kiểm tra trễ 3 ngày | Câu nhắm đúng khái niệm yếu | Khái niệm yếu đã luyện (/18) |
|---|---|---|---|---|
| none | 0,262 | 0,256 | - | 0,0 |
| generic | 0,299 | 0,281 | 18% | 6,5 |
| random | 0,418 | 0,378 | 86% | 14,4 |
| adaptive | 0,399 | 0,368 | 87% | 9,8 |

Chênh điểm kiểm tra trễ theo cặp: adaptive − none **+0,113** [+0,098, +0,127], hơn ở 12/12; adaptive − generic **+0,087** [+0,074, +0,099], hơn ở 12/12; random − generic +0,097 [+0,084, +0,107]; **adaptive − random −0,009 [−0,019, +0,000], adaptive hơn ở 5/12 người học**. Cả 48 lượt chạy không có lần sinh đề nào lỗi.

**Kết luận.** Giải thích ở 7.11 **không đúng một mình**: dù có 18 lỗi, hàng đợi ưu tiên vẫn không hơn chọn ngẫu nhiên (chênh −0,009, khoảng tin cậy chạm 0). Điểm đáng chú ý là độ phủ: hàng đợi ưu tiên chỉ luyện **9,8 trong 18 khái niệm** còn chọn ngẫu nhiên luyện **14,4**. Hàng đợi dồn luyện vào cùng một nhóm lỗi đầu hàng, vì điểm ưu tiên (`60/(1+level)` + điểm "mới xảy ra" nếu level 0 + 5·số lỗi cùng loại, tối đa 30) chỉ đổi khi người học làm đúng câu của lỗi đó (level tăng); lỗi nằm ngoài top 8 không được luyện nên điểm của chúng gần như không đổi. Hệ quả là các khái niệm ngoài top 8 bị bỏ đói trong 12 ngày, trong khi ngẫu nhiên tự trải đều. So với đề chung, cả hai cách dùng lỗi của người học đều tốt hơn rõ (+0,09 đến +0,10 điểm), vì đề chung chỉ trúng lỗi của người học 18–20% (đầu vào mô phỏng).

**Đề xuất (chưa làm, chưa đo).** Nếu muốn hàng đợi có giá trị thật so với ngẫu nhiên, điểm ưu tiên cần phản ánh mức nắm của người học và khoảng thời gian từ lần luyện gần nhất (kiểu lặp lại ngắt quãng), ví dụ cộng điểm theo số ngày kể từ lần luyện cuối và trừ điểm cho lỗi vừa được luyện, để lỗi đã luyện nhường chỗ cho lỗi chưa được luyện. Hiện tại điểm không có thành phần nào về lần luyện gần nhất.

**Hạn chế.** Như 7.11: người học là mô hình giả định (các tham số chưa hiệu chỉnh bằng dữ liệu thật); tỉ lệ nhắm đúng khái niệm là đầu vào lấy từ mẫu nhỏ; hồ sơ 18 lỗi do ghép 3 hồ sơ nên các khái niệm độc lập với nhau; 12 người học mô phỏng. Kết luận "hàng đợi không hơn ngẫu nhiên" chỉ đúng trong mô hình này, và nếu người học thật quên và nhớ khác mô hình thì ưu tiên theo level có thể hiệu quả hơn.

### 7.13. Thử sửa điểm ưu tiên: trừ điểm lỗi vừa được luyện (không có tác dụng, đã gỡ)

**Giả thuyết từ 7.12.** Hàng đợi ưu tiên chỉ luyện 9,8/18 khái niệm vì điểm không có thành phần nào về lần luyện gần nhất, nên các lỗi đầu hàng chiếm đề mãi. Thử sửa: thêm tham số `last_practiced` vào `error_priority`, trừ `20 · max(0, 1 − số ngày kể từ lần luyện / 7)` điểm (lỗi vừa luyện nhường chỗ cho lỗi chưa luyện, hết trừ sau 7 ngày). Lần luyện gần nhất suy ra từ các bảng đã có (`quizzes.questions[].error_id` nối `quiz_attempts.completed_at`), không cần cột mới hay migration. Hai tham số (20 và 7 ngày) chọn trước, đo **một lần**, không chỉnh theo kết quả.

**Đo.** Cùng 12 người học 18 lỗi của 7.12, thêm nhánh `rest` chạy trên mã app đã sửa (mô phỏng cũng lùi `completed_at` của các lượt làm đề mỗi ngày để "ngày trôi qua" đúng). Bốn nhánh cũ giữ nguyên số liệu 7.12 (cùng người học, cùng seed). Toàn bộ 60 lượt không lỗi sinh đề.

| Nhánh | Điểm kiểm tra trễ 3 ngày | Khái niệm yếu đã luyện (/18) | Giây mỗi đề |
|---|---|---|---|
| generic | 0,281 | 6,5 | - |
| random | 0,378 | 14,4 | 19,1 |
| adaptive (điểm cũ) | 0,368 | 9,8 | 19,6 |
| rest (điểm có trừ lỗi vừa luyện) | 0,369 | 11,9 | 28,1 |

Chênh theo cặp: **rest − adaptive +0,001 [−0,012, +0,014]**, rest hơn ở 8/12 người học; rest − random −0,008 [−0,024, +0,009]; rest − generic +0,089 [+0,070, +0,107].

**Kết luận.** Điểm trừ mở rộng độ phủ (11,9 so với 9,8 khái niệm) nhưng **không cải thiện điểm kiểm tra** (+0,001, khoảng tin cậy chứa 0), vẫn ngang chọn ngẫu nhiên. Vì vậy giả thuyết "độ phủ thấp là nguyên nhân làm hàng đợi không hơn ngẫu nhiên" **không được xác nhận trong mô hình này**: hơn nữa, ngẫu nhiên phủ 14,4 khái niệm mà điểm chỉ hơn 0,01. Có thể điểm số ít phụ thuộc vào việc phủ đều hơn là vào tổng số lần luyện nhắm đúng (cả ba nhánh dùng lỗi đều có ~86–89% câu nhắm đúng), hoặc mô hình người học (mỗi lần luyện cùng một mức tăng) không phân biệt luyện lặp với luyện trải đều. Mã app **đã hoàn lại** về điểm ưu tiên cũ (không để lại thay đổi chưa chứng minh); nhánh `rest` trong `run_learner_sim.py` còn nhưng giờ giống `adaptive`. Cũng chậm hơn: 28,1 so với 19,6 giây mỗi đề (có thể do máy bận lúc chạy; không đo xen kẽ).

**Hạn chế và ý nghĩa cho khóa luận.** Một lần đo duy nhất với hai tham số chọn trước; chưa thử các giá trị khác, và mô hình người học là giả định nên một kết luận "không có tác dụng" chỉ đúng trong mô hình đó. Điều có thể nói trung thực trong báo cáo: **giá trị cá nhân hóa đo được nằm ở việc đề được sinh từ lỗi của chính người học (so với đề chung, +0,09 đến +0,17 điểm trong mô phỏng), chưa phải ở thứ tự ưu tiên của hàng đợi**, vì thứ tự ưu tiên hiện chưa chứng minh hơn chọn ngẫu nhiên.

### 7.14. Cá nhân hóa từ tài liệu người dùng: đề luyện sinh từ chính tài liệu của người học (`experiments/run_doc_personalization.py`, `results/doc_personalization*.md`)

**Tính năng.** `POST /api/adaptive/quizzes/generate` nhận thêm `document_id` (tùy chọn, tương thích ngược). Có `document_id` thì `adaptive_service.generate_quiz` (1) xếp hạng lỗi của người học như cũ, (2) với mỗi lỗi chọn đoạn tài liệu của người học chứa nhiều **từ khóa của lỗi** nhất (từ khác nhau giữa câu sai và câu đúng, như make/do; chỉ lùi về truy hồi embedding khi lỗi không có từ khóa, vì chủ đề ngữ pháp như "articles" không nằm trong nội dung đoạn văn), (3) `llm_service.generate_document_quiz` viết câu hỏi điền chỗ trống từ **câu có thật trong các đoạn đó**, (4) bộ lọc loại câu có `source_sentence` không nằm nguyên văn trong đoạn, câu không phải điền chỗ trống, và câu mà điền đáp án đúng vào ô trống không khôi phục đúng câu gốc (nên đáp án đúng luôn là từ có thật trong tài liệu), (5) kiểm chứng đáp án như đề thường. Chấm điểm, tăng level lỗi, ghi lỗi mới dùng lại mã cũ. Không đổi schema DB; câu hỏi có thêm `source_sentence` hiển thị được cho người học. Có 5 test mới (26 test adaptive qua).

**Đo.** 6 hồ sơ lỗi của 7.7, mỗi hồ sơ là một user thật với 6 lỗi và 3 tài liệu tiếng Anh đã ingest như app (handbook Northgate 1078 từ và hai tài liệu nhỏ do nemotron sinh), 3 lần mỗi (hồ sơ, tài liệu). Đối chứng: đề thích ứng thường không tài liệu (18 đề). Ba phiên bản lần lượt:

| Phiên bản | Đề lỗi | Câu mỗi đề | Câu bám tài liệu | Câu chứa từ khóa lỗi từ vựng | Giây mỗi đề |
|---|---|---|---|---|---|
| Đối chứng: đề thích ứng không tài liệu | 0/18 | 4,50 | 0/81 (0%) | 20/81 (25%) | 21,0 |
| Bật suy luận (think) | 30/54 | - | - | - | 58,0 |
| Tắt suy luận, chưa có bộ lọc khôi phục câu | 3/54 | 3,17 | 171/171 (100%) | 31/171 (18%) | 12,9 |
| Tắt suy luận + bộ lọc khôi phục câu + sinh dư 3 | 3/54 | 2,30 | 124/124 (100%) | 9/124 (7%) | 16,1 |

**Hai lỗi tìm ra và sửa.** (1) Bật suy luận thì 30/54 đề lỗi JSON: prompt có đoạn tài liệu (~790 token) cộng suy luận (~2500 token) vượt `num_ctx = 4096`, đầu ra bị cắt (đo trực tiếp: `done_reason=length`, 3306 token sinh ra; tắt suy luận 1109 token, JSON hợp lệ). Đề từ tài liệu vì thế tắt suy luận. (2) Chưa có bộ lọc khôi phục câu, đọc mẫu thấy nhiều câu khóa đáp án lệch câu gốc (ví dụ "run ______ for everyone" khóa `fun`, trong khi tài liệu viết `smoothly`); bộ lọc khôi phục câu loại hết các câu đó và đảm bảo đáp án đúng chính là từ trong tài liệu.

**Kết luận trung thực.** Phần "từ tài liệu người dùng" đạt: mọi câu (124/124) lấy từ câu có thật trong tài liệu, đáp án đúng chắc chắn đúng với tài liệu, đề sinh nhanh hơn đề thường (16 so với 21 giây). Phần "cá nhân hóa theo lỗi" **yếu hơn đề thường**: (a) chỉ 2,30 câu mỗi đề so với 4,50, chỉ 2/54 đề đủ 6 câu; (b) câu chứa cặp từ lỗi từ vựng 7% so với 25%; (c) kiểm tay 12 câu của 6 đề đầu (lần 0), trợ lý thấy 4/12 câu luyện một lỗi của hồ sơ (ví dụ giới từ chỉ thời gian "held ___ Monday" cho hồ sơ có lỗi in/on Monday, và "we currently ___ twenty" cho lỗi chia động từ ngôi thứ ba), còn lại là câu ngữ pháp chung không nhắm lỗi nào; so với nhãn tay 20/20 của đề thường ở 7.8. Nguyên nhân: tài liệu chỉ chứa từ khóa của khoảng 35–43% lỗi có từ khóa (northgate 15/35, en15 12/35, en39 14/35), và model chọn ô trống tùy ý thay vì đúng từ khóa của lỗi.

**Hạn chế.** Mẫu nhỏ (6 hồ sơ, 3 tài liệu); kiểm tay một người, 12 câu, không mù, chỉ 6 đề đầu; chỉ số từ khóa chỉ phủ 11/36 lỗi; tài liệu thử là tiếng Anh viết sẵn cho thí nghiệm (2 trong 3 do model sinh), không phải tài liệu thật của người học; chưa có giao diện (chỉ API).

**Hướng tiếp (chưa làm).** Với lỗi có từ khóa, dựng câu hỏi theo cách xác định: lấy câu trong tài liệu có từ đúng của lỗi (ví dụ `do`), khoét đúng từ đó, đáp án gồm từ đúng, từ sai thường gặp (`make`) và các từ gây nhầm khác; như vậy câu luôn nhắm đúng lỗi và đáp án đúng chắc chắn, và LLM chỉ còn việc bổ sung phương án gây nhiễu. Chỉ áp dụng được khi tài liệu chứa từ khóa (khoảng 40% lỗi có từ khóa trong các tài liệu thử).

### 7.15. Câu hỏi dựng theo từ khóa của lỗi (không dùng LLM) cho đề từ tài liệu (`adaptive_service._keyword_cloze`, `results/doc_personalization*.md`)

**Cách làm.** Để sửa điểm yếu ở 7.14 (model chọn ô trống tùy ý, chỉ khoảng 1/3 câu trúng lỗi), `generate_quiz(..., document_id)` thử trước `_keyword_cloze`: với lỗi là một cặp từ nhỏ (câu sai và câu đúng khác nhau tối đa 2 từ mỗi phía, như a/an, go/goes, make/do, in/on, borrow/lend), lấy câu trong tài liệu chứa đúng một lần từ đúng của lỗi, khoét từ đó, lựa chọn gồm từ đúng và từ sai của chính lỗi (2-3 lựa chọn). Câu luôn trúng lỗi và đáp án luôn là từ có thật trong tài liệu, không tốn lần gọi LLM. Phần còn thiếu (lỗi không có cặp từ nằm trong tài liệu) được `generate_document_quiz` của 7.14 điền nốt. Có 1 test mới (27 test adaptive qua).

**Hai bản thử bị loại.** Bản đầu nhận mọi từ khác nhau giữa câu sai và câu đúng, và lấy từ nhiễu từ các lỗi khác của người học: 213 câu, 94% có đáp án là từ đúng của một lỗi, nhưng đọc mẫu thấy lựa chọn vô nghĩa ("Advices", "Saw", "Funny" cho ô trống của "of") và từ khóa nhiễu của lỗi viết lại cả câu ("many advices" -> "a lot of advice" cho ra `of`). Chỉ số 94% vì thế phóng đại và bản này không dùng (`doc_personalization_cloze_loose.*`). Bản sửa chỉ nhận lỗi cặp từ nhỏ, chỉ dùng từ của chính lỗi làm lựa chọn, và giới hạn câu tối đa 25 từ (tài liệu nhỏ không có dấu câu làm "câu" dài tới 40 từ).

**Đo** (cùng thiết lập 7.14: 6 hồ sơ x 3 tài liệu x 3 lần; đối chứng giữ nguyên 18 đề thường):

| Nhánh | Câu mỗi đề | Đề lỗi | Câu bám tài liệu | Câu dựng theo từ khóa | Ô trống là từ đúng của một lỗi | Giây mỗi đề |
|---|---|---|---|---|---|---|
| Đề thường (đối chứng) | 4,50 | 0/18 | 0% | 0 | 17/81 (21%) | 21,0 |
| 7.14: LLM chọn câu | 2,30 | 3/54 | 124/124 | 0 | - | 16,1 |
| 7.15: chỉ dựng theo từ khóa, thiếu thì để LLM | 2,61 | 1/54 | 141/141 | 51/141 | 57/141 (40%) | 11,3 |
| 7.15: từ khóa trước, LLM điền nốt phần thiếu (bản giữ trong code) | 2,81 | 3/54 | 152/152 (100%) | 51/152 (34%) | 57/152 (38%) | 13,7 |

**Kết quả.** Câu dựng theo từ khóa trúng lỗi 100% do cách dựng, nhưng chỉ có 51 trong 152 câu, và chỉ 15/54 đề có ít nhất một câu như vậy: toàn bộ ở 3 hồ sơ có lỗi cặp từ nhỏ (A2-articles, A2-spoken, B1-vocab); 3 hồ sơ còn lại (B1-tenses, B2-writing, B2-mixed) có lỗi là cả cấu trúc câu (thì, điều kiện, bị động), không có cặp từ để khoét nên không có câu nào. Phần LLM điền nốt giúp số câu tăng từ 2,61 lên 2,81 nhưng vẫn chỉ bằng 62% đề thường (4,50), và chỉ 6 trong 101 câu do LLM điền thuộc về một lỗi của hồ sơ. Trần của cách này đã đo ở 7.14: tài liệu chỉ chứa từ khóa của khoảng 34-43% lỗi có từ khóa.

**Hạn chế.**
- Lựa chọn chỉ 2-3 nên đoán mò dễ hơn (50% với 2 lựa chọn) so với 4 lựa chọn của đề thường.
- Cặp từ có thể cùng đúng trong một câu cụ thể (ví dụ "arrive on time" khóa `on` nhưng "in time" cũng đúng) vì không có bước kiểm chứng; đây là rủi ro thật của việc bỏ LLM.
- Chỉ số "ô trống là từ đúng của một lỗi" tính trên đáp án và lựa chọn, không phải đánh giá của người đọc.
- Chưa có giao diện chọn tài liệu; chưa thử với người học thật.

**Kết luận.** Với người học có lỗi cặp từ nhỏ và tài liệu chứa các từ đó, đề từ tài liệu nay luyện đúng lỗi bằng câu có thật trong tài liệu. Với lỗi cấu trúc câu và tài liệu không chứa từ khóa, đề từ tài liệu vẫn yếu hơn đề thường về cả số câu lẫn độ trúng lỗi, nên đề thường vẫn là lựa chọn mặc định (không truyền `document_id`).

### 7.16. Thử cả ba hướng tăng cá nhân hóa và ghép lại: theo dõi mức nắm, độ khó theo mức nắm, đề từ tài liệu (`results/learner_sim_big.md`, `results/difficulty.md`)

**Hướng 2: theo dõi mức nắm của từng lỗi.** `priority_queue_service.mastery` ước lượng xác suất người học còn nắm một lỗi từ lịch sử đúng/sai các câu luyện lỗi đó (lấy từ `quiz_attempts` ghép `quizzes`, không cần cột mới), theo kiểu Bayesian knowledge tracing có quên theo thời gian (đoán 25%, lỡ tay 10%, học thêm 15% mỗi lần luyện, độ bền 3 ngày nhân (1 + 0,5 lần luyện); cố ý khác tham số người học giả lập của 7.11 để bộ ước lượng không biết sẵn đáp án). Điểm ưu tiên = 60 nhân (1 trừ mức nắm) cộng điểm "mới" và điểm tần suất như cũ. Đo bằng mô phỏng 7.12 (12 người học, 18 lỗi, 12 ngày, pipeline thật), thêm nhánh `mastery` cạnh các nhánh cũ:

| Nhánh | Điểm kiểm tra trễ | Số khái niệm yếu đã luyện (/18) |
|---|---|---|
| none | 0,256 | 0,0 |
| generic | 0,281 | 6,5 |
| random | 0,378 | 14,4 |
| adaptive (điểm cũ) | 0,368 | 9,8 |
| mastery | 0,375 | 7,2 |

mastery − adaptive: +0,007 [−0,002; +0,015], hơn ở 9/12 người học; mastery − random: −0,003 [−0,016; +0,011]. Chênh lệch nhỏ và khoảng tin cậy chứa 0, mức phủ lại thấp hơn (7,2 so với 9,8): xếp hạng cố định cộng với việc model hay hỏi lại cùng vài lỗi trong 8 lỗi nguồn khiến các lỗi xếp thấp ít được luyện. Không có bằng chứng lợi ích nên **đã gỡ khỏi app** (bản vá lưu ở thư mục tạm của phiên làm việc).

**Hướng 3: độ khó theo mức nắm.** Thêm vào prompt sinh đề độ khó từng lỗi (easy với mức nắm dưới 0,4, medium, hard từ 0,7) kèm quy tắc viết câu theo độ khó. Đo bằng `run_difficulty.py`: 6 hồ sơ x 3 lần x 3 điều kiện (off, easy với mức nắm 0,1, hard với mức nắm 0,9), 54 đề; độ khó đo bằng tỉ lệ làm đúng của giám khảo độc lập llama3.1:8b (không thấy khóa):

| Điều kiện | Câu mỗi đề | Giám khảo làm đúng | Số từ đề bài | Giây mỗi đề |
|---|---|---|---|---|
| off | 4,72 | 42/85 (49%) | 11,1 | 19,2 |
| easy | 4,39 | 33/79 (42%) | 11,2 | 19,6 |
| hard | 4,39 | 50/79 (63%) | 16,5 | 29,1 |

hard − off: +0,142 [+0,006; +0,275], tức câu "hard" được giám khảo làm đúng NHIỀU hơn, ngược với kỳ vọng "khó hơn thì làm đúng ít hơn"; easy − off: −0,037 [−0,215; +0,128]. Đọc mẫu thấy điều kiện `off` có nhiều câu hỏng (lựa chọn trùng nhau, ví dụ hai lựa chọn "She is an student."), kéo tỉ lệ đúng xuống, trong khi câu "hard" dài hơn, dạng điền chỗ trống rõ nghĩa hơn. Vậy tỉ lệ làm đúng ở đây phản ánh chất lượng câu nhiều hơn độ khó, và prompt độ khó không tạo ra câu khó hơn như thiết kế; riêng "hard" tốn thêm khoảng 10 giây. **Đã gỡ khỏi app.** Hạn chế: giám khảo là một model nhỏ, không phải người học; chưa có thước đo độ khó nào ngoài tỉ lệ làm đúng của giám khảo.

**Hướng 1: đề từ tài liệu** (7.14, 7.15) giữ lại: là phần duy nhất cho thấy khác biệt, nhưng chỉ cho lỗi cặp từ nhỏ có trong tài liệu.

**Kết hợp tốt nhất tìm được.** Không có tổ hợp nào vượt hơn mức hiện tại ở các thước đo đã có: xếp hạng lỗi bằng `error_priority` cũ (thắng đề chung +0,087 [+0,074; +0,100] ở 12/12 người học, và chưa phân biệt được với chọn ngẫu nhiên, −0,009 [−0,020; 0,000]); đề thích ứng thường làm mặc định; khi người học chọn một tài liệu, dùng đề từ tài liệu (câu dựng theo từ khóa cho lỗi cặp từ nhỏ, LLM điền phần còn lại). Mức nắm và độ khó không bổ sung gì. Ghi chú về thang đo: nhánh mô phỏng giả định chỉ thước "có luyện đúng khái niệm yếu không", nên không thể cho thấy lợi ích của độ khó (cần người học thật).
