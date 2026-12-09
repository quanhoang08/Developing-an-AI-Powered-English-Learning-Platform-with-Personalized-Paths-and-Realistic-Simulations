# Business logic Speaking turn-based (feature-speaking.md mục 1): STT + LLM (nhánh A) chạy song
# song với Pronunciation Assessment (nhánh B), gộp thành 1 dòng conversation_turns.
import asyncio
import logging
import random
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.models.listening import Persona
from app.models.speaking import (
	ConversationSession,
	ConversationTurn,
	PhrasebookEntry,
	Scenario,
	SlangPhrase,
)
from app.models.adaptive import UserError
from app.services import llm_service, speech_service
from app.services.adaptive_service import record_error
from app.services.gamification_service import award_activity

logger = logging.getLogger(__name__)

SESSION_IDLE_MINUTES = 30
_ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm", ".ogg"}
# Một lượt nói dài vài phút chỉ vài MB; chặn file lớn bất thường trước khi ghi đĩa/gửi STT.
MAX_AUDIO_BYTES = 25 * 1024 * 1024


async def read_audio_capped(audio: UploadFile) -> bytes:
	"""Đọc file audio upload, ném audio_too_large nếu vượt MAX_AUDIO_BYTES, empty_audio nếu rỗng.
	Dùng chung cho speaking, IELTS và pronunciation (đọc tối đa MAX+1 byte để biết có vượt không)."""
	content = await audio.read(MAX_AUDIO_BYTES + 1)
	if len(content) > MAX_AUDIO_BYTES:
		raise ValueError("audio_too_large")
	if not content:
		raise ValueError("empty_audio")
	return content
_MAX_ADVICE_WORDS = 5
_MEMORY_ERRORS = 5
_NON_SPEECH_ERROR_TYPES = ("listening_comprehension", "reading_comprehension", "pronunciation")
_MAX_LITERAL_TRANSLATION = 3
_POOL_SIZE = 20

# Từ khoá trong tên kịch bản -> tag "scn:<khoá>" của slang_phrases.topic_tags (seed_scenario_phrases.py). Kịch bản không khớp: không có pool.
SCENARIO_TAGS = {"restaurant": "restaurant", "interview": "interview", "classmate": "classmate", "return": "return", "coffee": "coffee"}


async def _scenario_phrase_pool(db: AsyncSession, scenario: Scenario, turns: list[ConversationTurn]) -> list[dict]:
	"""Vài cụm của kịch bản (ngẫu nhiên, bỏ các cụm đã gợi ý trong phiên) để LLM chọn gợi ý thay vì tự nghĩ ra cụm cố định."""
	title = (scenario.title or "").lower()
	tag = next((tag for keyword, tag in SCENARIO_TAGS.items() if keyword in title), None)
	if tag is None:
		return []
	rows = (await db.execute(select(SlangPhrase).where(SlangPhrase.topic_tags.any(f"scn:{tag}")))).scalars().all()
	used = {str(item.get("phrase", "")).lower() for turn in turns for item in (turn.suggested_phrases or []) if isinstance(item, dict)}
	fresh = [row for row in rows if row.phrase_text.lower() not in used] or rows  # hết cụm mới thì quay vòng
	return [{"phrase": row.phrase_text, "meaning": row.meaning} for row in random.sample(fresh, min(_POOL_SIZE, len(fresh)))]


def _audio_dir() -> Path:
	# Thư mục lưu audio lượt nói/phản hồi (STORAGE_AUDIO_DIR, tính từ thư mục backend); tự tạo nếu chưa có.
	settings = get_settings()
	root = Path(__file__).resolve().parents[2] / settings.storage_audio_dir
	root.mkdir(parents=True, exist_ok=True)
	return root


def _clamp_score(value) -> float | None:
	# LLM trả thiếu/sai kiểu -> NULL thay vì áng chừng (mục 3.3).
	try:
		return float(min(100, max(0, int(value))))
	except (TypeError, ValueError):
		return None


