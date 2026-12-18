# Đối chứng "RAG có và không có tài liệu" (bộ test giữ kín, model nemotron-e2b, cùng luật SYSTEM + few-shot của dự án).
# Ba nhánh trên CÙNG 140 câu hỏi:
#   closed-book — chỉ có câu hỏi, model không thấy tài liệu (LLM thuần, không RAG)
#   full-doc    — dán NGUYÊN tài liệu vào prompt, không truy hồi (tài liệu của bộ test chỉ ~280-340 từ nên là đối chứng "không cần truy hồi")
#   rag         — lấy lại kết quả đã đo ở generation_test.jsonl (nemotron-e2b/base+rules: chunk theo câu + bge-m3, top-3)
# Chạy:  python experiments/run_no_rag.py [--report]   (tiếp tục được nếu bị ngắt)
import json
import sys
import time

import lib
import ollama
import run_generation as G
from app.utils.language import language_name
from modelfiles.create_models import FEW_SHOT, PARAMETERS, SYSTEM_PROMPT

MODEL = "nemotron-3.5-bolt:e2b-q4_K_M"
ARMS = ("closed-book", "full-doc")
RESULTS = lib.RESULTS_DIR / "norag_test.jsonl"


def messages_for(arm: str, doc_text: str, question: str) -> list[dict]:
	if arm == "closed-book":
		return [
			{"role": "system", "content": "You are a helpful English study assistant."},
			{"role": "user", "content": f"{question}\nANSWER LANGUAGE: {language_name(question)}"},
		]
	messages = [{"role": "system", "content": SYSTEM_PROMPT}]
	for excerpt, shot_question, answer in FEW_SHOT:
		messages.append({"role": "user", "content": f"EXCERPTS:\n{excerpt}\n\nQUESTION: {shot_question}\nANSWER LANGUAGE: {language_name(shot_question)}"})
		messages.append({"role": "assistant", "content": answer})
	messages.append({"role": "user", "content": G.user_prompt([doc_text], question)})
	return messages


def run() -> None:
	docs, questions = lib.load_docs(lib.CORPUS_TEST_DIR), lib.load_qa(lib.QA_TEST_PATH)
	done = set()
	if RESULTS.exists():
		done = {(r["arm"], r["id"]) for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines())}
	client = ollama.Client(timeout=300)
	for arm in ARMS:
		for q in questions:
			if (arm, q["id"]) in done:
				continue
			options = {**PARAMETERS, "seed": 42} if arm == "full-doc" else {"temperature": 0.7, "seed": 42, "num_predict": 600}
			started = time.time()
			response = client.chat(model=MODEL, messages=messages_for(arm, docs[q["doc"]], q["question"]), options=options, think=False)
			record = {"arm": arm, "id": q["id"], "answer": response.message.content.strip(), "latency_s": round(time.time() - started, 1)}
			with RESULTS.open("a", encoding="utf-8") as handle:
				handle.write(json.dumps(record, ensure_ascii=False) + "\n")
			print(arm, q["id"], record["latency_s"], flush=True)


def report() -> None:
	questions = {q["id"]: q for q in lib.load_qa(lib.QA_TEST_PATH)}
	rows: dict[str, dict[str, dict]] = {}
	for r in map(json.loads, RESULTS.read_text(encoding="utf-8").splitlines()):
		rows.setdefault(r["arm"], {})[r["id"]] = r
	for r in map(json.loads, (lib.RESULTS_DIR / "generation_test.jsonl").read_text(encoding="utf-8").splitlines()):
		if r["variant"] == "nemotron-e2b/base+rules":
			rows.setdefault("rag", {})[r["id"]] = r
	answerable = [i for i, q in questions.items() if q["answerable"]]
	unanswerable = [i for i, q in questions.items() if not q["answerable"]]
	lines = [
		f"# Đối chứng RAG: có và không có tài liệu — bộ giữ kín, nemotron-e2b, {len(answerable)} câu có đáp án + {len(unanswerable)} câu ngoài tài liệu", "",
		"closed-book = chỉ câu hỏi, không tài liệu. full-doc = dán nguyên tài liệu (không truy hồi). rag = chunk theo câu + bge-m3 top-3. Trong ngoặc: % và khoảng tin cậy Wilson 95%.", "",
		"| Nhánh | Đúng (có đáp án) | Trả lời bừa khi ngoài tài liệu* | Từ chối đúng (ngoài tài liệu) | Số từ TB | Giây/câu |", "|---|---|---|---|---|---|",
	]
	flags = {}
	for arm in ("closed-book", "full-doc", "rag"):
		data = rows.get(arm, {})
		if len(data) < len(questions):
			continue
		correct = [int(G.record_ok(data[i], questions[i])) for i in answerable]
		refused = [int(G.is_refusal(data[i]["answer"])) for i in unanswerable]
		flags[arm] = {"correct": correct, "refused": refused}
		words = sum(len(r["answer"].split()) for r in data.values()) / len(data)
		secs = sum(r["latency_s"] for r in data.values()) / len(data)
		lines.append(
			f"| {arm} | {G.fmt_ci(sum(correct), len(correct))} | {len(refused) - sum(refused)}/{len(refused)} | {G.fmt_ci(sum(refused), len(refused))} | {words:.0f} | {secs:.1f} |"
		)
	lines += ["", "## So sánh cặp (A − B, bootstrap ghép cặp 95%; ★ = khoảng không chứa 0)", "", "| A so với B | Δ đúng (có đáp án) | Δ từ chối đúng (ngoài tài liệu) |", "|---|---|---|"]
	for a, b in (("rag", "closed-book"), ("full-doc", "closed-book"), ("rag", "full-doc")):
		if a in flags and b in flags:
			cells = []
			for metric in ("correct", "refused"):
				mean, low, high = G.paired_bootstrap(flags[a][metric], flags[b][metric])
				cells.append(f"{100 * mean:+.1f} điểm % [{100 * low:+.1f}, {100 * high:+.1f}]{'' if low <= 0 <= high else ' ★'}")
			lines.append(f"| {a} vs {b} | {cells[0]} | {cells[1]} |")
	lines += [
		"", "\\* Với câu ngoài tài liệu, trả lời bừa = không từ chối; closed-book có thể trả lời đúng theo kiến thức chung nhưng vẫn không bám tài liệu của người học.",
		"Đúng = có đáp án: không từ chối và khớp nhóm từ khóa (chỉ số cứng); ngoài tài liệu: từ chối theo mẫu REFUSAL_PATTERN.",
	]
	(lib.RESULTS_DIR / "norag_test.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	if "--report" not in sys.argv:
		run()
	report()
