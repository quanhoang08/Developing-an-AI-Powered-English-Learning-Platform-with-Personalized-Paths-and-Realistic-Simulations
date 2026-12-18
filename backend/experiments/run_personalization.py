# Đo CÁ NHÂN HÓA của Adaptive Learning Engine (adaptive_service + priority_queue_service + llm_service.generate_adaptive_quiz).
# Phần A (quiz + judge, dùng model thật): 6 hồ sơ người học giả lập, mỗi hồ sơ 6 lỗi đã ghi (định dạng như app ghi vào user_errors).
#   adaptive = đề sinh từ chính 6 lỗi đó (đường chạy thật của app); generic = đề dự phòng chủ đề chung (app dùng cho người dùng chưa có lỗi).
#   Giám khảo độc lập (llama3.1:8b, khác họ với nemotron sinh đề) cho biết mỗi câu luyện LỖI NÀO trong 6 lỗi của hồ sơ (hoặc không lỗi nào).
# Phần B (report, không dùng LLM): mô phỏng hàng đợi ưu tiên của app (error_priority + tăng level khi đúng) so với chọn ngẫu nhiên và chọn lỗi mới nhất.
#   Mô hình người học là GIẢ ĐỊNH (xem tham số), nên kết quả chỉ là kiểm tra hợp lý của thuật toán, không phải bằng chứng trên người học thật.
# Chạy:  python experiments/run_personalization.py quiz | judge | report
import asyncio
import json
import random
import sys
import time
from datetime import datetime, timedelta, timezone

import lib
import ollama
from app.services import llm_service as L
from app.services.priority_queue_service import error_priority

JUDGE = "llama3.1:8b"
import os
QUIZ = lib.RESULTS_DIR / os.environ.get("PERS_OUT", "personalization_quiz.jsonl")
ARMS = os.environ.get("PERS_ARMS", "adaptive,generic").split(",")
NUM_QUESTIONS, REPS = 6, 3

E = lambda kind, topic, wrong, right: {"id": None, "error_type": kind, "detail": {"source": "grammar_bank" if kind == "grammar" else "confusable_pair", "topic": topic, "original_text": wrong, "corrected_text": right}}
PROFILES = {
	"A2-articles": [E("grammar", "articles", "She is a engineer.", "She is an engineer."), E("grammar", "present simple third person", "He go to school every day.", "He goes to school every day."),
		E("vocabulary", "make vs do", "I need to make my homework.", "I need to do my homework."), E("spelling", "common misspelling", "I definately agree.", "I definitely agree."),
		E("grammar", "prepositions of time", "I will see you in Monday.", "I will see you on Monday."), E("vocabulary", "borrow vs lend", "Can you borrow me a pen?", "Can you lend me a pen?")],
	"B1-tenses": [E("grammar", "present perfect vs past simple", "I have seen him yesterday.", "I saw him yesterday."), E("grammar", "past continuous", "I watched TV when she called.", "I was watching TV when she called."),
		E("grammar", "first conditional", "If it will rain, we stay home.", "If it rains, we will stay home."), E("vocabulary", "affect vs effect", "The weather effects my mood.", "The weather affects my mood."),
		E("grammar", "countable and uncountable", "She gave me many advices.", "She gave me a lot of advice."), E("spelling", "common misspelling", "Its a beautifull garden.", "It's a beautiful garden.")],
	"B1-vocab": [E("vocabulary", "say vs tell", "He said me the truth.", "He told me the truth."), E("vocabulary", "economic vs economical", "It is an economical crisis.", "It is an economic crisis."),
		E("vocabulary", "fun vs funny", "The party was very funny for me.", "The party was a lot of fun."), E("vocabulary", "bring vs take", "Please bring this book to the library for me.", "Please take this book to the library for me."),
		E("grammar", "gerund vs infinitive", "I enjoy to swim.", "I enjoy swimming."), E("politeness", "making requests", "Give me the menu.", "Could I have the menu, please?")],
	"B2-writing": [E("writing_coherence", "linking words", "I like it. However because it is cheap.", "I like it because it is cheap."), E("grammar", "relative clauses", "The man who his car was stolen called the police.", "The man whose car was stolen called the police."),
		E("grammar", "passive voice", "The report was wrote by the team.", "The report was written by the team."), E("vocabulary", "collocations", "She did a big mistake.", "She made a big mistake."),
		E("communicative_intent", "formal register", "Hey, send me the file asap.", "Could you please send me the file at your earliest convenience?"), E("grammar", "third conditional", "If I had known, I would told you.", "If I had known, I would have told you.")],
	"A2-spoken": [E("pronunciation", "th sounds", "I tink so.", "I think so."), E("pronunciation", "final consonants", "He wor at home.", "He worked at home."),
		E("grammar", "question formation", "Where you are going?", "Where are you going?"), E("grammar", "there is vs there are", "There is three books.", "There are three books."),
		E("vocabulary", "see vs watch vs look", "I see TV every night.", "I watch TV every night."), E("listening_comprehension", "numbers", "heard fifteen instead of fifty", "fifty")],
	"B2-mixed": [E("grammar", "comparatives", "She is more taller than me.", "She is taller than me."), E("vocabulary", "actually vs currently", "I am actually living in Hanoi.", "I am currently living in Hanoi."),
		E("grammar", "reported speech", "He said me that he was tired.", "He told me that he was tired."), E("reading_comprehension", "inference", "chose the literal statement", "the inferred conclusion"),
		E("spelling", "common misspelling", "I recieved your mesage.", "I received your message."), E("politeness", "softening disagreement", "You are wrong.", "I see it a little differently.")],
}
# Chỉ số KHÔNG cần giám khảo (thêm SAU khi thấy giám khảo llama nhầm cả hai chiều): với lỗi từ vựng/chính tả có cặp từ rõ ràng,
# câu hỏi "nhắm đúng lỗi" nếu chứa đủ các từ của cặp (regex theo ranh giới từ). Chỉ 11 trong 36 lỗi có dấu hiệu từ khóa như vậy.
LEX = {"A2-articles": {2: ["make", "do"], 3: ["definit"], 5: ["borrow", "lend"]}, "B1-tenses": {3: ["affect", "effect"]},
	"B1-vocab": {0: ["(say|said)", "(tell|told)"], 1: ["economical"], 2: ["fun", "funny"], 3: ["bring", "take"]}, "B2-writing": {3: ["mistake"]},
	"B2-mixed": {1: ["actually", "currently"], 4: ["receiv"]}, "A2-spoken": {4: ["watch", "(see|saw)"]}}
