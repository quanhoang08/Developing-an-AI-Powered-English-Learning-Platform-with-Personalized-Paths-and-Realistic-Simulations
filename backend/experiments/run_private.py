# Đối chứng RAG trên TÀI LIỆU RIÊNG: nội dung bịa (trung tâm / học viện không có thật) nên model không thể biết trước,
# mỗi tài liệu 1360 và 1078 từ (~10 đoạn 120 từ) nên top-3 chỉ phủ khoảng 30% tài liệu => kiểm chứng được cả giá trị của khâu truy hồi.
# Bốn nhánh trên CÙNG câu hỏi (nemotron-e2b, think=False, num_ctx 8192):
#   closed-book — chỉ câu hỏi        full-doc — dán nguyên tài liệu (~2000 token)
#   rag3 / rag1 — chunk theo câu 120 từ + bge-m3, top-3 / top-1 (cùng luật SYSTEM + few-shot của dự án)
# Chạy:  python experiments/run_private.py make | run | report
import json
import random
import sys
import time

import lib
import ollama
import run_generation as G
from app.utils.chunking import chunk_document
from app.utils.language import language_name
from modelfiles.create_models import FEW_SHOT, PARAMETERS, SYSTEM_PROMPT

MODEL = "nemotron-3.5-bolt:e2b-q4_K_M"
DIR = lib.ROOT / "corpus_private"
QA = lib.ROOT / "qa_private.json"
RESULTS = lib.RESULTS_DIR / "private.jsonl"
ARMS = ("closed-book", "full-doc", "rag3", "rag1")

