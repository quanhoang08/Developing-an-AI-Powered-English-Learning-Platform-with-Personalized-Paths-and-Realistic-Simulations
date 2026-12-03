# Đo bước kiểm chứng llm_service._verified_mcq trên đường chạy THẬT của generate_listening_questions:
#   - thời gian sinh vs thời gian kiểm chứng (giây), phần trăm tăng thêm
#   - tỉ lệ rơi về "trả bản chưa kiểm chứng" (quá ít câu đạt hoặc solver lỗi)
#   - số câu bị loại / số câu sinh dư (7 câu sinh, giữ 5)
#   - đồng thuận của solver ĐỘC LẬP (llama) với khoá, TRƯỚC lọc (5 câu đầu của 7) và SAU lọc (5 câu trả về) -> hiệu quả lọc
# Giai đoạn 1 chỉ chạy gemma (không xen model khác nên thời gian không dính phí nạp model); giai đoạn 2 mới cho llama giải.
# Chạy trong container api:  python experiments/verify_cost.py --repeats 3
import argparse
import asyncio
import json
import logging
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results"

from app.core.config import get_settings  # noqa: E402
from app.services import llm_service  # noqa: E402
from run_item_quality import TRANSCRIPTS, solver_agreement  # noqa: E402


class _Fallback(logging.Handler):
	def __init__(self) -> None:
		super().__init__()
		self.hit = False

	def emit(self, record: logging.LogRecord) -> None:
		if "verify kept" in record.getMessage():
			self.hit = True


async def one_run(transcript: str) -> dict:
	original = llm_service._verified_mcq
	seen: dict = {}

	async def timed(questions, passage, prompt_key, index_key, want):
		start = time.perf_counter()
		out = await original(questions, passage, prompt_key, index_key, want)
		seen.update(verify_s=time.perf_counter() - start, inp=questions, out=out)
		return out

	handler = _Fallback()
	llm_service.logger.addHandler(handler)
	llm_service._verified_mcq = timed
	start = time.perf_counter()
	try:
		await llm_service.generate_listening_questions(transcript, 5)
	finally:
		llm_service._verified_mcq = original
		llm_service.logger.removeHandler(handler)
	total = time.perf_counter() - start
	return {"gen_s": total - seen["verify_s"], "verify_s": seen["verify_s"], "inp": seen["inp"], "out": seen["out"], "fallback": handler.hit}


async def main(args: argparse.Namespace) -> None:
	get_settings().ollama_fast_model_name = args.generator
	await llm_service.warm_fast_model()
	runs, failed = [], 0
	for _ in range(args.repeats):
		for t_index, transcript in enumerate(TRANSCRIPTS):
			try:
				run = await one_run(transcript)
			except Exception as error:  # noqa: BLE001 — timeout Ollama: ghi nhận lượt hỏng, không dừng cả thực nghiệm
				print(t_index, "FAILED", str(error)[:80], flush=True)
				failed += 1
				continue
			run["transcript"] = t_index
			runs.append(run)
			print(t_index, round(run["gen_s"], 1), round(run["verify_s"], 1), len(run["inp"]), len(run["out"]), run["fallback"], flush=True)
	records = []
	for run in runs:  # giai đoạn 2: solver độc lập
		transcript = TRANSCRIPTS[run["transcript"]]
		before = run["inp"][:5]  # thứ tự gốc: người học nhận 5 câu đầu nếu KHÔNG kiểm chứng
		records.append({
			"transcript": run["transcript"], "gen_s": round(run["gen_s"], 2), "verify_s": round(run["verify_s"], 2), "n_in": len(run["inp"]),
			"n_out": len(run["out"]), "fallback": run["fallback"],
			"agree_before": await solver_agreement(args.solver, transcript, before), "agree_after": await solver_agreement(args.solver, transcript, run["out"]),
		})
	OUT.mkdir(exist_ok=True)
	(OUT / "verify_cost.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
	gen, ver = statistics.mean(r["gen_s"] for r in records), statistics.mean(r["verify_s"] for r in records)
	before = [x for r in records for x in r["agree_before"]]
	after = [x for r in records for x in r["agree_after"]]
	fallbacks = sum(r["fallback"] for r in records)
	lines = [
		f"# Đo `_verified_mcq` ({len(records)} lượt, generator `{args.generator}`, solver độc lập `{args.solver}`)\n",
		"| Chỉ số | Giá trị |", "|---|---|",
		f"| Thời gian sinh TB | {gen:.1f} s |", f"| Thời gian kiểm chứng TB | {ver:.1f} s (+{100 * ver / gen:.0f}%) |",
		f"| Lượt hỏng (timeout, không tính) | {failed} |",
		f"| Rơi về bản chưa kiểm chứng | {fallbacks}/{len(records)} |",
		f"| Câu sinh dư bị loại TB | {statistics.mean(r['n_in'] - r['n_out'] for r in records):.1f} / lượt |",
		f"| Đồng thuận solver độc lập TRƯỚC lọc | {sum(before)}/{len(before)} = {100 * sum(before) / len(before):.0f}% |",
		f"| Đồng thuận solver độc lập SAU lọc | {sum(after)}/{len(after)} = {100 * sum(after) / len(after):.0f}% |",
	]
	(OUT / "verify_cost.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	parser = argparse.ArgumentParser()
	parser.add_argument("--generator", default="lumina-fast-gemma")
	parser.add_argument("--solver", default="llama3.1:8b")
	parser.add_argument("--repeats", type=int, default=3)
	asyncio.run(main(parser.parse_args()))