# Liệt kê kịch bản hội thoại (theo tên A-Z), lọc tuỳ chọn theo formality_level.
async def list_scenarios(db: AsyncSession, formality_level: str | None) -> list[Scenario]:
	query = select(Scenario).order_by(Scenario.title.asc())
	if formality_level:
		query = query.where(Scenario.formality_level == formality_level)
	return list((await db.execute(query)).scalars().all())


async def create_session(
	db: AsyncSession, user_id: uuid.UUID, scenario_id: uuid.UUID, persona_id: uuid.UUID | None
) -> ConversationSession:
	# Mở phiên hội thoại mới theo kịch bản (và giọng persona tuỳ chọn); kịch bản/persona không tồn tại -> ValueError.
	scenario = await db.get(Scenario, scenario_id)
	if scenario is None:
		raise ValueError("scenario_not_found")
	# persona_id lạ sẽ vi phạm FK ở commit -> 500; kiểm trước để trả 404 persona_not_found.
	if persona_id is not None and await db.get(Persona, persona_id) is None:
		raise ValueError("persona_not_found")
	session = ConversationSession(user_id=user_id, scenario_id=scenario_id, persona_id=persona_id)
	db.add(session)
	await db.commit()
	await db.refresh(session)
	return session


async def get_owned_session(
	db: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID
) -> ConversationSession:
	# Lấy phiên của đúng user; phiên của người khác cũng báo session_not_found để không lộ sự tồn tại.
	session = await db.scalar(
		select(ConversationSession).where(
			ConversationSession.id == session_id, ConversationSession.user_id == user_id
		)
	)
	if session is None:
		raise ValueError("session_not_found")
	return session


async def list_turns(db: AsyncSession, session_id: uuid.UUID) -> list[ConversationTurn]:
	# Các lượt của một phiên theo thứ tự nói (turn_index tăng dần).
	result = await db.execute(
		select(ConversationTurn)
		.where(ConversationTurn.conversation_session_id == session_id)
		.order_by(ConversationTurn.turn_index.asc())
	)
	return list(result.scalars().all())


def _build_pronunciation_advice(result: speech_service.PronunciationResult) -> str:
	# Lời khuyên ngắn từ kết quả chấm: liệt kê các từ yếu nhất, hoặc khen nếu không có từ yếu.
	if not result.weak_words:
		return "Your pronunciation was clear. Keep it up!"
	words = ", ".join(result.weak_words[:_MAX_ADVICE_WORDS])
	return f"Practise these words again: {words}."


async def _assess_pronunciation(audio_path: str) -> speech_service.PronunciationResult | None:
	# Nhánh B: lỗi/timeout -> None + cờ lỗi, KHÔNG chặn lượt hội thoại (mục 1.4).
	try:
		return await run_in_threadpool(speech_service.assess_pronunciation, audio_path)
	except speech_service.SpeechServiceError as error:
		logger.warning("pronunciation assessment failed: %s", error)
		return None


async def _recent_error_notes(db: AsyncSession, user_id: uuid.UUID) -> list[str]:
	# Bộ nhớ hội thoại: vài lỗi gần nhất có câu gốc/bản sửa để AI cho học viên dùng lại.
	errors = await db.scalars(
		select(UserError)
		.where(
			UserError.user_id == user_id,
			UserError.detail["original_text"].astext.is_not(None),
			# Lỗi nghe/đọc hiểu lưu đáp án trắc nghiệm đã chọn, không phải câu người học tự nói/viết.
			UserError.error_type.not_in(_NON_SPEECH_ERROR_TYPES),
		)
		.order_by(UserError.created_at.desc())
		.limit(_MEMORY_ERRORS * 6)
	)
	notes = []
	for error in errors:
		detail = error.detail
		if len(notes) == _MEMORY_ERRORS:
			break
		original = str(detail["original_text"])
		if len(original.split()) < 2 or original == "(no answer)":
			continue  # một từ (vd. "hired" -> "hire" từ TOEIC Part 5) hoặc câu bỏ trống: không đủ ngữ cảnh để hỏi lại
		note = f"{error.error_type}: \"{detail['original_text']}\""
		if detail.get("corrected_text"):
			note += f" -> \"{detail['corrected_text']}\""
		notes.append(note)
	return notes


