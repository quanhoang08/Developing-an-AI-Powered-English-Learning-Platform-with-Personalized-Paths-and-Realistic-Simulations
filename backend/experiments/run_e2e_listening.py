# Do END-TO-END generate_listening_questions (sinh + kiem chung + viet trap_note) tren 6 transcript x N lan: thoi gian tong,
# ty le trap_note dung dinh dang (khong "option N", nhac den it nhat mot lua chon sai trong dau ngoac kep, khong phai ban du phong).
# Chay trong container api:  python experiments/run_e2e_listening.py --repeats 3
import argparse
import asyncio
import json
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT))

from app.services import llm_service  # noqa: E402
from run_item_quality import TRANSCRIPTS  # noqa: E402


def note_ok(q: dict) -> dict:
	note = q["trap_note"]
	wrong = [o for i, o in enumerate(q["options"]) if i != q["correct_index"]]
	return {
		"no_option_number": re.search(r"\boption \d\b", note, re.I) is None,
		"names_wrong_option": any(o.strip().lower() in note.lower() for o in wrong),
		"not_fallback": not note.startswith("The audio says:"),
	}


async def main(repeats: int) -> None:
	await llm_service.warm_fast_model()
	times, checks, counts = [], [], []
	for _ in range(repeats):
		for t in TRANSCRIPTS:
			start = time.perf_counter()
			try:
				questions = await llm_service.generate_listening_questions(t, 5)
			except Exception as error:  # noqa: BLE001
				print("FAILED", str(error)[:80], flush=True)
				continue
			times.append(time.perf_counter() - start)
			counts.append(len(questions))
			checks += [note_ok(q) for q in questions]
			print(round(times[-1], 1), len(questions), flush=True)
	n = len(checks)
	print(json.dumps({"runs": len(times), "mean_s": round(statistics.mean(times), 1), "median_s": round(statistics.median(times), 1), "max_s": round(max(times), 1),
		"questions": n, **{k: f"{sum(c[k] for c in checks)}/{n}" for k in checks[0]}}, ensure_ascii=False))


if __name__ == "__main__":
	parser = argparse.ArgumentParser()
	parser.add_argument("--repeats", type=int, default=3)
	asyncio.run(main(parser.parse_args().repeats))
