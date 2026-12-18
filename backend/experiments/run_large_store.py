# Truy hồi trên KHO LỚN + RERANKER (tiếp mục 7.6). Kho = 12 tài liệu cũ + ~80 tài liệu gây nhiễu cùng miền giáo dục do nemotron sinh
# (có số liệu, giờ giấc, tên giả nên có thể gây nhầm), ~8 lần số đoạn so với kho nhỏ.
# Bộ truy hồi: bm25, dense (bge-m3), hybrid (RRF), rerank (lấy top-10 của dense, nemotron chấm 0-10 từng đoạn, xếp lại, lấy top-3).
# Câu hỏi: 59 câu có đáp án × orig/para/cross của run_hard_retrieval (qa_hard.json). Đo recall, rồi sinh câu trả lời end-to-end cho dense và rerank.
# Chạy:  python experiments/run_large_store.py gen | run | report
import json
import os
import re
import sys
import time

import lib
import ollama
import run_generation as G
import run_private as P
from app.utils.chunking import chunk_document

DIS = lib.ROOT / "corpus_distractor"
HARD = lib.ROOT / "qa_hard.json"
RESULTS = lib.RESULTS_DIR / os.environ.get("LS_OUT", "large_store.jsonl")
STYLES = ("orig", "para", "cross")
RETRIEVERS = tuple(os.environ.get("LS_RETRIEVERS", "bm25,dense,hybrid,rerank").split(","))
FALLBACKS: list[int] = []
FAILED: list[int] = []
CANDIDATES = int(os.environ.get("LS_CANDIDATES", "10"))
TOPICS = [
	"library borrowing and late fees", "tuition payment methods and deadlines", "campus wifi and account security", "student ID cards and replacements",
	"parking and bicycle storage rules", "canteen hygiene and opening hours", "scholarship eligibility and application steps", "attendance and lateness policy",
	"exam registration and exam day rules", "class transfer and course withdrawal", "computer lab usage rules", "speaking club and debate club schedules",
	"teacher office hours and feedback", "placement tests and level assessment", "holiday closures and make-up classes", "certificate issuing and validity",
	"homework and assignment submission", "online learning platform guide", "student counselling and support services", "lost property and security",
	"fire safety and evacuation", "health, first aid and sick leave", "discounts for groups and returning students", "refund and course freezing policy",
	"textbooks, handouts and printing", "language exchange events", "study skills workshops", "orientation day for new students",
	"graduation and award ceremonies", "internship and career advice sessions", "classroom behaviour and phone use", "private tutoring bookings",
	"hotline, email and complaint procedure", "building map and room naming", "visitor and parent meeting rules", "audio-visual equipment booking",
	"mock exam timetable and scoring", "reading corner and quiet study zones", "cafeteria menu and allergy information", "student volunteer programme",
]


def gen() -> None:
	DIS.mkdir(exist_ok=True)
	client = ollama.Client(timeout=300)
	for index, topic in enumerate(TOPICS):
		for lang, name in (("English", "en"), ("Vietnamese", "vi")):
			path = DIS / f"{name}_{index:02d}.txt"
			if path.exists():
				continue
			prompt = (f"Write a handbook-style passage of about 300 words in {lang} for a language school, about: {topic}. "
				"Include concrete details such as numbers, times, room names and staff names. Plain text only: no title, no markdown, no bullet points.")
			text = client.chat(model=P.MODEL, messages=[{"role": "user", "content": prompt}], options={"temperature": 0.8, "seed": index * 2 + (lang == "Vietnamese")}, think=False).message.content.strip()
			text = re.sub(r"[*#]+", "", text)
			if len(text.split()) >= 150:
				path.write_text(text, encoding="utf-8")
			print(path.name, len(text.split()), flush=True)


def build():
	docs = {**lib.load_docs(P.DIR), **lib.load_docs(lib.CORPUS_TEST_DIR), **lib.load_docs(DIS)}
	chunks = [c for text in docs.values() for c in chunk_document(text, "sentence", 120, 1)]
	return docs, chunks, lib.embed(chunks), lib.BM25(chunks)


def rerank(client, question: str, candidates: list[int], chunks: list[str]) -> list[int]:
	schema = {"type": "object", "properties": {"score": {"type": "integer"}}, "required": ["score"]}
	scored = []
	for position, i in enumerate(candidates):
		prompt = (f"Question: {question}\n\nPassage: {chunks[i]}\n\nRate from 0 to 10 how likely the passage contains the specific answer to the question "
			"(10 = it states the answer explicitly, 0 = unrelated). Reply with JSON.")
		try:
			reply = client.chat(model=P.MODEL, messages=[{"role": "user", "content": prompt}], format=schema, options={"temperature": 0, "num_ctx": 8192}, think=False).message.content
			score = json.loads(reply)["score"]
		except ollama.ResponseError:
			# Ollama 0.40.24 + nemotron: đôi khi std::bad_alloc khi lấy mẫu có ràng buộc JSON với một số đoạn (lặp lại được). Lùi về gọi thường, lấy số nguyên đầu tiên.
			FALLBACKS.append(i)
			try:
				reply = client.chat(model=P.MODEL, messages=[{"role": "user", "content": prompt + " Answer with just the number."}], options={"temperature": 0, "num_ctx": 8192, "num_predict": 8}, think=False).message.content
				match = re.search(r"\d+", reply)
				score = min(int(match.group()), 10) if match else 0
			except ollama.ResponseError:
				FAILED.append(i)  # lỗi cả khi gọi thường: chấm 0 (đoạn bị coi không liên quan)
				score = 0
		scored.append((-score, position, i))  # điểm cao trước; bằng điểm giữ thứ tự dense
	return [i for _, _, i in sorted(scored)]