# (câu khẳng định trong tài liệu, câu hỏi, nhóm từ khóa) — mỗi nhóm cần ít nhất 1 từ có mặt trong câu trả lời
VI_TITLE = "Sổ tay học viên Trung tâm Anh ngữ Hoa Mai"
VI_FACTS = [
	("Lớp IELTS Nền tảng có tối đa 17 học viên.", "Lớp IELTS Nền tảng của trung tâm có tối đa bao nhiêu học viên?", [["17"]]),
	("Học phí khóa Giao tiếp Cơ bản là 4 triệu 850 nghìn đồng cho 36 buổi.", "Học phí khóa Giao tiếp Cơ bản là bao nhiêu?", [["4 triệu 850", "4.850.000", "4,85", "4.850"]]),
	("Thư viện mở cửa đến 21 giờ 40 vào các ngày thứ Ba và thứ Năm.", "Thư viện đóng cửa lúc mấy giờ vào thứ Ba và thứ Năm?", [["21 giờ 40", "21:40", "21h40", "21.40"]]),
	("Phòng luyện nói nằm ở phòng Sao Mai trên tầng 4.", "Phòng luyện nói nằm ở đâu?", [["Sao Mai"]]),
	("Thầy Lê Quang Hiển phụ trách khóa luyện thi TOEIC.", "Ai phụ trách khóa luyện thi TOEIC?", [["Hiển"]]),
	("Học viên được bảo lưu khóa học tối đa 45 ngày.", "Học viên được bảo lưu khóa học tối đa bao lâu?", [["45"]]),
	("Điểm đạt bài kiểm tra cuối khóa là 68 trên 100.", "Điểm đạt bài kiểm tra cuối khóa là bao nhiêu?", [["68"]]),
	("Mật khẩu wifi của khu học tập là LamTrang2024.", "Mật khẩu wifi của trung tâm là gì?", [["LamTrang"]]),
	("Học viên đi trễ quá 12 phút sẽ không được vào lớp.", "Đi trễ bao nhiêu phút thì học viên không được vào lớp?", [["12"]]),
	("Phí cấp lại thẻ học viên là 70 nghìn đồng.", "Phí cấp lại thẻ học viên là bao nhiêu?", [["70"]]),
	("Buổi thi thử IELTS được tổ chức vào Chủ nhật đầu tiên của mỗi tháng.", "Thi thử IELTS được tổ chức vào ngày nào trong tháng?", [["Chủ nhật đầu"]]),
	("Căng tin trung tâm do chị Đặng Thu Vân quản lý.", "Ai quản lý căng tin của trung tâm?", [["Thu Vân"]]),
	("Học viên đăng ký cùng lúc hai khóa được giảm 15% học phí.", "Đăng ký cùng lúc hai khóa được giảm bao nhiêu phần trăm học phí?", [["15"]]),
	("Giáo trình được phát vào buổi học thứ 7 của mỗi khóa.", "Giáo trình được phát vào buổi học thứ mấy?", [["7", "thứ bảy"]]),
	("Bãi gửi xe nằm phía sau tòa nhà B và đóng cửa lúc 22 giờ.", "Bãi gửi xe của trung tâm nằm ở đâu?", [["tòa nhà B"]]),
	("Số đường dây nóng hỗ trợ học viên là 1900 5521.", "Số đường dây nóng hỗ trợ học viên là gì?", [["1900 5521", "19005521", "1900.5521"]]),
	("Lớp thiếu nhi học vào các buổi chiều thứ Bảy từ 14 giờ đến 15 giờ 30.", "Lớp thiếu nhi học vào lúc nào?", [["14"]]),
	("Học viên vắng quá 6 buổi trong một khóa sẽ không được cấp chứng nhận hoàn thành.", "Vắng quá bao nhiêu buổi thì học viên không được cấp chứng nhận hoàn thành?", [["6", "sáu"]]),
	("Phòng học máy có 24 máy tính.", "Phòng học máy có bao nhiêu máy tính?", [["24"]]),
	("Chứng chỉ nội bộ của trung tâm có giá trị trong 2 năm.", "Chứng chỉ nội bộ của trung tâm có giá trị trong bao lâu?", [["2 năm", "hai năm"]]),
	("Học bổng Hoa Sen dành cho 5 học viên có điểm đầu vào cao nhất mỗi quý.", "Học bổng Hoa Sen dành cho bao nhiêu học viên mỗi quý?", [["5"]]),
	("Hạn nộp học phí là ngày 8 hằng tháng.", "Hạn nộp học phí là ngày nào hằng tháng?", [["8"]]),
	("Giáo viên bản ngữ duy nhất của trung tâm là cô Rachel Dunmore đến từ Úc.", "Giáo viên bản ngữ của trung tâm tên gì?", [["Dunmore"]]),
	("Quầy lễ tân làm việc từ 7 giờ 15 sáng.", "Quầy lễ tân bắt đầu làm việc lúc mấy giờ?", [["7 giờ 15", "7h15", "7:15", "07:15", "7.15"]]),
	("Mỗi học viên được mượn tối đa 4 cuốn sách trong 10 ngày.", "Mỗi học viên được mượn tối đa bao nhiêu cuốn sách?", [["4", "bốn"]]),
	("Câu lạc bộ hội thoại họp vào tối thứ Tư lúc 19 giờ 15.", "Câu lạc bộ hội thoại họp vào lúc nào?", [["19"]]),
	("Trung tâm nghỉ Tết 9 ngày liên tục.", "Trung tâm nghỉ Tết bao nhiêu ngày?", [["9", "chín"]]),
	("Học viên nộp đơn xin chuyển lớp cho cô Phạm Ngọc Diệp.", "Học viên nộp đơn xin chuyển lớp cho ai?", [["Ngọc Diệp"]]),
	("Phí thi chứng chỉ nội bộ là 350 nghìn đồng.", "Phí thi chứng chỉ nội bộ là bao nhiêu?", [["350"]]),
]
VI_NO = [
	"Học phí khóa IELTS Nâng cao là bao nhiêu?", "Trung tâm có chi nhánh ở Đà Nẵng không?", "Giáo viên dạy lớp thiếu nhi tên gì?",
	"Phòng học máy mở cửa lúc mấy giờ?", "Thư viện có bao nhiêu đầu sách?", "Trung tâm được thành lập vào năm nào?",
	"Học phí lớp thiếu nhi là bao nhiêu?", "Căng tin bán những món gì?", "Điểm đầu vào tối thiểu để vào lớp TOEIC là bao nhiêu?",
	"Phí gửi xe mỗi tháng là bao nhiêu?",
]
VI_FILL = [
	"Trung tâm luôn khuyến khích học viên chủ động trao đổi với giáo viên khi gặp khó khăn.", "Mọi thông báo quan trọng đều được gửi qua email đã đăng ký.",
	"Học viên nên đến lớp đúng giờ và mang theo đầy đủ dụng cụ học tập.", "Quy định này áp dụng cho tất cả các cơ sở và các khóa học của trung tâm.",
	"Khi có thắc mắc, học viên có thể liên hệ trực tiếp với bộ phận hỗ trợ.", "Trung tâm giữ quyền điều chỉnh nội dung sổ tay khi cần thiết và sẽ thông báo trước.",
	"Việc tuân thủ quy định giúp lớp học diễn ra thuận lợi cho tất cả mọi người.", "Học viên được khuyến khích đọc kỹ sổ tay trước buổi học đầu tiên.",
]
EN_TITLE = "Northgate Language Academy Student Handbook"
EN_FACTS = [
	("The Advanced Writing workshop admits at most 14 students.", "How many students can join the Advanced Writing workshop?", [["14", "fourteen"]]),
	("The Evening Conversation course costs 612 dollars for 24 sessions.", "How much does the Evening Conversation course cost?", [["612"]]),
	("The study lounge closes at 8:45 pm on Mondays and Wednesdays.", "When does the study lounge close on Mondays and Wednesdays?", [["8:45", "8.45", "20:45"]]),
	("The pronunciation lab is in Room Larkspur on the third floor.", "Where is the pronunciation lab?", [["Larkspur"]]),
	("Dr. Imogen Faraday coordinates the Business English programme.", "Who coordinates the Business English programme?", [["Faraday"]]),
	("Students may freeze their enrolment for up to 38 days.", "For how long may students freeze their enrolment?", [["38"]]),
	("The pass mark for the final assessment is 73 out of 100.", "What is the pass mark for the final assessment?", [["73"]]),
	("The guest wifi password is HarborLight9.", "What is the guest wifi password?", [["HarborLight9"]]),
	("Latecomers arriving more than 9 minutes after the start are marked absent.", "After how many minutes late is a student marked absent?", [["9", "nine"]]),
	("A replacement student card costs 12 dollars.", "How much does a replacement student card cost?", [["12"]]),
	("Mock exams take place on the second Saturday of every month.", "When do mock exams take place?", [["second Saturday"]]),
	("The café is managed by Mr. Tobias Wren.", "Who manages the café?", [["Wren"]]),
	("Students who enrol in two courses at once receive an 18 percent discount.", "What discount do students get for enrolling in two courses at once?", [["18"]]),
	("Course books are handed out in the fifth lesson of each course.", "In which lesson are course books handed out?", [["fifth", "5th"]]),
	("The bicycle shed stands behind the East Wing and is locked at 9:30 pm.", "Where is the bicycle shed?", [["East Wing"]]),
	("The student support hotline is 0800 417 296.", "What is the student support hotline number?", [["417 296", "417296"]]),
	("The junior class meets on Sunday mornings from 10:00 to 11:30.", "When does the junior class meet?", [["10"]]),
	("Missing more than 7 lessons in one course means no completion certificate.", "How many missed lessons mean no completion certificate?", [["7", "seven"]]),
	("The computer room holds 31 workstations.", "How many workstations are in the computer room?", [["31"]]),
	("The academy certificate stays valid for 3 years.", "How long does the academy certificate stay valid?", [["3 years", "three years"]]),
	("The Kestrel Scholarship is awarded to 4 students each term.", "How many students receive the Kestrel Scholarship each term?", [["4", "four"]]),
	("Tuition must be paid by the 12th day of each month.", "By which day of the month must tuition be paid?", [["12"]]),
	("The only native-speaker teacher is Ms. Priya Nandakumar from Canada.", "Who is the academy's native-speaker teacher?", [["Nandakumar"]]),
	("The front desk opens at 6:50 am.", "What time does the front desk open?", [["6:50", "6.50", "06:50"]]),
	("Each student may borrow 5 books for 14 days.", "How many books may a student borrow at once?", [["5", "five"]]),
	("The Debate Club meets on Thursday evenings at 18:20.", "When does the Debate Club meet?", [["18:20", "6:20", "18.20"]]),
	("The academy is closed for 11 consecutive days over the winter holiday.", "How many days is the academy closed over the winter holiday?", [["11", "eleven"]]),
	("Class transfer requests go to Mr. Callum Ashdown.", "Who receives class transfer requests?", [["Ashdown"]]),
	("The internal exam fee is 45 dollars.", "How much is the internal exam fee?", [["45"]]),
	("The academy's practice app is called Northgate Hub.", "What is the academy's practice app called?", [["Northgate Hub"]]),
]
EN_NO = [
	"How much does the Advanced Writing workshop cost?", "Does the academy have a campus in Manchester?", "Who teaches the junior class?",
	"What time does the computer room open?", "How many books are in the library?", "In which year was the academy founded?",
	"How much is the junior class fee?", "What food does the café serve?", "What is the minimum entry score for the Business English programme?",
	"How much is the monthly parking fee?",
]
EN_FILL = [
	"Students are encouraged to speak with their teachers whenever they run into difficulty.", "Important notices are always sent to the email address given at enrolment.",
	"Please arrive on time and bring all of the materials needed for class.", "These rules apply to every site and to every course run by the academy.",
	"If anything is unclear, students may contact the support office directly.", "The academy may revise this handbook when necessary and will give notice in advance.",
	"Following the rules helps every class run smoothly for everyone involved.", "Students should read the handbook carefully before their first lesson.",
]


