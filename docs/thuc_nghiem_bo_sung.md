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
