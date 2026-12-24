# Tìm nguyên nhân gốc đề adaptive thiếu câu (mục 7.8: TB 4,8/6 câu). Không sửa app: bọc các hàm của llm_service để đếm số câu còn lại sau MỖI bước:
#   raw (model sinh) -> sau lọc source_index + chép câu sai -> hợp lệ (đủ 4 lựa chọn khác nhau, correct_index hợp lệ) -> giải lại khớp đáp án -> kết quả trả về.
# Chạy:  python experiments/run_adaptive_funnel.py run | report      (env FUNNEL_REPS, mặc định 4 lượt x 6 hồ sơ)
import asyncio
import json
import os
import sys
import time

import lib
from app.services import llm_service as L
from run_personalization import NUM_QUESTIONS, PROFILES

OUT = lib.RESULTS_DIR / os.environ.get("FUNNEL_OUT", "adaptive_funnel.jsonl")
state: dict = {}

_fast_json, _verified, _solve = L._fast_json, L._verified_mcq, L.solve_toeic_items


def fast_json(prompt, schema, *args, **kwargs):
	result = _fast_json(prompt, schema, *args, **kwargs)
	state["raw"] = result["questions"]
	return result


async def verified(questions, passage, prompt_key, index_key, want):
	state["after_filters"] = len(questions)
	# Lý do loại ở bước "hợp lệ" của _verified_mcq (cùng điều kiện; chạy trên bản đã _clean_options như app).
	reasons = []
	for q in map(L._clean_options, questions):
		options = q.get("options") or []
		if len(options) != 4:
			reasons.append(f"{len(options)}_options")
		elif not (isinstance(q.get(index_key), int) and 0 <= q[index_key] < 4):
			reasons.append("bad_index")
		elif len({str(o).strip().lower() for o in options}) != 4:
			reasons.append("duplicate_options")
	state["invalid_reasons"] = reasons
	state["invalid_samples"] = [q for q in map(L._clean_options, questions) if len(q.get("options") or []) != 4 or len({str(o).strip().lower() for o in q["options"]}) != 4][:3]
	return await _verified(questions, passage, prompt_key, index_key, want)


async def solve(items, *args, **kwargs):
	answers = await _solve(items, *args, **kwargs)
	state["sent"] = len(items)
	state["kept"] = sum(set(a) == {item["correct_index"]} for item, a in zip(items, answers))
	state["wrong"] = [{"prompt": item["prompt"], "options": item["options"], "generated": item["correct_index"], "solver": sorted(a)} for item, a in zip(items, answers) if set(a) != {item["correct_index"]}]
	return answers


async def run() -> None:
	L._fast_json, L._verified_mcq, L.solve_toeic_items = fast_json, verified, solve
	done = {(r["profile"], r["rep"], r.get("arm", "rule")) for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())} if OUT.exists() else set()
	# Chế độ xen kẽ norule/rule cần hằng L._ADAPTIVE_DISTINCT_RULE (nối vào prompt adaptive); hằng đó đã bị gỡ sau khi đo (kết quả: adaptive_funnel_ab.md), nên chỉ còn nhánh "norule" chạy được.
	rule = getattr(L, "_ADAPTIVE_DISTINCT_RULE", "")
	arms = {"rule": rule, "norule": ""}
	for rep in range(int(os.environ.get("FUNNEL_REPS", "4"))):
		for name, errors, arm in [(n, e, a) for n, e in PROFILES.items() for a in os.environ.get("FUNNEL_ARMS", "rule").split(",")]:
			if (name, rep, arm) in done:
				continue
			L._ADAPTIVE_DISTINCT_RULE = arms[arm]
			state.clear()
			started = time.time()
			try:
				final = await L.generate_adaptive_quiz(errors, NUM_QUESTIONS)
			except L.AIServiceError as error:
				final, state["error"] = [], error.code
			raw = state.get("raw", [])
			record = {"profile": name, "rep": rep, "arm": arm, "seconds": round(time.time() - started, 1), "requested": NUM_QUESTIONS + L._ADAPTIVE_EXTRA, "raw": len(raw),
				"bad_source_index": sum(not (isinstance(q.get("source_index"), int) and 0 <= q["source_index"] < len(errors)) for q in raw),
				"after_filters": state.get("after_filters"), "sent": state.get("sent"), "kept": state.get("kept"), "final": len(final), "wrong": state.get("wrong", []), "error": state.get("error"),
				"invalid_reasons": state.get("invalid_reasons", []), "invalid_samples": state.get("invalid_samples", []), "copied": sum(L._copies_learner_sentence(q.get("question_text", ""), errors) for q in raw)}
			with OUT.open("a", encoding="utf-8") as handle:
				handle.write(json.dumps(record, ensure_ascii=False) + "\n")
			print({k: v for k, v in record.items() if k != "wrong"}, flush=True)