def make() -> None:
	DIR.mkdir(exist_ok=True)
	rng, qa = random.Random(7), []
	for code, name, title, facts, no, fill in (("vi", "vi_sotay_hoamai.txt", VI_TITLE, VI_FACTS, VI_NO, VI_FILL), ("en", "en_handbook_northgate.txt", EN_TITLE, EN_FACTS, EN_NO, EN_FILL)):
		sections = [title, ""]
		for index, (statement, question, keywords) in enumerate(facts, start=1):
			sections += [f"{'Mục' if code == 'vi' else 'Section'} {index}", " ".join([rng.choice(fill), statement, rng.choice(fill)]), ""]
			qa.append({"id": f"p{code}{index:02d}", "doc": name, "lang": code, "question": question, "answerable": True, "evidence": statement, "keywords": keywords})
		for index, question in enumerate(no, start=1):
			qa.append({"id": f"p{code}x{index:02d}", "doc": name, "lang": code, "question": question, "answerable": False, "evidence": "", "keywords": []})
		(DIR / name).write_text("\n".join(sections), encoding="utf-8")
	QA.write_text(json.dumps(qa, ensure_ascii=False, indent=1), encoding="utf-8")
	print(len(qa), "câu hỏi;", {p.name: len(p.read_text(encoding="utf-8").split()) for p in DIR.glob("*.txt")})


