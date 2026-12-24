# Đo hướng 1: cá nhân hóa TỪ TÀI LIỆU NGƯỜI DÙNG (adaptive_service.generate_quiz(..., document_id=...)) so với đề thích ứng thường (không tài liệu).
# Cùng 6 hồ sơ lỗi của run_personalization.py; mỗi hồ sơ một user thật trong DB với 6 dòng user_errors; 3 tài liệu tiếng Anh được ingest như app
# (chunk_document + embedding bge-m3 -> document_chunks). Mỗi (hồ sơ, lần) chạy xen kẽ: adaptive (không tài liệu) và doc:<tên tài liệu>.
# Chỉ số (không dùng giám khảo LLM, vì giám khảo llama3.1:8b đã thấy không đáng tin ở 7.8):
#   - bám tài liệu: câu có source_sentence nằm nguyên văn trong tài liệu (đề thường: đề bài có chuỗi >= 6 từ liền nhau của tài liệu);
#   - bám lỗi (từ khóa): câu hỏi chứa đủ từ khóa của một lỗi từ vựng/chính tả (run_personalization.lexical_hit, 11/36 lỗi có từ khóa);
#   - khả thi: tài liệu có chứa từ khóa của lỗi không (trần của cách chọn đoạn theo từ khóa);
#   - số câu mỗi đề, giây mỗi đề.
# Chạy:  python experiments/run_doc_personalization.py run | report
import asyncio
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone

import lib
from sqlalchemy import delete

from app.core.config import get_settings
from app.database import get_session_factory
from app.models.adaptive import UserError
from app.models.notebook import Document, DocumentChunk
from app.models.user import User
from app.services import adaptive_service as A
from app.services import llm_service as L
from app.services import rag_service
from app.utils.chunking import chunk_document
from run_personalization import LEX, PROFILES, lexical_hit

OUT = lib.RESULTS_DIR / "doc_personalization.jsonl"
DOCS = {
	"northgate": lib.ROOT / "corpus_private" / "en_handbook_northgate.txt",
	"en15": lib.ROOT / "corpus_distractor" / "en_15.txt",
	"en39": lib.ROOT / "corpus_distractor" / "en_39.txt",
}
REPS, N_Q = 3, 6


async def setup(db, profile: str) -> tuple:
	"""User + 6 lỗi của hồ sơ + 3 tài liệu đã ingest. Trả (user_id, {tên: document_id})."""
	user = User(email=f"docsim_{profile.lower()}@example.com", password_hash="x")
	db.add(user)
	await db.flush()
	now = datetime.now(timezone.utc)
	for i, source in enumerate(PROFILES[profile]):
		db.add(UserError(user_id=user.id, error_type=source["error_type"], detail=source["detail"], created_at=now - timedelta(days=i)))
	settings, ids = get_settings(), {}
	for name, path in DOCS.items():
		document = Document(user_id=user.id, title=name, source_type="docx", file_path=f"{name}.docx", status="ready")
		db.add(document)
		await db.flush()
		chunks = chunk_document(path.read_text(encoding="utf-8"), settings.chunk_strategy, settings.chunk_max_words, settings.chunk_overlap_sentences)
		embeddings = await asyncio.gather(*(L.embed_text(chunk, is_query=False) for chunk in chunks))
		for index, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
			db.add(DocumentChunk(document_id=document.id, chunk_index=index, content=chunk, token_count=len(chunk.split()), **{rag_service.embedding_field(): embedding}))
		ids[name] = document.id
	await db.commit()
	return user.id, ids


async def run() -> None:
	done = {(r["profile"], r["doc"], r["arm"], r["rep"]) for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())} if OUT.exists() else set()
	for profile in PROFILES:
		async with get_session_factory()() as db:
			uid = None
			try:
				uid, ids = await setup(db, profile)
				for rep in range(REPS):
					for doc in DOCS:
						for arm in ("adaptive", "doc"):
							if (profile, doc, arm, rep) in done or (arm == "adaptive" and doc != "northgate"):  # đối chứng không phụ thuộc tài liệu: chạy một lần
								continue
							started, error = time.time(), None
							try:
								quiz = await A.generate_quiz(db, uid, None, N_Q, ids[doc] if arm == "doc" else None)
								questions = quiz.questions
							except (L.AIServiceError, ValueError) as exc:
								if "connect to Ollama" in str(exc):
									raise  # Ollama chết giữa chừng: dừng, chạy lại sẽ tiếp tục
								questions, error = [], str(exc)
							record = {"profile": profile, "doc": doc, "arm": arm, "rep": rep, "seconds": round(time.time() - started, 1), "questions": questions, "error": error}
							with OUT.open("a", encoding="utf-8") as handle:
								handle.write(json.dumps(record, ensure_ascii=False) + "\n")
							print(profile, doc, arm, rep, len(questions), record["seconds"], flush=True)
			finally:
				await db.rollback()
				if uid:
					await db.execute(delete(User).where(User.id == uid))
					await db.commit()


