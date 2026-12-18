# Thực nghiệm các tác vụ SINH bài chưa đo bằng model nhanh (ollama_fast_model_name = nemotron e2b): skim/scan, True/False/Not Given, IELTS
# Speaking, đề luận mẫu, guess challenge, word family, đoạn sắp xếp, grammar blocks, truyện, câu thoại phim. Gọi đúng hàm service thật, chấm bằng
# kiểm tra CẤU TRÚC tự động (đủ số lượng, đúng định dạng, từ bắt buộc có mặt, độ dài, không lẫn ký tự lạ/markdown) — KHÔNG đo độ hay/đúng nghĩa.
# Mỗi (tác vụ, đầu vào, lần lặp) chạy 2 chế độ: suy luận TẮT (mặc định của app) và BẬT (think=None, model tự quyết) => cặp so sánh cho chính sách suy luận.
# Chạy (trong container api): python experiments/run_gen_tasks.py run [--reps 2] [--tasks a,b]  |  summary   -> results/gen_tasks.jsonl + .md
# Tiếp tục được nếu bị ngắt (bỏ qua khóa đã có trong jsonl).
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
RAW = ROOT / "results" / "gen_tasks.jsonl"
REPORT = ROOT / "results" / "gen_tasks.md"
MODES = ("off", "on")

import ollama  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.services import llm_service as L  # noqa: E402

FORCE_THINK = False
_orig_chat = ollama.Client.chat


def _chat(self, *args, **kwargs):
	if FORCE_THINK:
		kwargs["think"] = None  # để model tự quyết (nemotron mặc định suy luận)
	return _orig_chat(self, *args, **kwargs)


ollama.Client.chat = _chat

FOREIGN = re.compile(r"[぀-ヿ一-鿿Ѐ-ӿ฀-๿가-힯]")
MARKDOWN = re.compile(r"\*\*|__|^\s*#{1,6}\s|^\s*[-*•]\s", re.MULTILINE)


def words(text: str) -> list[str]:
	return re.findall(r"[A-Za-z']+", text)


def clean(*texts) -> bool:
	joined = " ".join(str(t) for t in texts)
	return not FOREIGN.search(joined) and not MARKDOWN.search(joined)


def _letters(text: str) -> str:
	return re.sub(r"[^a-z]", "", text.lower())


def stem_in(term: str, text: str) -> bool:
	stem = term.lower()[: max(3, len(term) - 2)]
	return stem in text.lower()


PASSAGES = [
	"Many people think that cities are always noisy, but some neighbourhoods have quiet parks where residents meet every morning. In the Riverside district, a small group "
	"of volunteers started a community garden in 2019. They grow tomatoes, beans and herbs, and they sell the extra vegetables on Saturdays. The money pays for new tools and "
	"for lessons that teach children how to cook healthy meals. Last year, more than two hundred families visited the garden, and the city council promised to give the group "
	"a second plot of land. The volunteers say that the best part of the project is not the food but the friendships that grow between neighbours.",
	"The invention of the bicycle changed how people travelled in the nineteenth century. Early models had wooden wheels and no pedals, so riders pushed themselves along with "
	"their feet. In 1885 a safer design with two wheels of equal size and a chain appeared, and it quickly became popular because it was cheaper than a horse. Women also "
	"began to ride, which gave them new freedom to travel without a chaperone. Today more than a billion bicycles are used around the world, and many cities are building "
	"special lanes to encourage cycling instead of driving.",
	"Sleep is important for learning. When we sleep, the brain moves new information from short-term memory to long-term memory. Students who sleep eight hours before an exam "
	"usually remember more facts than students who stay awake all night to study. Scientists also found that a short nap of twenty minutes in the afternoon can improve "
	"concentration. However, napping for more than an hour may make people feel tired, and drinking coffee late in the evening can make it harder to fall asleep at night.",
]

TASKS: dict[str, dict] = {}


def task(name: str, inputs: list[dict]):
	def deco(fn):
		TASKS[name] = {"inputs": inputs, "check": fn}
		return fn
	return deco


# Mỗi hàm check(result, args) -> dict[str, bool]; ngoại lệ trong check = tất cả False.
@task("skim_passage", [{"topic": t, "level": lv} for t, lv in [("a trip to the market", "A2"), ("renewable energy", "B2"), ("learning a new language", "B1"), ("city life", "C1")]])
def chk_skim_passage(r, a):
	n = len(words(r["content"]))
	vocab = r["target_vocab_words"]
	return {"spec_words_100_230": 100 <= n <= 230, "spec_vocab_4_6": 4 <= len(vocab) <= 6, "vocab_in_text": all(stem_in(v, r["content"]) for v in vocab), "clean": clean(r["title"], r["content"], *vocab)}