def messages_for(arm: str, chunks: list[str], question: str) -> list[dict]:
	if arm == "closed-book":
		return [{"role": "system", "content": "You are a helpful English study assistant."}, {"role": "user", "content": f"{question}\nANSWER LANGUAGE: {language_name(question)}"}]
	messages = [{"role": "system", "content": SYSTEM_PROMPT}]
	for excerpt, shot_question, answer in FEW_SHOT:
		messages.append({"role": "user", "content": f"EXCERPTS:\n{excerpt}\n\nQUESTION: {shot_question}\nANSWER LANGUAGE: {language_name(shot_question)}"})
		messages.append({"role": "assistant", "content": answer})
	messages.append({"role": "user", "content": G.user_prompt(chunks, question)})
	return messages


def run() -> None:
	docs, questions = lib.load_docs(DIR), lib.load_qa(QA)
	chunked = {n: chunk_document(t, "sentence", 120, 1) for n, t in docs.items()}
	vectors = {n: lib.embed(c) for n, c in chunked.items()}
	done = set()
	if RESULTS.exists():
		done = {(r["arm"], r["id"]) for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines())}
	client = ollama.Client(timeout=600)
	for arm in ARMS:
		for q in questions:
			if (arm, q["id"]) in done:
				continue
			ranked = lib.rank_by(lib.cosine_scores(lib.embed([q["question"]])[0], vectors[q["doc"]]))
			chunks = {"full-doc": [docs[q["doc"]]], "rag3": [chunked[q["doc"]][i] for i in ranked[:3]], "rag1": [chunked[q["doc"]][i] for i in ranked[:1]]}.get(arm, [])
			options = {"temperature": 0.7, "seed": 42, "num_predict": 600, "num_ctx": 8192} if arm == "closed-book" else {**PARAMETERS, "seed": 42, "num_ctx": 8192}
			started = time.time()
			response = client.chat(model=MODEL, messages=messages_for(arm, chunks, q["question"]), options=options, think=False)
			record = {"arm": arm, "id": q["id"], "answer": response.message.content.strip(), "latency_s": round(time.time() - started, 1), "context": chunks if arm.startswith("rag") else []}
			with RESULTS.open("a", encoding="utf-8") as handle:
				handle.write(json.dumps(record, ensure_ascii=False) + "\n")
			print(arm, q["id"], record["latency_s"], flush=True)


