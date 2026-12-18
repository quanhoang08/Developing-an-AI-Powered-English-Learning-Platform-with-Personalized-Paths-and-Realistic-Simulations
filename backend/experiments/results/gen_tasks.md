# Thực nghiệm các tác vụ sinh bài bằng model nhanh

Model: `nemotron-3.5-bolt:e2b-q4_K_M`. Kiểm tra CẤU TRÚC tự động, không đo độ hay hay đúng nghĩa. 'tắt'/'bật' = suy luận. 'hợp lệ' = gọi thành công và qua MỌI kiểm tra của tác vụ.

| Tác vụ | Lượt/chế độ | Hợp lệ (tắt) | Hợp lệ (bật) | Lỗi gọi (tắt/bật) | Giây TB (tắt) | Giây TB (bật) | Kiểm tra hay trượt nhất (tắt) |
|---|---|---|---|---|---|---|---|
| skim_passage | 8/8 | 75% | 50% | 0/0 | 2.4 | 7.2 | words_100_230 2 |
| skim_questions | 8/8 | 100% | 100% | 0/0 | 6.9 | 17.1 | - |
| tfng | 8/8 | 38% | 88% | 0/0 | 4.3 | 14.1 | answer_mix 5 |
| ielts_exam | 8/8 | 100% | 88% | 0/0 | 2.8 | 7.8 | - |
| free_topic_options | 8/8 | 100% | 100% | 0/0 | 1.4 | 8.8 | - |
| guess_challenge | 8/8 | 0% | 0% | 6/7 | 0.9 | 8.1 | clean 2 |
| word_family | 8/8 | 100% | 100% | 0/0 | 2.6 | 9.2 | - |
| rearrange_paragraph | 8/8 | 100% | 100% | 0/0 | 2.5 | 5.7 | - |
| grammar_blocks | 8/8 | 38% | 25% | 0/0 | 1.4 | 10.9 | rejoins_sentence 4, chunks_3_6 1 |
| story | 8/8 | 0% | 75% | 0/0 | 0.9 | 6.0 | length_ok 8 |
| movie_sentences | 8/8 | 100% | 100% | 0/0 | 0.9 | 6.2 | - |
