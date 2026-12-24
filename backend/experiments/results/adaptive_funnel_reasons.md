# Phễu số câu của đề adaptive (18 đề, yêu cầu 6, sinh 7)

| Bước | Số câu TB mỗi đề |
|---|---|
| Model sinh ra | 7.00 |
| Sau lọc source_index sai + chép câu sai | 6.22 |
| Hợp lệ, gửi đi giải lại | 5.22 |
| Giải lại khớp đáp án sinh | 4.17 |
| Trả về người học (tối đa 6) | 4.33 |

- Đề phải trả bản CHƯA kiểm chứng vì giải lại khớp < 3 câu: 3/18
- Đề đủ 6 câu: 6/18
- Đề lỗi: 0/18
- Câu sai source_index (tổng): 0

Mất mát từng bước (TB mỗi đề): raw→lọc -0.78, lọc→hợp lệ -1.00, hợp lệ→khớp -1.06

Câu chép câu sai (trong raw): 14
Lý do câu không hợp lệ: duplicate_options=18

- mẫu không hợp lệ: {'source_index': 1, 'question_text': 'He go to the gym every morning.', 'options': ['He go to the gym every morning.', 'He goes to the gym every morning.', 'He go to the gym every morning.', 'He go to the gym every day.'], 'correct_option_index': 1, 'explanation': 'The present simple third person singular requires the verb to end in -es (goes).'}
- mẫu không hợp lệ: {'source_index': 4, 'question_text': 'We are meeting on Monday.', 'options': ['We are meeting in Monday.', 'We are meeting on Monday.', 'We are meeting at Monday.', 'We are meeting in Monday.'], 'correct_option_index': 1, 'explanation': "We use the preposition 'on' when referring to specific days of the week."}
- mẫu không hợp lệ: {'source_index': 0, 'question_text': 'The teacher is a good teacher.', 'options': ['The teacher is a good teacher.', 'The teacher is an good teacher.', 'The teacher is a good teacher.', 'The teacher is an good teacher.'], 'correct_option_index': 0, 'explanation': "We use 'a' before a consonant sound, but 'an' is used before vowel sounds."}
- mẫu không hợp lệ: {'source_index': 0, 'question_text': "Which sentence correctly uses the verb 'tell' in a conversational context? \n\nShe ______ him that the project was successful.", 'options': ['said him that', 'told him that', 'said to him that', 'said to him that'], 'correct_option_index': 1, 'explanation': "The structure 'tell + object + information' is the correct way to use the verb 'tell'."}
- mẫu không hợp lệ: {'source_index': 1, 'question_text': 'The mechanic who fixed my car yesterday is very skilled. Which sentence uses the correct relative pronoun?', 'options': ['The mechanic who fixed my car yesterday is very skilled.', 'The mechanic whose fixed my car yesterday is very skilled.', 'The mechanic who fixed my car yesterday is very skilled.', 'The mechanic whose car was fixed yesterday is very skilled.'], 'correct_option_index': 0, 'explanation': "When referring to possession (the car belonging to the mechanic), 'whose' is the correct relative pronoun."}
- mẫu không hợp lệ: {'source_index': 4, 'question_text': 'I recieved your message yesterday afternoon.', 'options': ['I recieved your message yesterday afternoon.', 'I received your message yesterday afternoon.', 'I received your mesage yesterday afternoon.', 'I received your message yesterday afternoon.'], 'correct_option_index': 1, 'explanation': "The correct spelling of the past tense verb is 'received,' not 'recieved'."}
Câu bị giải lại không khớp: 19. Mẫu (đáp án sinh vs đáp án giải):

- 'The concert was incredibly ______; everyone had a wonderful time.' options=['fun', 'hilarious', 'amusing', 'funny'] sinh=0 giải=[0, 2]
- 'Could you ______ this heavy box to the storage room for me?' options=['take', 'bring', 'carry', 'move'] sinh=0 giải=[2, 3]
- 'The project failed because the budget was too small; however, we managed to complete it. Which sentence correc' options=['The project failed because the budget was too small, however we managed to complete it.', 'The project failed because the budget was too small, and we managed to complete it.', 'The project failed because the budget was too small; however, we managed to complete it.', 'The project failed because the budget was too small, so we managed to complete it.'] sinh=3 giải=[1]
- 'The weather was terrible because of the storm; however, the flight was eventually delayed. Which sentence corr' options=['The weather was terrible because of the storm, and the flight was eventually delayed.', 'The weather was terrible because of the storm, however the flight was eventually delayed.', 'The weather was terrible because of the storm; however, the flight was eventually delayed.', 'The weather was terrible because of the storm so the flight was eventually delayed.'] sinh=3 giải=[2]
- "Which word is pronounced correctly: 'tink' or 'think'?" options=['think', 'tink', 'thinke', 'tinkt'] sinh=0 giải=[1]
- 'The new skyscraper is more higher than the old building.' options=['The new skyscraper is more higher than the old building.', 'The new skyscraper is higher than the old building.', 'The new skyscraper is taller than the old building.', 'The new skyscraper is more tall than the old building.'] sinh=2 giải=[1]
- 'The company’s profits dropped significantly this quarter, indicating a major shift in market strategy.' options=['The company’s profits dropped significantly this quarter, suggesting the market strategy was changed.', 'The company’s profits dropped significantly this quarter, meaning the market strategy changed.', 'The company’s profits dropped significantly this quarter, indicating a major shift in market strategy.', 'The company’s profits dropped significantly this quarter, suggesting a major shift in market strategy.'] sinh=3 giải=[2, 3]
- 'Could you please _______ the heavy box from the truck into the storage room?' options=['take', 'bring', 'carry', 'get'] sinh=0 giải=[2]
- 'The student who submitted his assignment late was given a lower grade.' options=['The student who his assignment was submitted late was given a lower grade.', 'The student whose assignment submitted late was given a lower grade.', 'The student who submitted his assignment late was given a lower grade.', 'The student whose assignment was submitted late was given a lower grade.'] sinh=3 giải=[2, 3]
- 'Hey, send me the report asap.' options=['I want you to send me the report ASAP.', 'Send me the report asap.', 'Please send the report right away.', 'Could you please send me the report at your earliest convenience?'] sinh=3 giải=[1, 2, 3]
- 'I am actually living in London right now.' options=['I am actually living in London right now.', 'I am currently living in London.', 'I am currently living in London right now.', 'I am actually living in London.'] sinh=2 giải=[1]
- 'The weather was terrible, so the outdoor event was canceled.' options=['The outdoor event was canceled because the weather was terrible, meaning it was a conclusion.', 'The weather was terrible, so the outdoor event was canceled.', 'The outdoor event was canceled because the weather was terrible, which was a literal statement.', 'The outdoor event was canceled because the weather was terrible.'] sinh=0 giải=[1]
