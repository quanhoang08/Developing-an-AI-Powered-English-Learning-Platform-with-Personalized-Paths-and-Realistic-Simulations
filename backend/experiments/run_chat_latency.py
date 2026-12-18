# Độ trễ RAG chat QUA API THẬT (HTTP, pgvector, bge-m3, nemotron) có và không có rerank.
# Hai server cùng mã, cùng DB, khác cấu hình: :8000 (RAG_RERANK_ENABLED mặc định = true) và :8001 (RAG_RERANK_ENABLED=false, khởi động riêng).
# Tài liệu: sổ tay tiếng Việt 1360 từ của corpus_private đóng gói .docx (~12 đoạn, đủ >10 ứng viên để rerank chạy thật).
# Kịch bản: (1) tuần tự một người dùng, mỗi câu hỏi gửi cho cả hai cấu hình xen kẽ thứ tự; (2) 3 người cùng lúc.
# Chạy trong container:  python experiments/run_chat_latency.py run | report
import asyncio
import io
import json
import random
import statistics
import sys
import time
import uuid

import httpx
import lib
import run_generation as G
from docx import Document as DocxDocument

SERVERS = {"rerank": "http://localhost:8000", "vector": "http://localhost:8001"}
RESULTS = lib.RESULTS_DIR / "chat_latency.jsonl"
DOC = lib.ROOT / "corpus_private" / "vi_sotay_hoamai.txt"
ROUNDS = 3


def docx_bytes(text: str) -> bytes:
	document = DocxDocument()
	for paragraph in text.split("\n\n"):
		document.add_paragraph(paragraph)
	buffer = io.BytesIO()
	document.save(buffer)
	return buffer.getvalue()


async def setup(client: httpx.AsyncClient, base: str) -> tuple[dict, str]:
	email = f"lat_{uuid.uuid4().hex[:10]}@example.com"
	await client.post(f"{base}/api/auth/register", json={"email": email, "password": "StrongPass123", "target_level": "b1"})
	token = (await client.post(f"{base}/api/auth/login", json={"email": email, "password": "StrongPass123"})).json()["access_token"]
	headers = {"Authorization": f"Bearer {token}"}
	uploaded = await client.post(f"{base}/api/documents", headers=headers, files={"file": ("sotay.docx", docx_bytes(DOC.read_text(encoding="utf-8")), "application/octet-stream")})
	assert uploaded.json()["status"] == "ready", uploaded.text
	return headers, uploaded.json()["id"]


async def ask(client, base, headers, doc_id, question) -> tuple[float, dict]:
	started = time.time()
	response = await client.post(f"{base}/api/documents/{doc_id}/chat", headers=headers, json={"message": question["question"], "provider": "ollama"})
	seconds = time.time() - started
	response.raise_for_status()
	return seconds, response.json()["assistant_message"]


def judged(answer: dict, question: dict) -> bool:
	return G.record_ok({"answer": answer["content"]}, question)


async def run() -> None:
	questions = [q for q in lib.load_qa(lib.ROOT / "qa_private.json") if q["doc"] == DOC.name]
	answerable = [q for q in questions if q["answerable"]]
	random.Random(5).shuffle(answerable)
	sample = answerable[:16] + [q for q in questions if not q["answerable"]][:4]
	random.Random(6).shuffle(sample)
	rows = []
	async with httpx.AsyncClient(timeout=600) as client:
		ctx = {name: await setup(client, base) for name, base in SERVERS.items()}
		for name, base in SERVERS.items():  # khởi động nóng: nạp bge-m3 + nemotron, không tính vào số đo
			await ask(client, base, *ctx[name], sample[0])
		for index, q in enumerate(sample):  # kịch bản 1: tuần tự, xen kẽ thứ tự hai cấu hình
			for name in (["rerank", "vector"] if index % 2 == 0 else ["vector", "rerank"]):
				seconds, answer = await ask(client, SERVERS[name], *ctx[name], q)
				rows.append({"config": name, "scenario": "single", "qid": q["id"], "seconds": round(seconds, 2), "correct": int(judged(answer, q)), "answerable": q["answerable"], "n_sources": len(answer["sources"])})
				print("single", name, q["id"], round(seconds, 1), flush=True)
		for round_index in range(ROUNDS):  # kịch bản 2: 3 người cùng lúc
			batch = random.Random(round_index).sample(sample, 3)
			for name in (["rerank", "vector"] if round_index % 2 == 0 else ["vector", "rerank"]):
				started = time.time()
				results = await asyncio.gather(*[ask(client, SERVERS[name], *ctx[name], q) for q in batch])
				for q, (seconds, answer) in zip(batch, results):
					rows.append({"config": name, "scenario": "concurrent3", "qid": q["id"], "seconds": round(seconds, 2), "correct": int(judged(answer, q)), "answerable": q["answerable"], "n_sources": len(answer["sources"]), "round": round_index})
				print("concurrent3", name, round_index, round(time.time() - started, 1), flush=True)
	RESULTS.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def report() -> None:
	rows = [json.loads(line) for line in RESULTS.read_text(encoding="utf-8").splitlines()]
	lines = ["# Độ trễ RAG chat qua API thật: có và không có rerank (10 ứng viên, giữ 3 đoạn)", "",
		"| Kịch bản | Cấu hình | Số lượt | Giây TB | Trung vị | p90 | Lớn nhất | Đúng (có đáp án) | Từ chối đúng (ngoài tài liệu) | Số nguồn TB |", "|---|---|---|---|---|---|---|---|---|---|"]
	for scenario in ("single", "concurrent3"):
		for name in ("vector", "rerank"):
			rs = [r for r in rows if r["scenario"] == scenario and r["config"] == name]
			secs = sorted(r["seconds"] for r in rs)
			ans = [r for r in rs if r["answerable"]]
			una = [r for r in rs if not r["answerable"]]
			lines.append(f"| {scenario} | {name} | {len(rs)} | {statistics.mean(secs):.1f} | {statistics.median(secs):.1f} | {secs[int(0.9 * len(secs))]:.1f} | {secs[-1]:.1f} | "
				f"{G.fmt_ci(sum(r['correct'] for r in ans), len(ans)) if ans else '-'} | {G.fmt_ci(sum(r['correct'] for r in una), len(una)) if una else '-'} | {statistics.mean(r['n_sources'] for r in rs):.1f} |")
	single = {(r["config"], r["qid"]): r["seconds"] for r in rows if r["scenario"] == "single"}
	diffs = [single[("rerank", qid)] - single[("vector", qid)] for qid in {q for _, q in single}]
	rng = random.Random(0)
	means = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(4000))
	lines += ["", f"Chênh lệch theo cặp (rerank − vector), tuần tự, n = {len(diffs)} câu hỏi: {statistics.mean(diffs):+.1f} s, khoảng tin cậy bootstrap 95% [{means[100]:+.1f}, {means[3899]:+.1f}]."]
	(lib.RESULTS_DIR / "chat_latency.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	asyncio.run(run()) if sys.argv[1] == "run" else report()
