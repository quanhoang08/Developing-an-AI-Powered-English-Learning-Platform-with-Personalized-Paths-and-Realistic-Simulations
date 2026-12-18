# Thực nghiệm nhiều người dùng cùng lúc: bắn song song các hàm service thật (tra từ, chat RAG, chấm Writing, sinh quiz)
# bằng asyncio.gather, đo độ trễ từng yêu cầu + tổng thời gian, so với chạy riêng lẻ. Ollama nên chạy với OLLAMA_NUM_PARALLEL=4
# (docs/public_online.md). Dùng cấu hình model mặc định của app (config.py), không override.
# Chạy (trong container api): python experiments/run_concurrency.py [--reps 3]  -> results/concurrency.md + .jsonl
import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results"

from app.core.config import get_settings  # noqa: E402
from app.services import llm_service, reading_service  # noqa: E402
from run_small_model import QUIZ_CASES  # noqa: E402

CHUNKS = [
	"The Eiffel Tower was completed in 1889 for the World's Fair in Paris. It is about 330 metres tall.",
	"Gustave Eiffel's company designed and built the tower. It was meant to stand for twenty years.",
]
ESSAY_PROMPT = "Some people think children should start school early. Discuss both views and give your opinion."
ESSAY = (
	"Many people believe that children should begin school at an early age. In my opinion, early education helps children "
	"develop social skills and curiosity. However, too much pressure may harm their happiness, so parents must choose carefully. "
	"For example, a four-year-old can learn through games instead of exams. In conclusion, early school is useful if it stays playful."
)
TERMS = [("bank", "We had a picnic on the bank of the river."), ("light", "The box was surprisingly light."),
	("run", "He decided to run a small restaurant."), ("spring", "The spring in the old chair broke."),
	("bat", "A bat flew out of the cave at night."), ("left", "Turn left at the next corner.")]


async def timed(factory):
	started = time.perf_counter()
	try:
		await factory()
		error = None
	except Exception as exc:  # noqa: BLE001 - ghi nhận mọi lỗi để thống kê
		error = getattr(exc, "code", None) or type(exc).__name__
	return round(time.perf_counter() - started, 1), error


def lookup(i):
	term, sentence = TERMS[i % len(TERMS)]
	return lambda: reading_service.lookup_term(term, sentence)


def rag():
	return lambda: llm_service.answer_grounded_question(CHUNKS, "How tall is the Eiffel Tower?", [], "ollama")


def writing():
	return lambda: llm_service.grade_open_essay(ESSAY_PROMPT, ESSAY)


def quiz():
	_, sources, count = QUIZ_CASES[0]
	return lambda: llm_service.generate_adaptive_quiz(sources, count)


SCENARIOS = {
	"1 người: tra từ": [("lookup", lookup(0))],
	"1 người: chat RAG": [("rag", rag())],
	"1 người: chấm Writing": [("writing", writing())],
	"3 người cùng tra từ": [("lookup", lookup(0)), ("lookup", lookup(1)), ("lookup", lookup(2))],
	"3 người cùng chấm Writing": [("writing", writing()), ("writing", writing()), ("writing", writing())],
	"3 người hỗn hợp (tra từ + RAG + Writing)": [("lookup", lookup(0)), ("rag", rag()), ("writing", writing())],
	"3 người hỗn hợp + 1 người sinh quiz": [("lookup", lookup(0)), ("rag", rag()), ("writing", writing()), ("quiz", quiz())],
}


async def main(reps: int) -> None:
	rows = []
	for name, jobs in SCENARIOS.items():
		for rep in range(reps):
			reading_service._LOOKUP_CACHE.clear()
			started = time.perf_counter()
			results = await asyncio.gather(*[timed(factory) for _, factory in jobs])
			wall = round(time.perf_counter() - started, 1)
			rows.append({"scenario": name, "rep": rep, "wall": wall, "items": [{"kind": kind, "s": s, "error": e} for (kind, _), (s, e) in zip(jobs, results)]})
			print(f"{name} rep{rep}: wall={wall}s " + " ".join(f"{kind}={s}s{'!' + e if e else ''}" for (kind, _), (s, e) in zip(jobs, results)), flush=True)
	(OUT / "concurrency.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
	settings = get_settings()
	lines = ["# Thực nghiệm nhiều người dùng cùng lúc", "",
		f"Model: tra từ `{settings.ollama_lookup_model_name}`, RAG `{settings.ollama_rag_model_name}`, Writing `{settings.ollama_writing_model_name}`, quiz `{settings.ollama_fast_model_name}`. {reps} lượt mỗi tình huống; lượt đầu có thể gồm thời gian nạp model.", "",
		"| Tình huống | Tổng TB (s) | Tổng lớn nhất (s) | Chậm nhất mỗi yêu cầu TB (s) | Lỗi |", "|---|---|---|---|---|"]
	for name in SCENARIOS:
		group = [r for r in rows if r["scenario"] == name]
		errors = [item["error"] for r in group for item in r["items"] if item["error"]]
		slowest = [max(item["s"] for item in r["items"]) for r in group]
		lines.append(f"| {name} | {statistics.fmean(r['wall'] for r in group):.1f} | {max(r['wall'] for r in group):.1f} | {statistics.fmean(slowest):.1f} | {len(errors)} {sorted(set(errors)) if errors else ''} |")
	lines += ["", "Chi tiết từng loại yêu cầu (TB giây):", "", "| Tình huống | " + " | ".join(["lookup", "rag", "writing", "quiz"]) + " |", "|---|---|---|---|---|"]
	for name in SCENARIOS:
		cells = []
		for kind in ["lookup", "rag", "writing", "quiz"]:
			values = [item["s"] for r in rows if r["scenario"] == name for item in r["items"] if item["kind"] == kind and not item["error"]]
			cells.append(f"{statistics.fmean(values):.1f}" if values else "-")
		lines.append(f"| {name} | " + " | ".join(cells) + " |")
	(OUT / "concurrency.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	parser = argparse.ArgumentParser()
	parser.add_argument("--reps", type=int, default=3)
	asyncio.run(main(parser.parse_args().reps))