JUDGE_SCHEMA = {"type": "object", "properties": {"index": {"type": "integer"}}, "required": ["index"]}


def lexical_hit(profile: str, index: int | None, q: dict) -> bool:
	"""Câu hỏi (đề + lựa chọn + giải thích) chứa đủ từ khóa của lỗi `index`; index=None: của BẤT KỲ lỗi từ vựng nào trong hồ sơ."""
	import re
	text = " ".join([q["question_text"], *map(str, q["options"]), q.get("explanation", "")]).lower()
	targets = LEX[profile] if index is None else {index: LEX[profile].get(index)} if LEX[profile].get(index) else {}
	return any(all(re.search(rf"\b{w}", text) for w in words) for words in targets.values())


def copies_learner_sentence(profile: str, q: dict) -> bool:
	"""Đề chép nguyên câu sai của người học (prompt cấm: 'do not copy the learner's sentence')."""
	text = " ".join([q["question_text"], *map(str, q["options"])]).lower().replace("  ", " ")
	return any(e["detail"]["original_text"].lower().rstrip(".") in text for e in PROFILES[profile])


def describe(errors: list[dict]) -> str:
	return "\n".join(f"[{i}] ({e['error_type']}) {e['detail']['topic']}: \"{e['detail']['original_text']}\" -> \"{e['detail']['corrected_text']}\"" for i, e in enumerate(errors))