def squash(text: str) -> str:
	return " ".join(re.sub(r"[^a-z0-9' ]", " ", str(text).lower()).split())


def shares_six_words(text: str, doc: str) -> bool:
	words = squash(text).split()
	return any(" ".join(words[i : i + 6]) in doc for i in range(max(len(words) - 5, 0)))


def blank_hit(profile: str, question: dict) -> bool:
	"""Đáp án đúng của câu là từ đúng (có ở câu đúng, không có ở câu sai) của một lỗi trong hồ sơ, và từ sai của lỗi đó có trong lựa chọn."""
	words = lambda text: set(re.findall(r"[a-z']+", str(text or "").lower()))
	answer = str(question["options"][question["correct_option_index"]]).lower()
	options = {str(o).lower() for o in question["options"]}
	for error in PROFILES[profile]:
		original, corrected = words(error["detail"].get("original_text")), words(error["detail"].get("corrected_text"))
		if answer in corrected - original and (original - corrected) & options:
			return True
	return False


def report() -> None:
	rows = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()]
	docs = {name: squash(path.read_text(encoding="utf-8")) for name, path in DOCS.items()}
	lines = [f"# Đề cá nhân hóa từ tài liệu người dùng ({len(rows)} đề, 6 hồ sơ x {REPS} lần x {len(DOCS)} tài liệu x 2 nhánh)", "",
		"| Nhánh | Số đề | Câu mỗi đề | Đề lỗi | Câu bám tài liệu | Câu chứa từ khóa lỗi từ vựng | Câu dựng theo từ khóa | Ô trống/đáp án = từ đúng của một lỗi | Giây mỗi đề |", "|---|---|---|---|---|---|---|---|---|"]
	for arm in ("adaptive", "doc"):
		group = [r for r in rows if r["arm"] == arm]
		questions = [(r, q) for r in group for q in r["questions"]]
		grounded = sum(bool(q.get("source_sentence")) and squash(q["source_sentence"]) in docs[r["doc"]] if arm == "doc" else any(shares_six_words(q["question_text"], text) for text in docs.values()) for r, q in questions)
		lexical = sum(lexical_hit(r["profile"], None, q) for r, q in questions if LEX.get(r["profile"]))
		lexical_total = sum(1 for r, _ in questions if LEX.get(r["profile"]))
		seconds = [r["seconds"] for r in group if not r["error"]]
		cloze = sum(q.get("explanation", "").startswith("The document says") for _, q in questions)  # câu dựng bằng _keyword_cloze (không LLM)
		lines.append(f"| {arm} | {len(group)} | {sum(len(r['questions']) for r in group) / len(group):.2f} | {sum(bool(r['error']) for r in group)} | "
			f"{grounded}/{len(questions)} ({grounded / max(len(questions), 1):.0%}) | {lexical}/{lexical_total} ({lexical / max(lexical_total, 1):.0%}) | {cloze}/{len(questions)} | "
			f"{sum(blank_hit(r['profile'], q) for r, q in questions)}/{len(questions)} | {sum(seconds) / max(len(seconds), 1):.1f} |")
	lines += ["", "Khả thi (trần của cách chọn đoạn theo từ khóa): tỉ lệ lỗi có từ khóa khác biệt giữa câu sai/đúng mà tài liệu chứa ít nhất một từ khóa đó:", ""]
	for name, doc in docs.items():
		keyed = [(p, e, A._error_keywords(e["detail"])) for p, errors in PROFILES.items() for e in errors]
		keyed = [k for k in keyed if k[2]]
		present = sum(any(re.search(rf"\b{re.escape(w)}\b", doc) for w in k[2]) for k in keyed)
		lines.append(f"- {name}: {present}/{len(keyed)} lỗi có từ khóa xuất hiện trong tài liệu")
	lines += ["", "Mẫu câu hỏi từ tài liệu (để kiểm tay):", ""]
	for r in [r for r in rows if r["arm"] == "doc" and r["rep"] == 0][:8]:
		for q in r["questions"][:2]:
			lines.append(f"- [{r['profile']} / {r['doc']}] {q['question_text']!r} options={q['options']} đúng={q['correct_option_index']} (câu gốc: {q.get('source_sentence')!r})")
	(lib.RESULTS_DIR / "doc_personalization.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	{"run": lambda: asyncio.run(run()), "report": report}[sys.argv[1]]()