def run() -> None:
	_, chunks, vectors, bm25 = build()
	print("kho:", len(chunks), "đoạn", flush=True)
	rows = json.loads(HARD.read_text(encoding="utf-8"))
	done = set()
	if RESULTS.exists():
		done = {(r["retriever"], r["style"], r["id"]) for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines())}
	client = ollama.Client(timeout=600)
	# Nhúng trước mọi câu hỏi (cache trong lib.embed) để bge-m3 không chen vào giữa các lời gọi nemotron làm Ollama đổi model liên tục.
	lib.embed([q["question"] if style == "orig" else q[f"question_{style}"] for style in STYLES for q in rows if q["answerable"] or style == "orig"])
	for style in STYLES:
		for q in rows:
			if not q["answerable"] and style != "orig":
				continue
			question = q["question"] if style == "orig" else q[f"question_{style}"]
			lexical = lib.rank_by(bm25.scores(question))
			dense = lib.rank_by(lib.cosine_scores(lib.embed([question])[0], vectors))
			orderings = {"bm25": lexical, "dense": dense, "hybrid": lib.reciprocal_rank_fusion([lexical, dense])}
			for retriever in RETRIEVERS:
				if (retriever, style, q["id"]) in done:
					continue
				started = time.time()
				order = orderings[retriever] if retriever != "rerank" else rerank(client, question, dense[:CANDIDATES], chunks)
				top = [chunks[i] for i in order[:5]]
				record = {"retriever": retriever, "style": style, "id": q["id"], "top5": top, "answer": None, "retrieve_s": round(time.time() - started, 2), "fallbacks": len(FALLBACKS), "failed": len(FAILED)}
				if retriever in ("dense", "rerank") and style != "cross":
					record["answer"] = client.chat(model=P.MODEL, messages=P.messages_for("rag3", top[:3], question), options={**P.PARAMETERS, "seed": 42, "num_ctx": 8192}, think=False).message.content.strip()
				with RESULTS.open("a", encoding="utf-8") as handle:
					handle.write(json.dumps(record, ensure_ascii=False) + "\n")
			print(style, q["id"], flush=True)


def recall() -> None:
	"""Giới hạn trên của reranker: gold có nằm trong top-k ứng viên (dense, hybrid, và hợp top-5 dense + top-5 bm25) không?"""
	_, chunks, vectors, bm25 = build()
	rows = [q for q in json.loads(HARD.read_text(encoding="utf-8")) if q["answerable"]]
	lines = ["", "## Recall của tập ứng viên (giới hạn trên cho reranker; n = 59 mỗi dòng)", "", "| Tập ứng viên | Kiểu câu hỏi | gold trong tập |", "|---|---|---|"]
	for style in STYLES:
		counts = {"dense@5": 0, "dense@10": 0, "dense@20": 0, "hybrid@10": 0, "dense5+bm25-5": 0}
		for q in rows:
			question = q["question"] if style == "orig" else q[f"question_{style}"]
			lexical = lib.rank_by(bm25.scores(question))
			dense = lib.rank_by(lib.cosine_scores(lib.embed([question])[0], vectors))
			hybrid = lib.reciprocal_rank_fusion([lexical, dense])
			has = lambda ids: lib.gold_rank([chunks[i] for i in ids], q["evidence"]) is not None
			counts["dense@5"] += has(dense[:5]); counts["dense@10"] += has(dense[:10]); counts["dense@20"] += has(dense[:20])
			counts["hybrid@10"] += has(hybrid[:10]); counts["dense5+bm25-5"] += has(list(dict.fromkeys(dense[:5] + lexical[:5])))
		lines += [f"| {name} | {style} | {G.fmt_ci(value, len(rows))} |" for name, value in counts.items()]
	with (lib.RESULTS_DIR / "large_store.md").open("a", encoding="utf-8") as handle:
		handle.write("\n".join(lines) + "\n")
	print("\n".join(lines))