async def _transcribe_and_reply(
	audio_path: str,
	scenario: Scenario,
	history: list[dict],
	provider: str | None,
	past_errors: list[str],
	persona: str | None = None,
	phrase_pool: list[dict] | None = None,
) -> tuple[str, str, dict]:
	# Nhánh A: STT (Azure -> Gemini dự phòng) -> LLM. Cả 2 STT lỗi -> stt_service_unavailable,
	# rỗng -> empty_transcription.
	try:
		raw_text, stt_provider = await run_in_threadpool(
			speech_service.transcribe_with_fallback, audio_path
		)
	except speech_service.SpeechServiceError as error:
		raise ValueError("stt_service_unavailable") from error
	text = raw_text.strip()
	if not text:
		raise ValueError("empty_transcription")
	scenario_payload = {
		"title": scenario.title,
		"description": scenario.description,
		"goal": scenario.goal,
		"formality_level": scenario.formality_level,
	}
	# Bộ nhớ lỗi chỉ chen vào khi hợp lý: không thì cả prompt chính lẫn câu hỏi chèn thêm đều bỏ qua lỗi cũ.
	use_memory = _memory_question_allowed(history, text)
	reply = await _generate_clean_reply(scenario_payload, history, text, provider, past_errors, persona, use_memory)
	if phrase_pool:
		reply["suggested_phrases"] = await _pick_library_phrases(reply["response_text"], phrase_pool)
	return text, stt_provider, reply


async def _pick_library_phrases(partner_reply: str, pool: list[dict]) -> list[dict]:
	"""Gợi ý = cụm thật của thư viện kịch bản, chọn theo lời AI vừa nói. LLM chọn lỗi/rỗng thì lấy 3 cụm đầu của pool (đã xáo ngẫu nhiên)."""
	try:
		numbers = await llm_service.pick_phrase_numbers(partner_reply, pool)
	except llm_service.AIServiceError as error:
		logger.warning("phrase pick skipped: %s", error)
		numbers = []
	chosen = [pool[number - 1] for number in numbers] or pool[:3]
	return [{"phrase": item["phrase"], "meaning": item["meaning"], "source_note": "library"} for item in chosen]


_MIN_REPLY_WORDS = 4


async def _generate_clean_reply(
	scenario_payload: dict,
	history: list[dict],
	text: str,
	provider: str | None,
	past_errors: list[str],
	persona: str | None,
	use_memory: bool,
) -> dict:
	"""Sinh phản hồi rồi lọc (bỏ câu hỏi đảo vai, bỏ tên model). Nếu bộ lọc làm phản hồi còn dưới 4 từ (đo thật: chỉ còn "Sure!" khi
	model chỉ có lời mở đầu và một câu hỏi đảo vai) thì sinh lại đúng một lần; lần hai vẫn ngắn thì giữ nguyên."""
	reply: dict = {}
	wants_told = bool(_ASKING_TO_BE_TOLD.search(text))
	attempts = 3 if wants_told or _chosen_item(text) else 2
	for attempt in range(attempts):
		reply = await llm_service.generate_conversation_turn(
			scenario_payload, history, text, provider, past_errors if use_memory else [], persona
		)
		if use_memory:
			await _add_practice_question(reply, scenario_payload["description"], text, past_errors)
		_drop_role_reversal(reply)
		_drop_self_reference(reply)
		item = _chosen_item(text)
		if item and item.split()[-1] not in reply["response_text"].lower():
			if attempt < attempts - 1:
				continue  # khách vừa chọn món mà AI không nhắc lại: sinh lại
			reply["response_text"] = f"{item.capitalize()}, got it. {reply['response_text']}"  # hết lượt (model 7B bướng): tự xác nhận món
		if wants_told:
			_drop_ask_back(reply)
			if len(reply["response_text"].split()) >= _MIN_TOLD_WORDS and not reply["response_text"].rstrip().endswith("?"):
				break
		elif len(reply["response_text"].split()) >= _MIN_REPLY_WORDS:
			break
	return reply


