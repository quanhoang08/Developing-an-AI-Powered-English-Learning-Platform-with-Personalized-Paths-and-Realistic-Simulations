# Đo hướng 3: độ khó theo mức nắm của lỗi (llm_service.ADAPT_DIFFICULTY) có làm câu hỏi KHÓ HƠN thật không.
# Cùng 6 hồ sơ lỗi của run_personalization.py; mỗi hồ sơ x REPS lần sinh đề 6 câu bằng llm_service.generate_adaptive_quiz với 3 điều kiện, xen kẽ:
#   off  = prompt hiện tại (không có độ khó);  easy = bật độ khó, mọi lỗi mức nắm 0,1;  hard = bật độ khó, mọi lỗi mức nắm 0,9.
# Câu trả về đã qua bước kiểm chứng đáp án của nemotron (_verified_mcq), nên khóa đúng theo nemotron. Độ khó đo bằng giám khảo ĐỘC LẬP llama3.1:8b
# làm từng câu (không thấy khóa): tỉ lệ làm đúng thấp hơn = câu khó hơn. Ngoài ra đo số từ của đề bài, số câu mỗi đề, giây mỗi đề.
# Chạy:  python experiments/run_difficulty.py quiz | solve | report
import asyncio
import json
import random
import re
import sys
import time

import lib
import ollama

from app.services import llm_service as L
from run_personalization import PROFILES

OUT = lib.RESULTS_DIR / "difficulty.jsonl"
MASTERY = {"off": None, "easy": 0.1, "hard": 0.9}
REPS, N_Q, SOLVER = 3, 6, "llama3.1:8b"
SOLVE_SCHEMA = {"type": "object", "properties": {"index": {"type": "integer"}}, "required": ["index"]}


async def quiz() -> None:
	done = {(r["profile"], r["cond"], r["rep"]) for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())} if OUT.exists() else set()
	for rep in range(REPS):
		for profile, errors in PROFILES.items():
			for cond, mastery in MASTERY.items():
				if (profile, cond, rep) in done:
					continue
				L.ADAPT_DIFFICULTY = mastery is not None
				sources = [{**e, "mastery": mastery} for e in errors]
				started, error = time.time(), None
				try:
					questions = await L.generate_adaptive_quiz(sources, N_Q)
				except L.AIServiceError as exc:
					if "connect to Ollama" in str(exc):
						raise
					questions, error = [], str(exc)
				with OUT.open("a", encoding="utf-8") as handle:
					handle.write(json.dumps({"profile": profile, "cond": cond, "rep": rep, "seconds": round(time.time() - started, 1), "questions": questions, "error": error}, ensure_ascii=False) + "\n")
				print(profile, cond, rep, len(questions), flush=True)


def solve() -> None:
	client = ollama.Client(timeout=300)
	rows = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()]
	for row in rows:
		for q in row["questions"]:
			if "solver_index" in q:
				continue
			options = "\n".join(f"{i}. {o}" for i, o in enumerate(q["options"]))
			prompt = f"Answer this English multiple-choice question. Give the 0-based index of the correct option.\n\n{q['question_text']}\n{options}"
			q["solver_index"] = json.loads(client.chat(model=SOLVER, messages=[{"role": "user", "content": prompt}], format=SOLVE_SCHEMA, options={"temperature": 0}).message.content)["index"]
		OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
		print("solve", row["profile"], row["cond"], row["rep"], flush=True)


def report() -> None:
	rows = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()]
	by = {(r["profile"], r["cond"], r["rep"]): r for r in rows}
	rng = random.Random(0)
	mean = lambda values: sum(values) / len(values)

	def accuracy(row):
		qs = [q for q in row["questions"] if "solver_index" in q]
		return mean([q["solver_index"] == q["correct_option_index"] for q in qs]) if qs else None

	def ci(diffs):
		boots = sorted(mean([rng.choice(diffs) for _ in diffs]) for _ in range(5000))
		return mean(diffs), boots[125], boots[4875]

	lines = [f"# Độ khó theo mức nắm ({len(rows)} đề; giám khảo độc lập {SOLVER} làm từng câu, không thấy khóa)", "",
		"| Điều kiện | Câu mỗi đề | Đề lỗi | Giám khảo làm đúng | Số từ của đề bài | Số từ mỗi lựa chọn | Giây mỗi đề |", "|---|---|---|---|---|---|---|"]
	for cond in MASTERY:
		group = [r for r in rows if r["cond"] == cond]
		qs = [q for r in group for q in r["questions"] if "solver_index" in q]
		lines.append(f"| {cond} | {mean([len(r['questions']) for r in group]):.2f} | {sum(bool(r['error']) for r in group)} | "
			f"{sum(q['solver_index'] == q['correct_option_index'] for q in qs)}/{len(qs)} ({mean([q['solver_index'] == q['correct_option_index'] for q in qs]):.0%}) | "
			f"{mean([len(re.findall(r'[A-Za-z]+', q['question_text'])) for q in qs]):.1f} | {mean([len(re.findall(r'[A-Za-z]+', ' '.join(map(str, q['options'])))) / 4 for q in qs]):.1f} | {mean([r['seconds'] for r in group]):.1f} |")
	lines += ["", "Chênh tỉ lệ giám khảo làm đúng theo cặp (cùng hồ sơ, cùng lần), trung bình [khoảng tin cậy bootstrap 95%]:", ""]
	for a, b in (("hard", "off"), ("easy", "off"), ("hard", "easy")):
		diffs = [accuracy(by[(p, a, r)]) - accuracy(by[(p, b, r)]) for p in PROFILES for r in range(REPS) if all(accuracy(by.get((p, c, r), {"questions": []})) is not None for c in (a, b))]
		m, low, high = ci(diffs)
		lines.append(f"- {a} − {b}: {m:+.3f} [{low:+.3f}, {high:+.3f}] ({len(diffs)} cặp)")
	lines += ["", "Mẫu (hồ sơ A2-articles, lần 0):", ""]
	for cond in MASTERY:
		for q in by[("A2-articles", cond, 0)]["questions"][:2]:
			lines.append(f"- [{cond}] {q['question_text']!r} options={q['options']} đúng={q['correct_option_index']} giám khảo={q.get('solver_index')}")
	(lib.RESULTS_DIR / "difficulty.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	{"quiz": lambda: asyncio.run(quiz()), "solve": solve, "report": report}[sys.argv[1]]()