def compare() -> None:
	"""So rerank 10 ứng viên (large_store.jsonl) với rerank 20 ứng viên (large_store_c20.jsonl) trên cùng câu hỏi."""
	rows = {q["id"]: q for q in json.loads(HARD.read_text(encoding="utf-8"))}
	ans = [i for i, q in rows.items() if q["answerable"]]
	load = lambda name: {(r["style"], r["id"]): r for r in map(json.loads, (lib.RESULTS_DIR / name).read_text(encoding="utf-8").splitlines()) if r["retriever"] == "rerank"}
	c10, c20 = load("large_store.jsonl"), load("large_store_c20.jsonl")
	lines = ["", "## Rerank 10 so với 20 ứng viên (cùng câu hỏi, cùng kho 271 đoạn)", "", "| Ứng viên | Kiểu | hit@1 | hit@3 | hit@5 | Giây/câu | Đúng end-to-end |", "|---|---|---|---|---|---|---|"]
	flags = {}
	for name, data in (("10", c10), ("20", c20)):
		for style in STYLES:
			ranks = [lib.gold_rank(data[(style, i)]["top5"], rows[i]["evidence"]) for i in ans]
			ranks = [r if r is not None and r <= 5 else None for r in ranks]
			h = {k: sum(r is not None and r <= k for r in ranks) for k in (1, 3, 5)}
			secs = sum(data[(style, i)]["retrieve_s"] for i in ans) / len(ans)
			ok = [int(G.record_ok(data[(style, i)], rows[i])) for i in ans] if style != "cross" else None
			flags[(name, style)] = ok
			lines.append(f"| {name} | {style} | {G.fmt_ci(h[1], 59)} | {G.fmt_ci(h[3], 59)} | {G.fmt_ci(h[5], 59)} | {secs:.1f} | {G.fmt_ci(sum(ok), 59) if ok else '-'} |")
	for style in ("orig", "para"):
		mean, low, high = G.paired_bootstrap(flags[("20", style)], flags[("10", style)])
		lines.append(f"\nΔ đúng end-to-end (20 − 10), {style}: {100 * mean:+.1f} điểm % [{100 * low:+.1f}, {100 * high:+.1f}]")
	with (lib.RESULTS_DIR / "large_store.md").open("a", encoding="utf-8") as handle:
		handle.write("\n".join(lines) + "\n")
	print("\n".join(lines))


def report() -> None:
	rows = {q["id"]: q for q in json.loads(HARD.read_text(encoding="utf-8"))}
	by = {(r["retriever"], r["style"], r["id"]): r for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines())}
	ans = [i for i, q in rows.items() if q["answerable"]]
	una = [i for i, q in rows.items() if not q["answerable"]]
	_, chunks, _, _ = build()
	lines = [f"# Truy hồi trên kho lớn ({len(chunks)} đoạn) + reranker", "", "| Bộ truy hồi | Kiểu câu hỏi | hit@1 | hit@3 | hit@5 | MRR@5 | Giây truy hồi/câu |", "|---|---|---|---|---|---|---|"]
	for retriever in RETRIEVERS:
		for style in STYLES:
			ranks = [lib.gold_rank(by[(retriever, style, i)]["top5"], rows[i]["evidence"]) for i in ans if (retriever, style, i) in by]
			ranks = [r if r is not None and r <= 5 else None for r in ranks]
			if not ranks:
				continue
			hits = {k: sum(r is not None and r <= k for r in ranks) for k in (1, 3, 5)}
			secs = sum(by[(retriever, style, i)]["retrieve_s"] for i in ans if (retriever, style, i) in by) / len(ranks)
			lines.append(f"| {retriever} | {style} | {G.fmt_ci(hits[1], len(ranks))} | {G.fmt_ci(hits[3], len(ranks))} | {G.fmt_ci(hits[5], len(ranks))} | {sum(1 / r for r in ranks if r) / len(ranks):.2f} | {secs:.2f} |")
	lines += ["", "## Câu trả lời end-to-end (top-3)", "", "| Bộ truy hồi | Kiểu | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) |", "|---|---|---|---|"]
	flags = {}
	for retriever in ("dense", "rerank"):
		for style in ("orig", "para"):
			ok = [int(G.record_ok(by[(retriever, style, i)], rows[i])) for i in ans if (retriever, style, i) in by]
			flags[(retriever, style)] = ok
			refused = [int(G.is_refusal(by[(retriever, "orig", i)]["answer"])) for i in una if (retriever, "orig", i) in by] if style == "orig" else []
			lines.append(f"| {retriever} | {style} | {G.fmt_ci(sum(ok), len(ok))} | {G.fmt_ci(sum(refused), len(refused)) if refused else '-'} |")
	lines += ["", "## So sánh cặp rerank − dense (bootstrap ghép cặp 95%; ★ = không chứa 0)", "", "| Kiểu | Δ đúng end-to-end |", "|---|---|"]
	for style in ("orig", "para"):
		if len(flags.get(("dense", style), [])) == len(flags.get(("rerank", style), [])) > 0:
			mean, low, high = G.paired_bootstrap(flags[("rerank", style)], flags[("dense", style)])
			lines.append(f"| {style} | {100 * mean:+.1f} điểm % [{100 * low:+.1f}, {100 * high:+.1f}]{'' if low <= 0 <= high else ' ★'} |")
	(lib.RESULTS_DIR / "large_store.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	{"gen": gen, "run": run, "report": report, "recall": recall, "compare": compare}[sys.argv[1]]()