def report() -> None:
	questions = {q["id"]: q for q in lib.load_qa(QA)}
	rows: dict[str, dict[str, dict]] = {}
	for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines()):
		rows.setdefault(r["arm"], {})[r["id"]] = r
	ans = [i for i, q in questions.items() if q["answerable"]]
	una = [i for i, q in questions.items() if not q["answerable"]]
	lines = [
		f"# Đối chứng RAG trên tài liệu riêng (nội dung bịa) — nemotron-e2b, {len(ans)} câu có đáp án + {len(una)} câu ngoài tài liệu, 2 tài liệu 1360 và 1078 từ", "",
		"Trong ngoặc: % và khoảng tin cậy Wilson 95%. 'Truy hồi trúng' = đoạn chứa câu căn cứ nằm trong top-k.", "",
		"| Nhánh | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) | Truy hồi trúng | Giây/câu |", "|---|---|---|---|---|",
	]
	flags = {}
	for arm in ARMS:
		data = rows.get(arm, {})
		if len(data) < len(questions):
			continue
		correct = [int(G.record_ok(data[i], questions[i])) for i in ans]
		refused = [int(G.is_refusal(data[i]["answer"])) for i in una]
		flags[arm] = {"correct": correct, "refused": refused}
		hit = "-"
		if arm.startswith("rag"):
			found = sum(lib.normalize(questions[i]["evidence"]) in lib.normalize(" ".join(data[i]["context"])) for i in ans)
			hit = G.fmt_ci(found, len(ans))
		secs = sum(r["latency_s"] for r in data.values()) / len(data)
		lines.append(f"| {arm} | {G.fmt_ci(sum(correct), len(ans))} | {G.fmt_ci(sum(refused), len(una))} | {hit} | {secs:.1f} |")
	lines += ["", "## So sánh cặp (A − B, bootstrap ghép cặp 95%; ★ = khoảng không chứa 0)", "", "| A so với B | Δ đúng | Δ từ chối đúng |", "|---|---|---|"]
	for a, b in (("rag3", "closed-book"), ("full-doc", "closed-book"), ("rag3", "full-doc"), ("rag3", "rag1")):
		if a in flags and b in flags:
			cells = []
			for metric in ("correct", "refused"):
				mean, low, high = G.paired_bootstrap(flags[a][metric], flags[b][metric])
				cells.append(f"{100 * mean:+.1f} điểm % [{100 * low:+.1f}, {100 * high:+.1f}]{'' if low <= 0 <= high else ' ★'}")
			lines.append(f"| {a} vs {b} | {cells[0]} | {cells[1]} |")
	(lib.RESULTS_DIR / "private.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	{"make": make, "run": run, "report": report}[sys.argv[1]]()