@task("skim_questions", [{"passage_content": p, "level": lv, "num_questions": 3} for p, lv in zip(PASSAGES, ["A2", "B1", "B2"])] + [{"passage_content": PASSAGES[0], "level": "B1", "num_questions": 4}])
def chk_skim_q(r, a):
	return {"count": len(r) == a["num_questions"], "four_options": all(len(q["options"]) == 4 for q in r), "unique_options": all(len({o.strip().lower() for o in q["options"]}) == 4 for q in r),
		"index_in_range": all(0 <= q["correct_option_index"] < len(q["options"]) for q in r), "clean": clean(*[q["question_text"] for q in r], *[o for q in r for o in q["options"]])}


@task("tfng", [{"passage_content": p, "level": lv, "num_questions": n} for p, lv, n in zip(PASSAGES + [PASSAGES[1]], ["A2", "B1", "B2", "B1"], [6, 6, 6, 3])])
def chk_tfng(r, a):
	n = a["num_questions"]
	not_given = max(1, n // 3)
	true = (n - not_given + 1) // 2
	false = n - not_given - true
	count = {k: sum(1 for q in r if q["answer"] == k) for k in ("True", "False", "Not Given")}
	return {"count": len(r) == n, "spec_answer_mix": count == {"True": true, "False": false, "Not Given": not_given}, "explanation": all(len(q["explanation"].split()) >= 4 for q in r),
		"clean": clean(*[q["statement"] for q in r], *[q["explanation"] for q in r])}


@task("ielts_exam", [{"topic": t} for t in ["travel", "technology", "food", None]])
def chk_ielts(r, a):
	theme = (a["topic"] or "").lower()
	parts = r["part1_questions"] + [r["cue_card"]["topic"]] + r["part3_questions"]
	return {"p1_4": len(r["part1_questions"]) == 4, "bullets_4": len(r["cue_card"]["bullets"]) == 4, "p3_3": len(r["part3_questions"]) == 3,
		"describe": r["cue_card"]["topic"].strip().lower().startswith("describe"), "spec_on_theme": (not theme) or sum(theme in p.lower() for p in parts) >= 3, "clean": clean(*parts, *r["cue_card"]["bullets"])}


@task("free_topic_options", [{"certificate_style": c, "level": lv} for c, lv in [("ielts", "B2"), ("toeic", "B1"), ("cambridge", "C1"), ("ielts", "A2")]])
def chk_options(r, a):
	return {"count_ge2": len(r) >= 2, "spec_count_3": len(r) == 3, "distinct": len({p.strip().lower() for p in r}) == len(r), "long_enough": all(len(words(p)) >= 8 for p in r), "clean": clean(*r)}


@task("guess_challenge", [{"term": t, "definition": d} for t, d in [("reluctant", "unwilling and hesitant"), ("fragile", None), ("negotiate", "to discuss to reach an agreement"), ("curious", None)]])
def chk_guess(r, a):
	s = r["challenge_sentence"]
	return {"one_blank": s.count(L.GUESS_BLANK) == 1, "term_hidden": a["term"].lower() not in s.lower(), "three_distractors": len(r["distractors"]) == 3,
		"distinct": len({d.lower() for d in r["distractors"]}) == 3 and a["term"].lower() not in [d.lower() for d in r["distractors"]], "clean": clean(s.replace(L.GUESS_BLANK, "x"), *r["distractors"])}


@task("word_family", [{"term": t} for t in ["decide", "success", "create", "happy"]])
def chk_family(r, a):
	forms = [e["word"].lower() for e in r["word_family"]]
	return {"nonempty": bool(forms or r["collocations"]), "spec_family_ge3": len(forms) >= 3, "spec_has_term": a["term"].lower() in forms, "spec_collocations_5_8": 5 <= len(r["collocations"]) <= 8,
		"spec_colloc_on_topic": all(any(stem_in(w, c) for w in {a["term"], *forms}) for c in r["collocations"]) if r["collocations"] else False, "clean": clean(*forms, *r["collocations"])}


@task("rearrange_paragraph", [{"level": lv} for lv in ["A2", "B1", "B2", "C1"]])
def chk_paragraph(r, a):
	sentences = [s for s in re.split(r"(?<=[.!?])\s+", r.strip()) if s]
	return {"five_sentences": len(sentences) == 5, "single_paragraph": "\n\n" not in r.strip(), "no_title_or_comment": not re.match(r"^\s*(title|here|sure)", r.strip(), re.I), "clean": clean(r)}


@task("grammar_blocks", [{"sentence": s, "level": lv} for s, lv in [("Yesterday my brother bought a new bicycle near the station.", "B1"), (None, "A2"), ("Although it was raining, we decided to walk to the park.", "B2"), (None, "C1")]])
def chk_blocks(r, a):
	chunks = r["chunks"]
	joined = " ".join(c.strip() for c in chunks)
	orders = r["alternative_orders"]
	return {"chunks_3_6": 3 <= len(chunks) <= 6, "letters_match_sentence": _letters(joined) == _letters(a["sentence"] or r["sentence"]), "spec_exact_rejoin": joined == r["sentence"].strip() and (a["sentence"] is None or joined == a["sentence"]),
		"spec_orders_valid": all(sorted(o) == list(range(len(chunks))) for o in orders), "clean": clean(r["sentence"], *chunks)}


@task("story", [{"terms": t, "theme": th, "length": ln} for t, th, ln in [(["borrow", "journey", "tired"], "a rainy day", "short"), (["market", "forget", "neighbour", "laugh"], None, "medium"), (["deadline", "manager", "improve"], "office life", "short"), (["garden", "patient", "grow", "season"], "growing vegetables", "medium")]])
def chk_story(r, a):
	target = L.STORY_LENGTH_WORDS[a["length"]]
	n = len(words(r))
	return {"spec_length": 0.65 * target <= n <= 1.35 * target, "all_terms": all(stem_in(t, r) for t in a["terms"]), "no_title_or_comment": not re.match(r"^\s*(title|here|sure)", r.strip(), re.I), "clean": clean(r)}


@task("movie_sentences", [{"phrase": p, "count": 3} for p in ["look forward to", "give up", "I can't believe", "by the way"]])
def chk_movie(r, a):
	need = [w for w in words(a["phrase"].lower()) if len(w) >= 3]
	return {"count": len(r) == a["count"], "words_6_24": all(6 <= len(words(s)) <= 24 for s in r), "has_phrase": all(all(w[: max(3, len(w) - 2)] in s.lower() for w in need) for s in r), "clean": clean(*r)}


def _load() -> list[dict]:
	return [json.loads(line) for line in RAW.read_text(encoding="utf-8").split("\n") if line.strip()] if RAW.exists() else []


def _fn(name: str):
	return {
		"skim_passage": L.generate_skim_scan_passage, "skim_questions": L.generate_skim_scan_questions, "tfng": L.generate_tfng_questions,
		"ielts_exam": L.generate_ielts_exam, "free_topic_options": L.generate_free_topic_prompt_options, "guess_challenge": L.generate_guess_challenge,
		"word_family": L.generate_word_family, "rearrange_paragraph": L.generate_rearrange_paragraph, "grammar_blocks": L.generate_grammar_blocks,
		"story": L.generate_story, "movie_sentences": L.generate_movie_example_sentences,
	}[name]


async def run(reps: int, only: set[str]) -> None:
	global FORCE_THINK
	done = {(r["task"], r["mode"], r["input"], r["rep"]) for r in _load()}
	for name, spec in TASKS.items():
		if only and name not in only:
			continue
		for index, args in enumerate(spec["inputs"]):
			for rep in range(reps):
				for mode in MODES:
					if (name, mode, index, rep) in done:
						continue
					FORCE_THINK = mode == "on"
					start = time.perf_counter()
					error, result, checks = None, None, {}
					try:
						result = await _fn(name)(**args)
					except Exception as exc:  # noqa: BLE001 - ghi nhận mọi lỗi để thống kê
						error = getattr(exc, "code", None) or type(exc).__name__
					seconds = round(time.perf_counter() - start, 1)
					if error is None:
						try:
							checks = spec["check"](result, args)
						except Exception as exc:  # noqa: BLE001
							checks = {"check_error": False}
							error = f"check:{type(exc).__name__}"
					row = {"task": name, "mode": mode, "input": index, "rep": rep, "seconds": seconds, "error": error, "checks": checks, "result": result}
					with RAW.open("a", encoding="utf-8") as handle:
						handle.write(json.dumps(row, ensure_ascii=False) + "\n")
					print(f"{name:20} in{index} r{rep} {mode:3} {seconds:6.1f}s {'ERR ' + error if error else ('ok' if all(checks.values()) else 'FAIL ' + ','.join(k for k, v in checks.items() if not v))}", flush=True)
	FORCE_THINK = False


def _pct(k: int, n: int) -> str:
	return f"{round(100 * k / n)}%" if n else "-"


def _recheck(row: dict) -> dict:
	"""Tính lại kiểm tra từ kết quả đã lưu (không gọi lại model) để đổi tiêu chí mà không phải chạy lại."""
	if row["error"] is not None and not row["error"].startswith("check:"):
		return {}
	spec = TASKS[row["task"]]
	try:
		return spec["check"](row["result"], spec["inputs"][row["input"]])
	except Exception:  # noqa: BLE001
		return {"check_error": False}


def summary() -> None:
	rows = _load()
	settings = get_settings()
	lines = ["# Thực nghiệm các tác vụ sinh bài bằng model nhanh", "",
		f"Model nhanh: `{settings.ollama_fast_model_name}`. Kiểm tra CẤU TRÚC tự động, không đo độ hay hay đúng nghĩa. 'tắt'/'bật' = suy luận. "
		"**Theo app** = gọi thành công và qua các kiểm tra mà app tự ép/lọc (đếm, định dạng, chữ khớp câu gốc, ký tự lạ/markdown). "
		"**Đúng prompt** = thêm các yêu cầu có trong prompt nhưng app không ép (tiền tố `spec_`: độ dài, cơ cấu đáp án, đủ 3 đề, v.v.). "
		"Phân loại `spec_` được làm SAU khi xem dữ liệu thô, để khớp cách app tự xác thực.", "",
		"| Tác vụ | Lượt/chế độ | Theo app (tắt) | Theo app (bật) | Đúng prompt (tắt) | Đúng prompt (bật) | Lỗi gọi (tắt/bật) | Giây TB (tắt) | Giây TB (bật) | Trượt nhiều nhất (tắt) |", "|---|---|---|---|---|---|---|---|---|---|"]
	for name in TASKS:
		cell = {}
		for mode in ("off", "on"):
			group = [r for r in rows if r["task"] == name and r["mode"] == mode]
			app_ok = spec_ok = errors = 0
			failing: dict[str, int] = {}
			for r in group:
				checks = _recheck(r)
				failed_app = r["error"] is not None and not r["error"].startswith("check:") or any(not v for k, v in checks.items() if not k.startswith("spec_"))
				failed_spec = failed_app or any(not v for v in checks.values())
				app_ok += not failed_app
				spec_ok += not failed_spec
				errors += r["error"] is not None
				for key, ok in checks.items():
					if not ok:
						failing[key] = failing.get(key, 0) + 1
			secs = [r["seconds"] for r in group]
			cell[mode] = (len(group), app_ok, spec_ok, errors, statistics.mean(secs) if secs else 0, failing)
		n, a1, s1, e1, t1, f1 = cell["off"]
		n2, a2, s2, e2, t2, _ = cell["on"]
		worst = ", ".join(f"{k} {c}" for k, c in sorted(f1.items(), key=lambda kv: -kv[1])[:2]) or "-"
		lines.append(f"| {name} | {n}/{n2} | {_pct(a1, n)} | {_pct(a2, n2)} | {_pct(s1, n)} | {_pct(s2, n2)} | {e1}/{e2} | {t1:.1f} | {t2:.1f} | {worst} |")
	REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	parser = argparse.ArgumentParser()
	parser.add_argument("command", choices=["run", "summary"])
	parser.add_argument("--reps", type=int, default=2)
	parser.add_argument("--tasks", default="")
	parser.add_argument("--out", default="gen_tasks", help="tên file kết quả (không đuôi), vd gen_tasks_gemma cho baseline")
	parser.add_argument("--modes", default="off,on")
	args = parser.parse_args()
	RAW, REPORT = ROOT / "results" / f"{args.out}.jsonl", ROOT / "results" / f"{args.out}.md"
	MODES = tuple(args.modes.split(","))
	RAW.parent.mkdir(parents=True, exist_ok=True)
	if args.command == "summary":
		summary()
	else:
		asyncio.run(run(args.reps, {t for t in args.tasks.split(",") if t}))
		summary()