# Khách chọn món ("a matcha latte", "I'll take the iced tea"): AI phải nhắc lại món để xác nhận đơn (đo thật: 0/3, chỉ nói "Great choice!").
_CHOOSES_ITEM = re.compile(
	r"\b(?:i(?:'d| would| will|'ll) (?:like|take|have|get|order)|how about|maybe|let me have|can i have)\s+(?:a|an|the|some|one)\s+"
	r"([a-z]+(?:\s+(?!(?:and|or|with|please|for)\b)[a-z]+)?)",
	re.IGNORECASE,
)
_NOT_A_CHOICE = re.compile(r"\b(suggest|recommend|could you|can you|what do you)\b", re.IGNORECASE)


def _chosen_item(text: str) -> str | None:
	"""Cụm món người học vừa chọn, chữ thường ("matcha latte"); None nếu không phải lúc chọn món."""
	match = _CHOOSES_ITEM.search(text)
	if not match or _NOT_A_CHOICE.search(text):
		return None
	return match.group(1).lower()


# Người học nhờ AI kể/giải thích ("Can you tell me?", "Don't ask me"): phải trả lời bằng nội dung, không hỏi ngược.
# Đo trên phiên thật (classmate): 0/4 mẫu đạt dù prompt đã có luật, model 7B vẫn kết bằng câu hỏi.
_ASKING_TO_BE_TOLD = re.compile(
	r"\b(tell me|can you tell|could you tell|explain|don'?t ask me|i want to hear from you|let'?s talk now)\b", re.IGNORECASE
)
_MIN_TOLD_WORDS = 10


def _drop_ask_back(reply: dict) -> None:
	"""Bỏ câu hỏi cuối khi người học nhờ kể. Chỉ bỏ khi phần còn lại đủ dài để là một câu trả lời thật."""
	sentences = re.split(r"(?<=[.!?])\s+", reply["response_text"].strip())
	if len(sentences) > 1 and sentences[-1].endswith("?") and len(" ".join(sentences[:-1]).split()) >= _MIN_TOLD_WORDS:
		reply["response_text"] = " ".join(sentences[:-1])


# Tên model/công ty phía sau AI ("Nice to meet you. I'm Qwen."): người học không nên thấy khi AI đang đóng vai bạn học/nhân viên.
_MODEL_NAME = re.compile(r"\b(Qwen|Llama|ChatGPT|GPT-?\d*|OpenAI|Alibaba|Gemini|Claude|Anthropic|Mistral|Gemma)\b", re.IGNORECASE)


def _drop_self_reference(reply: dict) -> None:
	"""Bỏ câu có nhắc tên model/công ty (đo 2 lần "I'm Qwen" ở phiên bạn học mới). Chỉ bỏ khi còn câu khác, để phản hồi không bao giờ rỗng."""
	sentences = re.split(r"(?<=[.!?])\s+", reply["response_text"].strip())
	kept = [sentence for sentence in sentences if not _MODEL_NAME.search(sentence)]
	if kept and len(kept) < len(sentences):
		reply["response_text"] = " ".join(kept)


# AI đang phục vụ/trả lời mà hỏi ngược người học nên chọn hay gợi ý gì cho CHÍNH NÓ.
_ROLE_REVERSAL = re.compile(
	r"\bshould I\b|\bwhat (do|would) you (suggest|recommend)\b|\b(can|could) you (suggest|recommend)\b"
	r"|\bany (suggestions|recommendations) for me\b|\bdo you think I (should|could)\b",
	re.IGNORECASE,
)


def _drop_role_reversal(reply: dict) -> None:
	"""Bỏ câu hỏi cuối kiểu "Which drink do you think I should have?" (đo 2/8 lượt nhờ gợi ý ở Ordering coffee, dù prompt đã cấm).

	Chỉ bỏ khi còn câu khác, để phản hồi không bao giờ rỗng.
	"""
	sentences = re.split(r"(?<=[.!?])\s+", reply["response_text"].strip())
	if len(sentences) > 1 and sentences[-1].endswith("?") and _ROLE_REVERSAL.search(sentences[-1]):
		reply["response_text"] = " ".join(sentences[:-1])


