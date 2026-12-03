# Thực nghiệm CHẤT LƯỢNG câu hỏi nghe hiểu do model local sinh (llm_service.generate_listening_questions, prompt thật của app).
# So các model sinh (bản THÔ, chưa qua kiểm chứng) bằng thước đo tự động, không cần người chấm:
#   - hợp lệ: đủ 4 lựa chọn khác nhau, chỉ số đáp án 0-3
#   - evidence_quote có nằm NGUYÊN VĂN trong transcript không (đo bám nguồn / bịa căn cứ)
#   - phân bố vị trí đáp án đúng + chi-bình-phương so với phân bố đều (df=3, bác bỏ đều nếu > 7.815 ở p=0.05)
#   - đồng thuận của người giải ĐỘC LẬP (model khác họ) với đáp án sinh: ước lượng tỉ lệ câu đúng khoá
#   - độ trễ một lần sinh
# Hạn chế cần nêu ở báo cáo: người giải cũng là LLM (không phải người học), transcript viết tay chỉ 6 bài.
#
# Chạy (trong container api, Ollama đang chạy):
#   python experiments/run_item_quality.py --generators lumina-fast-gemma,qwen3:4b-instruct-2507-q4_K_M --solver llama3.1:8b --repeats 2
# Kết quả: results/item_quality.jsonl (thô) + results/item_quality.md (bảng).
import argparse
import asyncio
import json
import random
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)

from app.core.config import get_settings  # noqa: E402
from app.services import llm_service  # noqa: E402

TRANSCRIPTS = [
	"Hi Maria, it's Tom from the facilities office. I'm calling about the printer on the third floor. The technician said it would be fixed by Monday, but the part hasn't arrived yet, so it will take until Thursday. In the meantime, please use the printer in the library. If you have a large print job for the client meeting, send it to me and I'll print it downstairs. Sorry for the trouble.",
	"Man: Have you finished the budget report for the board meeting? Woman: Almost. I'm waiting for the marketing figures from Daniel. Man: He told me he'd send them this afternoon. Woman: Good, then I can submit the report before five. Man: Great. The board meets at nine tomorrow, so please bring ten printed copies. Woman: Ten? I thought there were only eight members. Man: Two guests from the bank are joining us.",
	"Good morning, passengers. This is an announcement for flight 482 to Singapore. Because of heavy fog, departure has been delayed by about ninety minutes. The new boarding time is eleven fifteen at gate twelve. Passengers who need to change connecting flights should visit the service desk near gate ten. We will offer free coffee and sandwiches at the cafe. Thank you for your patience.",
	"Woman: Welcome to Green Leaf Catering. How can I help you? Man: I need lunch for forty people on the twelfth of June, for a training day. Woman: Do any of the guests have special diets? Man: Five are vegetarian and one cannot eat nuts. Woman: No problem. Our set menu costs fourteen dollars per person, and delivery is free for orders over five hundred dollars. Man: Then forty people is fine. Please send the quote by email.",
	"Welcome to the monthly staff meeting. First, the new parking rules begin next week: employees must register their cars at the front desk, and visitors will park in the east lot. Second, our sales rose eight percent last quarter, mostly thanks to the new online store. Finally, there will be a fire drill on Wednesday at two o'clock. Please leave the building calmly and meet at the garden.",
	"Man: Excuse me, I booked a double room for three nights, but the key card you gave me opens a single room. Woman: I'm very sorry. Let me check. Yes, there was a mistake with your booking. A double room is available on the fifth floor, with a view of the harbor. Man: That sounds good. Woman: I'll have a porter carry your bags, and the breakfast tomorrow is on us.",
]


def _norm(text: str) -> str:
	return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", text.lower())).strip()


def chi_square_uniform(counts: list[int]) -> float:
	total = sum(counts)
	expected = total / len(counts) if total else 0
	return sum((c - expected) ** 2 / expected for c in counts) if expected else 0.0


def is_valid(q: dict) -> bool:
	options = q.get("options") or []
	return len(options) == 4 and len({_norm(str(o)) for o in options}) == 4 and isinstance(q.get("correct_index"), int) and 0 <= q["correct_index"] < 4


