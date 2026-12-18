# Thực nghiệm các tác vụ sinh bài bằng model nhanh

Model nhanh: `lumina-fast-gemma`. Kiểm tra CẤU TRÚC tự động, không đo độ hay hay đúng nghĩa. 'tắt'/'bật' = suy luận. **Theo app** = gọi thành công và qua các kiểm tra mà app tự ép/lọc (đếm, định dạng, chữ khớp câu gốc, ký tự lạ/markdown). **Đúng prompt** = thêm các yêu cầu có trong prompt nhưng app không ép (tiền tố `spec_`: độ dài, cơ cấu đáp án, đủ 3 đề, v.v.). Phân loại `spec_` được làm SAU khi xem dữ liệu thô, để khớp cách app tự xác thực.

| Tác vụ | Lượt/chế độ | Theo app (tắt) | Theo app (bật) | Đúng prompt (tắt) | Đúng prompt (bật) | Lỗi gọi (tắt/bật) | Giây TB (tắt) | Giây TB (bật) | Trượt nhiều nhất (tắt) |
|---|---|---|---|---|---|---|---|---|---|
| skim_passage | 8/0 | 75% | - | 75% | - | 0/0 | 7.8 | 0.0 | vocab_in_text 2 |
| skim_questions | 8/0 | 100% | - | 100% | - | 0/0 | 11.1 | 0.0 | - |
| tfng | 8/0 | 100% | - | 88% | - | 0/0 | 9.4 | 0.0 | spec_answer_mix 1 |
| ielts_exam | 8/0 | 100% | - | 100% | - | 0/0 | 7.6 | 0.0 | - |
| free_topic_options | 8/0 | 100% | - | 100% | - | 0/0 | 10.8 | 0.0 | - |
| guess_challenge | 8/0 | 0% | - | 0% | - | 2/0 | 1.8 | 0.0 | clean 6 |
| word_family | 8/0 | 100% | - | 100% | - | 0/0 | 4.7 | 0.0 | - |
| rearrange_paragraph | 8/0 | 100% | - | 100% | - | 0/0 | 2.0 | 0.0 | - |
| grammar_blocks | 8/0 | 88% | - | 0% | - | 0/0 | 1.9 | 0.0 | spec_exact_rejoin 8, letters_match_sentence 1 |
| story | 8/0 | 100% | - | 100% | - | 0/0 | 3.1 | 0.0 | - |
| movie_sentences | 8/0 | 88% | - | 88% | - | 0/0 | 3.9 | 0.0 | count 1 |