async def quiz_ab() -> None:
	"""So sánh số câu sinh dư (L._ADAPTIVE_EXTRA = 1 và 2) XEN KẼ cùng hồ sơ/lần để tải máy như nhau; ghi thời gian mỗi đề."""
	out = lib.RESULTS_DIR / "personalization_ab.jsonl"
	done = set()
	if out.exists():
		done = {(r["profile"], r["extra"], r["rep"]) for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
	for rep in range(int(os.environ.get("PERS_REPS", "6"))):
		for name, errors in PROFILES.items():
			for extra in (1, 2):
				if (name, extra, rep) in done:
					continue
				L._ADAPTIVE_EXTRA = extra
				started = time.time()
				try:
					questions = await L.generate_adaptive_quiz(errors, NUM_QUESTIONS)
				except L.AIServiceError:
					questions = []
				with out.open("a", encoding="utf-8") as handle:
					handle.write(json.dumps({"profile": name, "arm": "adaptive", "extra": extra, "rep": rep, "seconds": round(time.time() - started, 1), "questions": questions}, ensure_ascii=False) + "\n")
				print(name, extra, rep, len(questions), flush=True)


async def quiz() -> None:
	done = set()
	if QUIZ.exists():
		done = {(r["profile"], r["arm"], r["rep"]) for r in map(json.loads, QUIZ.read_text(encoding="utf-8").splitlines())}
	from app.services.adaptive_service import _FALLBACK_SOURCES
	for name, errors in PROFILES.items():
		for arm, sources in [a for a in (("adaptive", errors), ("generic", _FALLBACK_SOURCES)) if a[0] in ARMS]:
			for rep in range(REPS):
				if (name, arm, rep) in done:
					continue
				started = time.time()
				try:
					questions = await L.generate_adaptive_quiz(sources, NUM_QUESTIONS)
				except L.AIServiceError as error:
					questions = []
					print("lỗi", name, arm, rep, error.code, flush=True)
				record = {"profile": name, "arm": arm, "rep": rep, "seconds": round(time.time() - started, 1), "questions": questions}
				with QUIZ.open("a", encoding="utf-8") as handle:
					handle.write(json.dumps(record, ensure_ascii=False) + "\n")
				print(name, arm, rep, len(questions), flush=True)


def judge() -> None:
	client = ollama.Client(timeout=300)
	rows = [json.loads(line) for line in QUIZ.read_text(encoding="utf-8").splitlines()]
	for row in rows:
		errors = PROFILES[row["profile"]]
		for q in row["questions"]:
			if "judge_index" in q:
				continue
			prompt = f"""A learner made these mistakes:
{describe(errors)}

Below is a multiple-choice practice question. Decide which ONE of the numbered mistakes this question is designed to practise
(the same grammar point or the same word pair). If it practises none of them, answer -1.

QUESTION: {q['question_text']}
OPTIONS: {' | '.join(map(str, q['options']))}
CORRECT: {q['options'][q['correct_option_index']]}
EXPLANATION: {q.get('explanation', '')}"""
			q["judge_index"] = json.loads(client.chat(model=JUDGE, messages=[{"role": "user", "content": prompt}], format=JUDGE_SCHEMA, options={"temperature": 0}).message.content)["index"]
		QUIZ.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
		print("judge", row["profile"], row["arm"], row["rep"], flush=True)


# ---------- phần B: mô phỏng hàng đợi ưu tiên ----------
GUESS, GAIN_RIGHT, GAIN_WRONG, SESSIONS, SOURCES = 0.25, 0.15, 0.05, 12, 8


def simulate(policy: str, seed: int) -> list[float]:
	"""Trả mức thành thạo trung bình của 18 lỗi sau mỗi buổi (12 buổi, mỗi buổi 8 câu = 8 lỗi được ôn)."""
	rng, now = random.Random(seed), datetime(2026, 12, 1, tzinfo=timezone.utc)
	kinds = ["grammar", "vocabulary", "spelling", "grammar", "grammar", "vocabulary"] * 3
	errors = [{"kind": kinds[i], "mastery": rng.uniform(0.05, 0.4), "level": 0, "created": now - timedelta(days=rng.uniform(0, 20))} for i in range(18)]
	curve = []
	for _ in range(SESSIONS):
		counts = {k: sum(e["kind"] == k for e in errors) for k in set(kinds)}
		if policy == "priority":
			order = sorted(errors, key=lambda e: error_priority(e["level"], e["created"], counts[e["kind"]], now), reverse=True)
		elif policy == "newest":
			order = sorted(errors, key=lambda e: e["created"], reverse=True)
		else:
			order = rng.sample(errors, len(errors))
		for e in order[:SOURCES]:
			if rng.random() < GUESS + (1 - GUESS) * e["mastery"]:
				e["level"] += 1
				e["mastery"] += GAIN_RIGHT * (1 - e["mastery"])
			else:
				e["mastery"] += GAIN_WRONG * (1 - e["mastery"])
		curve.append(sum(e["mastery"] for e in errors) / len(errors))
	return curve


def report() -> None:
	from run_generation import fmt_ci
	rows = [json.loads(line) for line in QUIZ.read_text(encoding="utf-8").splitlines()]
	lines = ["# Cá nhân hóa: đề thích ứng so với đề chung, và mô phỏng hàng đợi ưu tiên", "",
		f"## A. Đề sinh ra có nhắm đúng lỗi của người học không ({len(PROFILES)} hồ sơ × {REPS} lần × {NUM_QUESTIONS} câu; giám khảo {JUDGE}, độc lập với nemotron sinh đề)", "",
		"| Đề | Số câu hợp lệ | Câu luyện một trong 6 lỗi của hồ sơ | Câu luyện ĐÚNG lỗi được trỏ tới (source_index) | Số lỗi khác nhau được phủ / 6 (TB mỗi đề) |", "|---|---|---|---|---|"]
	for arm in ("adaptive", "generic"):
		qs = [q for r in rows if r["arm"] == arm for q in r["questions"] if "judge_index" in q]
		relevant = sum(q["judge_index"] != -1 for q in qs)
		targeted = sum(q["judge_index"] == q["source_index"] for q in qs) if arm == "adaptive" else None
		covered = [len({q["judge_index"] for q in r["questions"] if q.get("judge_index", -1) != -1}) for r in rows if r["arm"] == arm and r["questions"]]
		lines.append(f"| {arm} | {len(qs)} | {fmt_ci(relevant, len(qs))} | {fmt_ci(targeted, len(qs)) if targeted is not None else '-'} | {sum(covered) / len(covered):.1f} |")
	lines += ["", "### A2. Chỉ số không cần giám khảo (thêm sau khi xem giám khảo nhầm; xem hạn chế)", "",
		"| Đề | Câu chứa cặp từ của MỘT lỗi từ vựng bất kỳ trong hồ sơ (hồ sơ có lỗi từ khóa) | Câu chứa cặp từ của ĐÚNG lỗi được trỏ tới | Câu chép nguyên câu sai của người học |", "|---|---|---|---|"]
	for arm in ("adaptive", "generic"):
		qs = [(r["profile"], q) for r in rows if r["arm"] == arm for q in r["questions"]]
		any_hit = sum(lexical_hit(p, None, q) for p, q in qs)
		exact = [lexical_hit(p, q["source_index"], q) for p, q in qs if q["source_index"] in LEX[p]] if arm == "adaptive" else None
		copies = sum(copies_learner_sentence(p, q) for p, q in qs)
		lines.append(f"| {arm} | {fmt_ci(any_hit, len(qs))} | {fmt_ci(sum(exact), len(exact)) if exact else '-'} | {fmt_ci(copies, len(qs))} |")
	lines += ["", "Chú ý: đề `generic` là đề chung của app cho người dùng chưa có lỗi (2 chủ đề rộng); mức trùng ngẫu nhiên với 6 lỗi của hồ sơ là cái giá của việc KHÔNG cá nhân hóa.", ""]
	lines += ["## B. Mô phỏng hàng đợi ưu tiên (200 người học giả lập × 12 buổi × 8 câu; 18 lỗi mỗi người)", "",
		f"Giả định (tham số tự đặt, KHÔNG đo từ người thật): đúng với xác suất {GUESS} + {1 - GUESS} × mức thành thạo; thành thạo tăng {GAIN_RIGHT} × (1 − m) khi đúng và {GAIN_WRONG} × (1 − m) khi sai; app tăng level lỗi khi đúng (như `submit_quiz_attempt`).", "",
		"| Chính sách chọn lỗi | Thành thạo TB sau buổi 4 | sau buổi 8 | sau buổi 12 |", "|---|---|---|---|"]
	for policy in ("priority", "newest", "random"):
		curves = [simulate(policy, seed) for seed in range(200)]
		lines.append(f"| {policy} | " + " | ".join(f"{sum(c[i] for c in curves) / len(curves):.3f}" for i in (3, 7, 11)) + " |")
	(lib.RESULTS_DIR / "personalization.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	step = sys.argv[1]
	if step == "ab":
		asyncio.run(quiz_ab())
	elif step == "quiz":
		asyncio.run(quiz())
	elif step == "judge":
		judge()
	else:
		report()
