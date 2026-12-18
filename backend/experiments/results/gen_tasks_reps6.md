# Thực nghiệm các tác vụ sinh bài bằng model nhanh

Model nhanh: `nemotron-3.5-bolt:e2b-q4_K_M`. Kiểm tra CẤU TRÚC tự động, không đo độ hay hay đúng nghĩa. 'tắt'/'bật' = suy luận. **Theo app** = gọi thành công và qua các kiểm tra mà app tự ép/lọc (đếm, định dạng, chữ khớp câu gốc, ký tự lạ/markdown). **Đúng prompt** = thêm các yêu cầu có trong prompt nhưng app không ép (tiền tố `spec_`: độ dài, cơ cấu đáp án, đủ 3 đề, v.v.). Phân loại `spec_` được làm SAU khi xem dữ liệu thô, để khớp cách app tự xác thực.

| Tác vụ | Lượt/chế độ | Theo app (tắt) | Theo app (bật) | Đúng prompt (tắt) | Đúng prompt (bật) | Lỗi gọi (tắt/bật) | Giây TB (tắt) | Giây TB (bật) | Trượt nhiều nhất (tắt) |
|---|---|---|---|---|---|---|---|---|---|
| skim_passage | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
| skim_questions | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
| tfng | 24/0 | 100% | - | 96% | - | 0/0 | 14.4 | 0.0 | spec_answer_mix 1 |
| ielts_exam | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
| free_topic_options | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
| guess_challenge | 24/0 | 83% | - | 83% | - | 4/0 | 1.4 | 0.0 | - |
| word_family | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
| rearrange_paragraph | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
| grammar_blocks | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
| story | 24/0 | 100% | - | 75% | - | 0/0 | 5.8 | 0.0 | spec_length 6 |
| movie_sentences | 0/0 | - | - | - | - | 0/0 | 0.0 | 0.0 | - |
