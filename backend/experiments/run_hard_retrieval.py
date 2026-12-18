# Truy hồi KHÓ hơn mục 7.5: (1) gộp 12 tài liệu vào MỘT kho (2 tài liệu riêng + 10 tài liệu corpus_test), không cho biết câu hỏi thuộc tài liệu nào;
# (2) câu hỏi viết ở 3 kiểu: orig (bám từ ngữ tài liệu), para (diễn đạt lại bằng nemotron, cố tránh từ đặc trưng), cross (dịch sang ngôn ngữ còn lại).
# Đo recall của bm25 / dense bge-m3 / hybrid RRF, rồi sinh câu trả lời end-to-end (top-3) cho dense và hybrid trên câu orig và para.
# Chạy:  python experiments/run_hard_retrieval.py make | run | report
import json
import re
import sys
import time

import lib
import ollama
import run_generation as G
import run_private as P
from app.utils.chunking import chunk_document

HARD = lib.ROOT / "qa_hard.json"
RESULTS = lib.RESULTS_DIR / "hard_answers.jsonl"
STYLES = ("orig", "para", "cross")
RETRIEVERS = ("bm25", "dense", "hybrid")
ASK = {"para": "Rewrite this question so it keeps exactly the same meaning but avoids reusing its distinctive words; use synonyms and a different sentence structure. The rewritten question MUST be written in {same}. Output only the rewritten question.\n\nQuestion: {q}",
	"cross": "Translate this question into {lang}. Output only the translation.\n\nQuestion: {q}"}


def overlap(question: str, evidence: str) -> float:
	"""Tỉ lệ từ (>=4 ký tự) của câu hỏi có mặt trong câu căn cứ — càng thấp càng khó cho truy hồi theo từ khóa."""
	words = [w for w in re.findall(r"\w+", G.fold(question)) if len(w) >= 4]
	pool = set(re.findall(r"\w+", G.fold(evidence)))
	return sum(w in pool for w in words) / len(words) if words else 0.0


def make() -> None:
	client = ollama.Client(timeout=120)
	rows = []
	for q in lib.load_qa(P.QA):
		row = dict(q)
		if q["answerable"]:
			for style in ("para", "cross"):
				prompt = ASK[style].format(q=q["question"], same="Vietnamese" if q["lang"] == "vi" else "English", lang="English" if q["lang"] == "vi" else "Vietnamese")
				text = client.chat(model=P.MODEL, messages=[{"role": "user", "content": prompt}], options={"temperature": 0.3, "seed": 1}, think=False).message.content.strip()
				row[f"question_{style}"] = text.strip('"“” \n').splitlines()[0]
		rows.append(row)
		print(row["id"], row.get("question_para", ""), flush=True)
	HARD.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def build():
	docs = {**lib.load_docs(P.DIR), **lib.load_docs(lib.CORPUS_TEST_DIR)}
	chunks = [c for text in docs.values() for c in chunk_document(text, "sentence", 120, 1)]
	return docs, chunks, lib.embed(chunks), lib.BM25(chunks)


def ranking(name: str, question: str, chunks, vectors, bm25) -> list[int]:
	lexical = lib.rank_by(bm25.scores(question))
	dense = lib.rank_by(lib.cosine_scores(lib.embed([question])[0], vectors))
	return {"bm25": lexical, "dense": dense, "hybrid": lib.reciprocal_rank_fusion([lexical, dense])}[name]


def run() -> None:
	_, chunks, vectors, bm25 = build()
	rows = json.loads(HARD.read_text(encoding="utf-8"))
	done = set()
	if RESULTS.exists():
		done = {(r["retriever"], r["style"], r["id"]) for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines())}
	client = ollama.Client(timeout=600)
	for retriever in RETRIEVERS:
		for style in STYLES:
			for q in rows:
				if (retriever, style, q["id"]) in done or (style != "orig" and not q["answerable"]):
					continue
				question = q["question"] if style == "orig" else q[f"question_{style}"]
				top = [chunks[i] for i in ranking(retriever, question, chunks, vectors, bm25)[:5]]
				record = {"retriever": retriever, "style": style, "id": q["id"], "top5": top, "answer": None}
				# Sinh câu trả lời end-to-end chỉ cho dense/hybrid trên câu orig và para (cross cần chấm từ khóa khác ngôn ngữ nên bỏ).
				if retriever != "bm25" and style != "cross":
					started = time.time()
					response = client.chat(model=P.MODEL, messages=P.messages_for("rag3", top[:3], question), options={**P.PARAMETERS, "seed": 42, "num_ctx": 8192}, think=False)
					record.update(answer=response.message.content.strip(), latency_s=round(time.time() - started, 1))
				with RESULTS.open("a", encoding="utf-8") as handle:
					handle.write(json.dumps(record, ensure_ascii=False) + "\n")
				print(retriever, style, q["id"], flush=True)


def report() -> None:
	rows = {q["id"]: q for q in json.loads(HARD.read_text(encoding="utf-8"))}
	records = [json.loads(line) for line in RESULTS.read_text(encoding="utf-8").splitlines()]
	ans = [i for i, q in rows.items() if q["answerable"]]
	una = [i for i, q in rows.items() if not q["answerable"]]
	lines = [
		f"# Truy hồi khó: kho gộp 12 tài liệu, {len(ans)} câu có đáp án × 3 kiểu câu hỏi + {len(una)} câu ngoài tài liệu", "",
		"Độ trùng từ giữa câu hỏi và câu căn cứ (từ >= 4 ký tự): " + ", ".join(
			f"{style} {sum(overlap(rows[i]['question'] if style == 'orig' else rows[i]['question_' + style], rows[i]['evidence']) for i in ans) / len(ans):.2f}" for style in STYLES) + ".", "",
		"| Bộ truy hồi | Kiểu câu hỏi | hit@1 | hit@3 | hit@5 | MRR@5 |", "|---|---|---|---|---|---|",
	]
	by = {(r["retriever"], r["style"], r["id"]): r for r in records}
	for retriever in RETRIEVERS:
		for style in STYLES:
			ranks = [lib.gold_rank(by[(retriever, style, i)]["top5"], rows[i]["evidence"]) for i in ans if (retriever, style, i) in by]
			ranks = [r if r is not None and r <= 5 else None for r in ranks]
			hits = {k: sum(r is not None and r <= k for r in ranks) for k in (1, 3, 5)}
			mrr = sum(1 / r for r in ranks if r) / len(ranks)
			lines.append(f"| {retriever} | {style} | {G.fmt_ci(hits[1], len(ranks))} | {G.fmt_ci(hits[3], len(ranks))} | {G.fmt_ci(hits[5], len(ranks))} | {mrr:.2f} |")
	lines += ["", "## Câu trả lời end-to-end (top-3 của kho gộp; có đáp án: đúng; ngoài tài liệu: từ chối)", "", "| Bộ truy hồi | Kiểu | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) |", "|---|---|---|---|"]
	for retriever in ("dense", "hybrid"):
		for style in ("orig", "para"):
			ok = [int(G.record_ok(by[(retriever, style, i)], rows[i])) for i in ans if (retriever, style, i) in by]
			refused = [int(G.is_refusal(by[(retriever, "orig", i)]["answer"])) for i in una if (retriever, "orig", i) in by] if style == "orig" else []
			lines.append(f"| {retriever} | {style} | {G.fmt_ci(sum(ok), len(ok))} | {G.fmt_ci(sum(refused), len(refused)) if refused else '-'} |")
	(lib.RESULTS_DIR / "hard_retrieval.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	{"make": make, "run": run, "report": report}[sys.argv[1]]()
