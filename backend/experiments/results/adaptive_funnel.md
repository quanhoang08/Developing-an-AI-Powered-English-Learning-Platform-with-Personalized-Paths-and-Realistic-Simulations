# Phễu số câu của đề adaptive (24 đề, yêu cầu 6, sinh 7)

| Bước | Số câu TB mỗi đề |
|---|---|
| Model sinh ra | 7.00 |
| Sau lọc source_index sai + chép câu sai | 6.33 |
| Hợp lệ, gửi đi giải lại | 4.83 |
| Giải lại khớp đáp án sinh | 3.38 |
| Trả về người học (tối đa 6) | 4.29 |

- Đề phải trả bản CHƯA kiểm chứng vì giải lại khớp < 3 câu: 5/24
- Đề đủ 6 câu: 2/24
- Đề lỗi: 0/24
- Câu sai source_index (tổng): 0

Mất mát từng bước (TB mỗi đề): raw→lọc -0.67, lọc→hợp lệ -1.50, hợp lệ→khớp -1.46

Câu bị giải lại không khớp: 35. Mẫu (đáp án sinh vs đáp án giải):

- 'I need to make my presentation slides for tomorrow.' options=['take', 'do', 'make', 'have'] sinh=1 giải=[2]
- "I _______ that movie last week, but I haven't seen it again yet." options=['have seen', 'saw', 'am seeing', 'see'] sinh=0 giải=[1]
- "If you are describing a social event that was enjoyable and had great atmosphere, which word should you use: '" options=['funnily', 'fun', 'funn', 'funny'] sinh=1 giải=[3]
- "Which verb should be used when asking someone to move an object away from the speaker? 'Bring' or 'take'?" options=['Bring', 'Take away', 'Take', 'Bring away'] sinh=2 giải=[0]
- '______ is a beautiful painting hanging in the living room.' options=["It's", "Its's", 'It is', 'Its'] sinh=0 giải=[2]
- 'Could you please _________ my backpack from the car? A) bring B) take C) bring to D) take to' options=['take to', 'bring', 'take', 'bring to'] sinh=2 giải=[1]
- 'The flight was delayed because the weather was bad. However, the airline decided to reschedule the trip.' options=['The flight was delayed, because the weather was bad.', 'The flight was delayed because the weather was bad; however, the airline decided to reschedule the trip.', 'The flight was delayed because the weather was bad.', 'The flight was delayed, however, the weather was bad.'] sinh=2 giải=[1]
- 'During the presentation, the speaker did a big mistake regarding the financial figures.' options=['During the presentation, the speaker made a big mistake about the financial figures.', 'During the presentation, the speaker did a big mistake regarding the financial figures.', 'During the presentation, the speaker made a big mistake concerning the financial figures.', 'During the presentation, the speaker made a big mistake regarding the financial figures.'] sinh=3 giải=[0, 3]
- "I felt tired because I hadn't slept well." options=['I felt tired because I had not slept well.', "I felt tired, so I hadn't slept well.", "I felt tired, however, I hadn't slept well.", "I felt tired because I hadn't slept well."] sinh=3 giải=[0, 3]
- "Which word is pronounced correctly: 'tink' or 'think'?" options=['tinkt', 'think', 'tink', 'thinkt'] sinh=1 giải=[2]
- "If you heard the number 'fifteen' instead of 'fifty', which number is correct: 'fifteen' or 'fifty'?" options=['fifty', 'fiftie', 'fifteen', "fifteen's"] sinh=0 giải=[2]
- 'I am actually planning to visit Paris next month.' options=['I am currently going to visit Paris next month.', 'I am actually going to visit Paris next month.', 'I am currently planning to visit Paris next month.', 'I am actually planning to visit Paris next month.'] sinh=2 giải=[3]