# Người học đang hỏi hoặc nhờ giúp: AI phải trả lời họ, không được đổi chủ đề để "ôn lỗi cũ".
_ASKING_FOR_HELP = re.compile(
	r"\?|\b(suggest|recommend|could you|can you|would you|what do you|how about|help me|tell me|your opinion)\b", re.IGNORECASE
)


def _memory_question_allowed(history: list[dict], learner_text: str) -> bool:
	"""Bộ nhớ lỗi chỉ chen vào 1 lượt trong 3 và không bao giờ khi người học đang hỏi/nhờ.

	Đo trên phiên thật: một lỗi cũ ("beside" -> "besides, it's raining") khiến AI hỏi về thời tiết ở MỌI lượt, kể cả khi người học
	nhờ gợi ý đồ uống và AI hỏi ngược lại thay vì gợi ý.
	"""
	if _ASKING_FOR_HELP.search(learner_text):
		return False
	return (len(history) // 2) % 3 == 2  # history = [learner, partner] * số lượt đã xong


async def _add_practice_question(reply: dict, scenario_description: str, learner_text: str, past_errors: list[str]) -> None:
	"""Bộ nhớ hội thoại (backlog 1.1): thay câu hỏi cuối của AI bằng câu hỏi khiến người học dùng lại đúng dạng từng sai.
	Chỉ dùng lỗi có bản sửa; lỗi LLM hay không có câu hỏi hợp lý thì giữ nguyên phản hồi gốc."""
	notes = [note for note in past_errors if "->" in note]
	if not notes:
		return
	try:
		question = await llm_service.generate_practice_question(scenario_description, learner_text, notes)
	except llm_service.AIServiceError as error:
		logger.warning("practice question skipped: %s", error)
		return
	if not question:
		return
	sentences = re.split(r"(?<=[.!?])\s+", reply["response_text"].strip())
	if len(sentences) > 1 and sentences[-1].endswith("?"):
		sentences = sentences[:-1]  # bỏ câu hỏi cuối của AI để không hỏi hai câu liền nhau
	reply["response_text"] = " ".join([*sentences, question])


async def _synthesize_reply(text: str, persona_id: uuid.UUID | None, db: AsyncSession) -> str | None:
	# TTS phản hồi: lỗi không chặn lượt (audio là phần bổ trợ, text vẫn trả cho client).
	voice = None
	if persona_id is not None:
		persona = await db.get(Persona, persona_id)
		if persona is not None and persona.is_active and persona.provider == "azure":
			voice = persona.voice_id
	try:
		audio = await run_in_threadpool(speech_service.synthesize_azure_speech, text, voice)
	except speech_service.SpeechServiceError as error:
		logger.warning("reply TTS failed: %s", error)
		return None
	dest = _audio_dir() / f"reply_{uuid.uuid4()}.wav"
	dest.write_bytes(audio)
	return str(dest)


async def submit_turn(
	db: AsyncSession,
	user_id: uuid.UUID,
	session_id: uuid.UUID,
	audio: UploadFile,
	provider: str | None = None,
	duration_seconds: int | None = None,
	persona: str | None = None,
) -> ConversationTurn:
	# Xử lý một lượt nói: kiểm phiên (còn hoạt động, chưa quá 30 phút nghỉ) -> kiểm/ghi audio (đuôi hợp lệ, <= MAX_AUDIO_BYTES)
	# -> chạy song song [STT + LLM trả lời] và [chấm phát âm] -> TTS câu trả lời -> lưu lượt, ghi lỗi để ôn tập, cộng XP.
	# Lỗi nghiệp vụ ném ValueError(mã) để router đổi thành HTTP status; lượt lỗi không được lưu.
	started = time.perf_counter()
	session = await get_owned_session(db, user_id, session_id)
	if session.status != "in_progress":
		raise ValueError("session_not_active")

	turns = await list_turns(db, session.id)
	last_activity = turns[-1].created_at if turns else session.started_at
	now = datetime.now(timezone.utc)
	if last_activity is not None:
		if last_activity.tzinfo is None:
			last_activity = last_activity.replace(tzinfo=timezone.utc)
		if now - last_activity > timedelta(minutes=SESSION_IDLE_MINUTES):
			session.status = "expired"
			await db.commit()
			raise ValueError("session_expired")

	extension = Path(audio.filename or "").suffix.lower()
	if extension not in _ALLOWED_AUDIO_EXTENSIONS:
		raise ValueError("unsupported_audio_type")
	content = await read_audio_capped(audio)
	audio_path = _audio_dir() / f"turn_{uuid.uuid4()}{extension}"
	audio_path.write_bytes(content)

	scenario = await db.get(Scenario, session.scenario_id)
	history: list[dict] = []
	for turn in turns:
		history.append({"role": "learner", "content": turn.user_transcript or ""})
		history.append({"role": "partner", "content": turn.ai_response_text or ""})

	past_errors = await _recent_error_notes(db, user_id)
	phrase_pool = await _scenario_phrase_pool(db, scenario, turns)
	# Hai nhánh độc lập dữ liệu vào: B luôn nhận audio gốc, không nhận text đã qua STT.
	(transcript_text, stt_provider, reply), pronunciation = await asyncio.gather(
		_transcribe_and_reply(str(audio_path), scenario, history, provider, past_errors, persona, phrase_pool),
		_assess_pronunciation(str(audio_path)),
	)

	response_text = reply["response_text"].strip()
	response_audio = await _synthesize_reply(response_text, session.persona_id, db)

	turn = ConversationTurn(
		conversation_session_id=session.id,
		turn_index=len(turns),
		user_audio_url=str(audio_path),
		user_transcript=transcript_text,
		pronunciation_score=pronunciation.score if pronunciation else None,
		pronunciation_advice=_build_pronunciation_advice(pronunciation) if pronunciation else None,
		pronunciation_assessment_failed=pronunciation is None,
		intent_score=_clamp_score(reply.get("intent_score")),
		politeness_score=_clamp_score(reply.get("politeness_score")),
		intent_feedback=reply.get("intent_feedback"),
		politeness_feedback=reply.get("politeness_feedback"),
		suggested_phrases=reply.get("suggested_phrases") or [],
		ai_response_text=response_text,
		ai_response_audio_url=response_audio,
		stt_provider_used=stt_provider,
	)
	db.add(turn)
	# Hai lượt song song cùng session tính trùng turn_index -> vi phạm unique (session, turn_index).
	# Flush sớm để bắt lỗi ngay tại đây và trả 409 thay vì 500 (lượt thua bị bỏ, lượt thắng giữ nguyên).
	try:
		await db.flush()
	except IntegrityError as error:
		await db.rollback()
		raise ValueError("turn_conflict") from error
	# literal_translation -> user_errors (loại vocabulary, detail đủ để Adaptive Engine sinh bài luyện).
	literal_translation = [
		{"original": item["original"], "natural": item["natural"], "explanation": item.get("explanation") or ""}
		for item in (reply.get("literal_translation") or [])[:_MAX_LITERAL_TRANSLATION]
		if isinstance(item, dict) and item.get("original") and item.get("natural")
	]
	turn.natural_rephrase = (reply.get("natural_rephrase") or "").strip() or None
	turn.literal_translation = literal_translation
	for item in literal_translation:
		record_error(db, user_id, "vocabulary", {
			"source": "speaking_literal_translation",
			"original_text": item["original"],
			"corrected_text": item["natural"],
			"explanation": item["explanation"],
		})
	# Chỉ lượt hợp lệ (đã qua STT + phản hồi AI) mới tới đây, lượt lỗi đã raise ở trên.
	await award_activity(
		db, user_id, "speaking_turn",
		score=float(pronunciation.score) if pronunciation else None,
		duration_seconds=duration_seconds,
	)
	await db.commit()
	await db.refresh(turn)
	# Đo độ trễ tổng (ghi âm xong -> có phản hồi) phục vụ tiêu chí mục 1.6.
	logger.info(
		"speaking turn latency=%.2fs stt_provider=%s", time.perf_counter() - started, stt_provider
	)
	return turn


async def get_turn_reply_audio_path(
	db: AsyncSession, user_id: uuid.UUID, turn_id: uuid.UUID
) -> str:
	# Ownership qua session.user_id; không phải chủ/không có audio -> cùng lỗi turn_audio_not_found.
	turn = await db.scalar(
		select(ConversationTurn)
		.join(ConversationSession, ConversationSession.id == ConversationTurn.conversation_session_id)
		.where(ConversationTurn.id == turn_id, ConversationSession.user_id == user_id)
	)
	if turn is None or not turn.ai_response_audio_url or not Path(turn.ai_response_audio_url).exists():
		raise ValueError("turn_audio_not_found")
	return turn.ai_response_audio_url


# ---------------------------------------------------------------- Phrasebook (mục 2)


async def list_slang(
	db: AsyncSession, formality_level: str | None, topic: str | None
) -> list[SlangPhrase]:
	# Thư viện slang/thành ngữ có sẵn, lọc tuỳ chọn theo mức trang trọng và chủ đề; sắp theo chữ cái.
	query = select(SlangPhrase).order_by(SlangPhrase.phrase_text.asc())
	if formality_level:
		query = query.where(SlangPhrase.formality_level == formality_level)
	if topic:
		query = query.where(SlangPhrase.topic_tags.any(topic))
	return list((await db.execute(query)).scalars().all())


async def save_phrase(
	db: AsyncSession,
	user_id: uuid.UUID,
	slang_phrase_id: uuid.UUID | None,
	conversation_turn_id: uuid.UUID | None,
	phrase_text: str | None,
	meaning: str | None,
	example_sentence: str | None,
) -> tuple[PhrasebookEntry, SlangPhrase | None]:
	"""Lưu 1 cụm vào sổ tay: từ thư viện (snapshot từ slang_phrases) hoặc snapshot do client gửi.
	Lưu lại cùng cụm 2 lần trả bản ghi cũ, không tạo trùng."""
	phrase_text = (phrase_text or "").strip()
	if slang_phrase_id is None and not phrase_text:
		raise ValueError("phrase_data_missing")

	library: SlangPhrase | None = None
	formality: str | None = None
	if slang_phrase_id is not None:
		library = await db.get(SlangPhrase, slang_phrase_id)
		if library is None:
			raise ValueError("slang_phrase_not_found")
		phrase_text, meaning, example_sentence = (
			library.phrase_text, library.meaning, library.example_sentence,
		)
		formality = library.formality_level

	if conversation_turn_id is not None:
		owned_turn = await db.scalar(
			select(ConversationTurn.id)
			.join(ConversationSession, ConversationSession.id == ConversationTurn.conversation_session_id)
			.where(ConversationTurn.id == conversation_turn_id, ConversationSession.user_id == user_id)
		)
		if owned_turn is None:
			raise ValueError("turn_not_found")

	duplicate_filter = (
		PhrasebookEntry.slang_phrase_id == slang_phrase_id
		if slang_phrase_id is not None
		else func.lower(PhrasebookEntry.phrase_text) == phrase_text.lower()
	)
	existing = await db.scalar(
		select(PhrasebookEntry).where(PhrasebookEntry.user_id == user_id, duplicate_filter)
	)
	if existing is not None:
		return existing, library

	entry = PhrasebookEntry(
		user_id=user_id,
		slang_phrase_id=slang_phrase_id,
		conversation_turn_id=conversation_turn_id,
		phrase_text=phrase_text[:150],
		meaning=meaning,
		example_sentence=example_sentence,
		formality_level=formality,
	)
	db.add(entry)
	await db.commit()
	await db.refresh(entry)
	return entry, library


async def list_phrasebook(
	db: AsyncSession, user_id: uuid.UUID, formality_level: str | None
) -> list[tuple[PhrasebookEntry, str | None]]:
	"""Trả (entry, source_reference) — nguồn lấy từ thư viện khi entry còn tham chiếu."""
	query = (
		select(PhrasebookEntry, SlangPhrase.source_reference)
		.outerjoin(SlangPhrase, SlangPhrase.id == PhrasebookEntry.slang_phrase_id)
		.where(PhrasebookEntry.user_id == user_id)
		.order_by(PhrasebookEntry.created_at.desc())
	)
	if formality_level:
		query = query.where(PhrasebookEntry.formality_level == formality_level)
	return [(row[0], row[1]) for row in (await db.execute(query)).all()]