def report() -> None:
	rows = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()]
	n = len(rows)
	mean = lambda key: sum(r[key] or 0 for r in rows) / n
	lines = [f"# Phễu số câu của đề adaptive ({n} đề, yêu cầu {NUM_QUESTIONS}, sinh {rows[0]['requested']})", "", "| Bước | Số câu TB mỗi đề |", "|---|---|",
		f"| Model sinh ra | {mean('raw'):.2f} |", f"| Sau lọc source_index sai + chép câu sai | {mean('after_filters'):.2f} |",
		f"| Hợp lệ, gửi đi giải lại | {mean('sent'):.2f} |", f"| Giải lại khớp đáp án sinh | {mean('kept'):.2f} |", f"| Trả về người học (tối đa {NUM_QUESTIONS}) | {mean('final'):.2f} |", ""]
	fallback = sum((r["kept"] or 0) < 3 and (r["sent"] or 0) > 0 for r in rows)
	lines += [f"- Đề phải trả bản CHƯA kiểm chứng vì giải lại khớp < 3 câu: {fallback}/{n}",
		f"- Đề đủ {NUM_QUESTIONS} câu: {sum(r['final'] >= NUM_QUESTIONS for r in rows)}/{n}",
		f"- Đề lỗi: {sum(bool(r['error']) for r in rows)}/{n}", f"- Câu sai source_index (tổng): {sum(r['bad_source_index'] for r in rows)}", ""]
	lines += ["Mất mát từng bước (TB mỗi đề): " + ", ".join(f"{a} {mean(c) - mean(b):+.2f}" for a, b, c in
		[("raw→lọc", "raw", "after_filters"), ("lọc→hợp lệ", "after_filters", "sent"), ("hợp lệ→khớp", "sent", "kept")]), ""]
	reasons = [x for r in rows for x in r.get("invalid_reasons", [])]
	lines += [f"Câu chép câu sai (trong raw): {sum(r.get('copied', 0) for r in rows)}", "Lý do câu không hợp lệ: " + (", ".join(f"{k}={reasons.count(k)}" for k in sorted(set(reasons))) or "không có dữ liệu"), ""]
	lines += [f"- mẫu không hợp lệ: {s}" for r in rows for s in r.get("invalid_samples", [])][:6]
	wrong = [w for r in rows for w in r["wrong"]]
	lines += [f"Câu bị giải lại không khớp: {len(wrong)}. Mẫu (đáp án sinh vs đáp án giải):", ""]
	lines += [f"- {w['prompt'][:110]!r} options={w['options']} sinh={w['generated']} giải={w['solver']}" for w in wrong[:12]]
	(lib.RESULTS_DIR / "adaptive_funnel.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


def ab() -> None:
	"""So norule với rule theo cặp (cùng hồ sơ và lần): số câu trả về, đề đủ câu, câu trùng lựa chọn, thời gian; bootstrap 95% cho chênh lệch."""
	import random
	rows = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()]
	by = {(r["profile"], r["rep"], r["arm"]): r for r in rows}
	keys = sorted({(p, rep) for p, rep, _ in by if (p, rep, "norule") in by and (p, rep, "rule") in by})
	lines = [f"# Quy tắc 'lựa chọn phải khác nhau' ({len(keys)} cặp xen kẽ)", "", "| | norule | rule |", "|---|---|---|"]
	stats = {
		"Số câu trả về TB (yêu cầu 6)": lambda r: r["final"], "Đề đủ 6 câu": lambda r: r["final"] >= NUM_QUESTIONS,
		"Câu trùng lựa chọn (trong 7 câu sinh)": lambda r: len(r["invalid_reasons"]), "Giây mỗi đề": lambda r: r["seconds"], "Câu giải lại khớp TB": lambda r: r["kept"] or 0}
	for label, fn in stats.items():
		lines.append(f"| {label} | " + " | ".join(f"{sum(fn(by[k + (arm,)]) for k in keys) / len(keys):.2f}" for arm in ("norule", "rule")) + " |")
	diffs = [by[k + ("rule",)]["final"] - by[k + ("norule",)]["final"] for k in keys]
	rng = random.Random(0)
	means = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(5000))
	lines += ["", f"Chênh số câu trả về (rule − norule) theo cặp: {sum(diffs) / len(diffs):+.2f} [{means[125]:+.2f}, {means[4875]:+.2f}]"]
	(lib.RESULTS_DIR / "adaptive_funnel_ab.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	{"run": lambda: asyncio.run(run()), "report": report, "ab": ab}[sys.argv[1]]()
