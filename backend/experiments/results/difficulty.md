# Độ khó theo mức nắm (54 đề; giám khảo độc lập llama3.1:8b làm từng câu, không thấy khóa)

| Điều kiện | Câu mỗi đề | Đề lỗi | Giám khảo làm đúng | Số từ của đề bài | Số từ mỗi lựa chọn | Giây mỗi đề |
|---|---|---|---|---|---|---|
| off | 4.72 | 0 | 42/85 (49%) | 11.1 | 4.5 | 19.2 |
| easy | 4.39 | 0 | 33/79 (42%) | 11.2 | 4.3 | 19.6 |
| hard | 4.39 | 0 | 50/79 (63%) | 16.5 | 4.0 | 29.1 |

Chênh tỉ lệ giám khảo làm đúng theo cặp (cùng hồ sơ, cùng lần), trung bình [khoảng tin cậy bootstrap 95%]:

- hard − off: +0.142 [+0.006, +0.275] (17 cặp)
- easy − off: -0.037 [-0.215, +0.128] (17 cặp)
- hard − easy: +0.149 [+0.006, +0.299] (16 cặp)

Mẫu (hồ sơ A2-articles, lần 0):

- [off] 'She is a student.' options=['She is an student.', 'She is a student.', 'She is an student.', 'She is a student.'] đúng=1 giám khảo=1
- [off] 'My brother usually walk to work on Mondays.' options=['My brother usually walk to work on Mondays.', 'My brother usually walk to work on Mondays.', 'My brother usually walks to work on Mondays.', 'My brother usually walk to work on Monday.'] đúng=2 giám khảo=2
- [easy] 'My brother always _______ football on Saturdays.' options=['is playing', 'plays', 'played', 'play'] đúng=1 giám khảo=1
- [easy] 'I need to _______ my laundry before the weekend.' options=['do', 'take', 'have', 'make'] đúng=0 giám khảo=0
- [hard] 'The architect presented a design for a new sustainable building, and she is a skilled engineer.' options=['a', 'the', 'an', 'zero'] đúng=2 giám khảo=-1
- [hard] 'The committee was able to definitively agree on the proposed budget, ensuring that all stakeholders felt heard.' options=['definately', 'definetely', 'definitely', 'definite'] đúng=2 giám khảo=2