async def generate_raw(model: str, transcript: str, n: int) -> list[dict]:
	"""Một lần sinh THÔ (chưa kiểm chứng, chưa xáo) bằng đúng prompt app; chỉ đổi model sinh."""
	get_settings().ollama_fast_model_name = model
	original = llm_service._verified_mcq

	async def passthrough(questions, passage, prompt_key, index_key, want):
		return questions[:want]

	llm_service._verified_mcq = passthrough
	try:
		return await llm_service.generate_listening_questions(transcript, n)
	finally:
		llm_service._verified_mcq = original


async def solver_agreement(solver: str, transcript: str, questions: list[dict]) -> list[bool]:
	items = []
	for q in questions:
		order = random.sample(range(4), 4)
		items.append({"prompt": q["question"], "passage": transcript, "options": [q["options"][i] for i in order], "correct_index": order.index(q["correct_index"])})
	answers = await llm_service.solve_toeic_items(items, None, solver)
	return [set(a) == {item["correct_index"]} for a, item in zip(answers, items)]


def use_evidence_first_schema() -> None:
	"""Biến thể: model phải viết trích dẫn căn cứ TRƯỚC khi chọn đáp án (Ollama sinh theo thứ tự thuộc tính của schema)."""
	item = llm_service._LISTENING_QUESTIONS_SCHEMA["properties"]["questions"]["items"]
	props = item["properties"]
	item["properties"] = {k: props[k] for k in ("question", "evidence_quote", "options", "correct_index", "trap_note")}


async def run(args: argparse.Namespace) -> None:
	if args.variant == "evidence_first":
		use_evidence_first_schema()
	generators = args.generators.split(",")
	records = []
	for model in generators:
		for _ in range(args.repeats):
			for t_index, transcript in enumerate(TRANSCRIPTS):
				start = time.perf_counter()
				try:
					questions = await generate_raw(model, transcript, args.questions)
					seconds = time.perf_counter() - start
					valid = [q for q in questions if is_valid(q)]
					agree = await solver_agreement(args.solver, transcript, valid) if valid else []
				except Exception as error:  # noqa: BLE001 — ghi nhận lượt hỏng, không dừng cả thực nghiệm
					records.append({"model": model, "transcript": t_index, "error": str(error)[:200]})
					continue
				records.append({
					"model": model, "transcript": t_index, "seconds": round(seconds, 2), "n": len(questions), "valid": len(valid),
					"verbatim": [_norm(str(q.get("evidence_quote", ""))) in _norm(transcript) for q in valid],
					"positions": [q["correct_index"] for q in valid], "agree": agree,
				})
				print(model, t_index, records[-1]["valid"], records[-1]["seconds"], flush=True)
	(OUT / f"{args.out}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
	lines = [
		f"# Chất lượng câu hỏi nghe hiểu (solver độc lập: `{args.solver}`)\n",
		"| Model sinh | lượt OK | câu hợp lệ | trích nguyên văn | đồng thuận solver | vị trí đáp án A/B/C/D | chi² (df=3) | thời gian sinh TB (s) |",
		"|---|---|---|---|---|---|---|---|",
	]
	for model in generators:
		rows = [r for r in records if r["model"] == model]
		ok = [r for r in rows if "error" not in r]
		if not ok:
			lines.append(f"| {model} | 0/{len(rows)} | - | - | - | - | - | - |")
			continue
		verbatim = [v for r in ok for v in r["verbatim"]]
		agree = [v for r in ok for v in r["agree"]]
		counts = [sum(r["positions"].count(i) for r in ok) for i in range(4)]
		lines.append(
			f"| {model} | {len(ok)}/{len(rows)} | {sum(r['valid'] for r in ok)}/{sum(r['n'] for r in ok)} | {sum(verbatim)}/{len(verbatim)} | "
			f"{sum(agree)}/{len(agree)} | {'/'.join(map(str, counts))} | {chi_square_uniform(counts):.2f} | {statistics.mean(r['seconds'] for r in ok):.1f} |"
		)
	(OUT / f"{args.out}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	parser = argparse.ArgumentParser()
	parser.add_argument("--generators", default="lumina-fast-gemma")
	parser.add_argument("--solver", default="llama3.1:8b")
	parser.add_argument("--questions", type=int, default=5)
	parser.add_argument("--repeats", type=int, default=1)
	parser.add_argument("--variant", default="baseline", choices=["baseline", "evidence_first"])
	parser.add_argument("--out", default="item_quality")
	asyncio.run(run(parser.parse_args()))
