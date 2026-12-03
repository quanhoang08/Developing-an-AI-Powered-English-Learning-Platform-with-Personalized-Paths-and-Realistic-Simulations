# Chấm tay (mù) câu hỏi nghe hiểu để đánh giá độ tin cậy của solver LLM và của khoá đáp án do model sinh.
#   export: sinh câu bằng gemma (thô), cho solver llama giải, lấy mẫu cân bằng solver-đồng-ý / solver-không-đồng-ý,
#           xáo trộn rồi ghi results/grading_sheet.md (KHÔNG có khoá, người chấm không biết solver nói gì) và results/grading_key.json (ẩn).
#   score:  đọc results/grading_answers.txt (mỗi dòng "số chữ", chữ A-D, hoặc X nếu không có/hơn một đáp án đúng) và in
#           độ nhạy/độ đặc hiệu của solver khi dùng làm bộ lọc và Cohen's kappa so với người chấm.
# Chạy trong container api (Ollama chạy):  python experiments/grading_sheet.py export --n 30   /   python experiments/grading_sheet.py score
import argparse
import asyncio
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results"

from run_item_quality import TRANSCRIPTS, generate_raw, is_valid, solver_agreement  # noqa: E402

SHEET, KEY, ANSWERS = OUT / "grading_sheet.md", OUT / "grading_key.json", OUT / "grading_answers.txt"


async def export(args: argparse.Namespace) -> None:
	pool = []
	for t_index, transcript in enumerate(TRANSCRIPTS):
		for _ in range(args.repeats):
			valid = [q for q in await generate_raw(args.generator, transcript, 5) if is_valid(q)]
			for q, agree in zip(valid, await solver_agreement(args.solver, transcript, valid)):
				pool.append({"transcript": t_index, "question": q["question"], "options": q["options"], "gen_key": q["correct_index"], "solver_agrees": agree})
	rng = random.Random(args.seed)
	agree = [q for q in pool if q["solver_agrees"]]
	disagree = [q for q in pool if not q["solver_agrees"]]
	chosen = rng.sample(disagree, min(args.n // 2, len(disagree)))
	chosen += rng.sample(agree, min(args.n - len(chosen), len(agree)))
	rng.shuffle(chosen)
	lines = ["# Phiếu chấm tay: chọn đáp án ĐÚNG theo transcript (A-D), hoặc X nếu không có đáp án nào đúng / có hơn một đáp án đúng\n"]
	for n, q in enumerate(chosen, 1):
		lines += [f"## {n}", f"TRANSCRIPT: {TRANSCRIPTS[q['transcript']]}", f"**{q['question']}**"] + [f"- {chr(65 + i)}. {o}" for i, o in enumerate(q["options"])] + [""]
	SHEET.write_text("\n".join(lines), encoding="utf-8")
	KEY.write_text(json.dumps(chosen, ensure_ascii=False, indent=1), encoding="utf-8")
	print(f"pool {len(pool)} (solver đồng ý {len(agree)}), chọn {len(chosen)} -> {SHEET}")


def kappa(a: list[bool], b: list[bool]) -> float:
	n = len(a)
	po = sum(x == y for x, y in zip(a, b)) / n
	pe = (sum(a) / n) * (sum(b) / n) + (1 - sum(a) / n) * (1 - sum(b) / n)
	return (po - pe) / (1 - pe) if pe < 1 else 1.0


def score() -> None:
	key = json.loads(KEY.read_text(encoding="utf-8"))
	human = {int(p[0]): p[1].upper() for p in (line.split() for line in ANSWERS.read_text(encoding="utf-8").splitlines()) if len(p) == 2}
	rows = [(q, human[n]) for n, q in enumerate(key, 1) if n in human]
	gen_ok = [h == chr(65 + q["gen_key"]) for q, h in rows]  # khoá sinh trùng người chấm
	solver_ok = [q["solver_agrees"] for q, _ in rows]
	tp = sum(g and s for g, s in zip(gen_ok, solver_ok))
	fn = sum(g and not s for g, s in zip(gen_ok, solver_ok))
	tn = sum((not g) and (not s) for g, s in zip(gen_ok, solver_ok))
	fp = sum((not g) and s for g, s in zip(gen_ok, solver_ok))
	print(f"n={len(rows)}; khoá sinh trùng người chấm: {sum(gen_ok)}/{len(rows)} (mẫu cân bằng, KHÔNG phải tỉ lệ chung)")
	print(f"solver làm bộ lọc: giữ câu đúng {tp}, loại nhầm câu đúng {fn}, loại đúng câu sai {tn}, giữ nhầm câu sai {fp}")
	if tp + fn and tn + fp:
		print(f"độ nhạy {tp / (tp + fn):.2f}, độ đặc hiệu {tn / (tn + fp):.2f}, độ chính xác câu được giữ {tp / (tp + fp) if tp + fp else 0:.2f}")
	print(f"Cohen's kappa(solver, người) = {kappa(gen_ok, solver_ok):.2f}")


if __name__ == "__main__":
	parser = argparse.ArgumentParser()
	parser.add_argument("command", choices=["export", "score"])
	parser.add_argument("--n", type=int, default=30)
	parser.add_argument("--repeats", type=int, default=2)
	parser.add_argument("--generator", default="lumina-fast-gemma")
	parser.add_argument("--solver", default="llama3.1:8b")
	parser.add_argument("--seed", type=int, default=7)
	args = parser.parse_args()
	asyncio.run(export(args)) if args.command == "export" else score()
