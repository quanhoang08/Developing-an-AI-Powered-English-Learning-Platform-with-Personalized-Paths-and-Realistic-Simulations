# Gọi thoại chạy hoàn toàn local (F22, nhánh Ollama): Ollama chỉ nhận/trả chữ nên ghép chuỗi
#   mic -> VAD (tự biết người học nói xong) -> faster-whisper -> Ollama (stream) -> Kokoro (đọc từng câu) -> loa.
# STT và TTS chạy CPU để không tranh VRAM với Ollama. Dùng chung giao thức WebSocket với live_call_service
# (xem đầu file đó), khác là server tự làm hết phần Gemini Live làm hộ: cắt lượt, ngắt lời, ghép câu.
import asyncio
import contextlib
import json
import logging
import re
import threading
import time
import uuid
import wave
import zlib
from collections import deque
from pathlib import Path

import numpy as np
import ollama
from fastapi import WebSocket
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.models.speaking import Scenario
from app.models.user import User
from app.services import llm_service, tts_service
from app.services.live_call_service import (
	MAX_AUDIO_FRAME_BYTES,
	MAX_CALL_SECONDS,
	append_transcript,
	build_system_prompt,
)

logger = logging.getLogger(__name__)
# Các dòng "local call stt=/llm/tts/first audio" để đo độ trễ từng khâu. Root logger mặc định chỉ hiện WARNING và uvicorn chỉ cấu hình
# logger của nó, nên không đặt mức + handler ở đây thì docker logs không thấy gì.
logger.setLevel(logging.INFO)
if not logger.handlers:
	logger.addHandler(logging.StreamHandler())

INPUT_RATE = 16000
OUTPUT_RATE = 24000  # trình duyệt phát 24kHz (cùng nhánh Gemini); Kokoro ra thẳng 24kHz.
_MAX_HISTORY_MESSAGES = 20
_GREETING = "(The call has connected. Greet the learner in character, in one or two short sentences.)"
_LOCAL_STYLE = (
	"This is a spoken call: reply in plain spoken English, at most two short sentences, "
	"no lists, no markdown, no emojis.\n"
	"You do not know the learner's name unless they tell you: never guess or invent a name, and greet without one.\n"
	"The speech recognizer is imperfect, so a name may be misspelled (for example 'Dalak' is probably Da Lat, "
	"a city in Vietnam): if a word sounds like a real place or name, use the real one.\n"
	"The learner is a Vietnamese speaker and the transcript can be wrong. If what they said is garbled, makes no sense, or "
	"you are not sure what they meant, do NOT guess, never say 'You mean ...' and never invent a meaning: say sorry you did "
	"not catch it and ask them to say it again or spell the word.\n"
	"You cannot verify names. When the learner mentions a specific named place, person, shop, school or event, do NOT "
	"praise it, do NOT comment on it and do NOT add any detail or guess about it: just ask one open question about it, "
	"such as 'What is it like?' or 'What did you do there?'. Never say 'sounds amazing' or 'sounds interesting' about a "
	"named thing. If the learner asks whether you know it and you are not sure, say you are not sure."
	# Ví dụ + luật cứng bên dưới chọn bằng đánh giá tự động (llama3.1:8b, 18 tình huống x 5 lần; câu rối trong bộ test lấy từ chữ STT của cuộc
	# gọi thật): mốc trước đó 57% đạt -> 83%. Ngữ pháp vẫn chỉ ~33% (model 8B hiếm khi sửa lỗi dù có ví dụ), thêm ví dụ không hơn nữa.
	"\nExamples of how to reply (different topics: copy the behaviour, not the words):\n"
	"Learner: 'She the hat for bug in eye on Monday.' You: 'Sorry, I didn't catch that. Could you say it again?'\n"
	"Learner: 'My uncle owns the Blue Elephant Noodle shop in Hue.' You: 'Blue Elephant Noodle shop? What do they serve there?'\n"
	"Learner: 'I buy new shoes yesterday.' You: 'You bought new shoes yesterday. What color are they?'\n"
	"Learner: 'She don't like coffee.' You: 'She doesn't like coffee. What does she like to drink?'\n"
	"Learner: 'We was at the market last Sunday.' You: 'You were at the market last Sunday. What did you buy?'\n"
	"Learner: 'I cook with my mother on Sunday.' You: 'What do you like to cook together?'\n"
	"Hard rules: (1) If the learner's sentence has words that do not fit together or look like a speech-recognition error "
	"(odd words in the wrong place), do not interpret or guess: reply only with a short request to say it again. "
	"(2) Never state facts about any place, person or thing the learner mentions, and never say you have heard of it, "
	"been there or know it. (3) Reply with at most two short sentences. "
	"(4) When you ask them to repeat, say ONLY: 'Sorry, I didn't catch that. Could you say it again?' - nothing before or after it, "
	"no guesses, no questions about what they meant. "
	"(5) When the learner's verb tense or grammar is wrong, your first sentence must be the corrected version of what they said "
	"(for example 'You bought new shoes yesterday.'), then ask one short question. "
	"(6) Never explain what a word, dish or place is, and never say what a name means. "
	"(7) The marker '(The learner said something you could not understand.)' only means the audio was unclear and you already asked "
	"them to repeat: keep the earlier topic in mind. When the learner's NEW message is a clear sentence, answer it normally and "
	"never apologise for not catching it."
)
# Gợi ý từ vựng cho Whisper (initial_prompt): small.en nghe sai tên riêng Việt Nam ("Da Lat" -> "Dalak") vì ít gặp trong dữ liệu huấn luyện.
_STT_HINT = (
	# Không thêm "Hai Phong": đo bench làm Whisper nghe "Hi, I want..." thành "Hai, I want...".
	# Đã bỏ danh sách món ăn: log cuộc gọi thật cho thấy Whisper đọc lại nguyên danh sách ("Com tam, Goi cuon, Mi Quang, Ca Ca") trên câu
	# ngắn/ồn và còn lặp "Nai, Nai..." — gợi ý càng dài càng dễ bị đọc lại. is_hint_echo() chặn phần còn sót.
	"Vietnam, Da Lat, Hanoi, Ho Chi Minh City, Hue, Hoi An, Da Nang, Nha Trang, Sapa."
)
_HINT_WORDS = frozenset(re.findall(r"[a-z]+", _STT_HINT.lower()))
_WARMUP_TIMEOUT_SECONDS = 90
_OLLAMA_KEEP_ALIVE = "30m"


class EnergyVad:
	"""VAD theo năng lượng, đủ để cắt lượt nói của 1 người ở chỗ yên tĩnh.

	feed() nhận từng frame PCM16 16kHz mono (frame mic ~128ms), trả danh sách sự kiện:
	("start",) khi bắt đầu nói; ("utterance", pcm) khi nói xong (im lặng >= end_silence); ("discard",) nếu
	quá ngắn (ho, click). `strict` nâng ngưỡng khi AI đang nói để tiếng vọng của chính AI không tính là ngắt lời.
	# ponytail: ngưỡng RMS thích nghi theo nền ồn, sẽ nhầm ở chỗ ồn/nhiều người nói; nâng lên Silero VAD nếu cần.
	"""

	def __init__(self, end_silence: float = 0.7, min_speech: float = 0.3, max_utterance: float = 30.0) -> None:
		self.end_silence, self.min_speech, self.max_utterance = end_silence, min_speech, max_utterance
		self.noise = 150.0
		self._preroll: deque[bytes] = deque(maxlen=2)  # giữ ~256ms trước lúc phát hiện để không mất âm đầu
		self._reset()

	def _reset(self) -> None:
		self.active = False
		self._buf = bytearray()
		self._speech = self._silence = 0.0
		self._loud_run = 0

	def feed(self, pcm: bytes, strict: bool = False) -> list[tuple]:
		pcm = pcm[: len(pcm) // 2 * 2]
		if not pcm:
			return []
		duration = len(pcm) / (INPUT_RATE * 2)
		rms = float(np.sqrt(np.mean(np.frombuffer(pcm, dtype=np.int16).astype(np.float32) ** 2)))
		loud = rms > max(400.0, self.noise * 3) * (2.0 if strict else 1.0)
		if not self.active:
			self._preroll.append(pcm)
			if not loud:
				self.noise = 0.95 * self.noise + 0.05 * rms  # chỉ học nền ồn lúc yên tĩnh
				self._loud_run = 0
				return []
			self._loud_run += 1
			if self._loud_run < (3 if strict else 2):
				return []
			self.active = True
			self._buf = bytearray(b"".join(self._preroll))
			self._speech, self._silence = self._loud_run * duration, 0.0
			return [("start",)]
		self._buf += pcm
		if loud:
			self._speech, self._silence = self._speech + duration, 0.0
		else:
			self._silence += duration
		if self._silence >= self.end_silence or len(self._buf) / (INPUT_RATE * 2) >= self.max_utterance:
			event = ("utterance", bytes(self._buf)) if self._speech >= self.min_speech else ("discard",)
			self._reset()
			return [event]
		return []


_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


# Cụm đầu tiên của lượt trả lời: >= 3 từ kết thúc bằng , ; : — Kokoro đọc cụm ngắn < 0.5s, câu dài ~1s (đo).
_FIRST_CLAUSE = re.compile(r"^((?:\S+\s+){2,}?\S*?[,;:])\s+(?=\S)")


def split_sentences(buffer: str, first: bool = False) -> tuple[list[str], str]:
	"""Tách các câu đã hoàn chỉnh khỏi phần đang sinh dở (để TTS đọc từng câu ngay khi LLM viết xong câu đó).

	first=True (chưa nói gì trong lượt này): nếu chưa có câu trọn vẹn thì cho phép cắt sớm ở dấu phẩy đầu tiên.
	"""
	parts = _SENTENCE_END.split(buffer)
	sentences, rest = [p.strip() for p in parts[:-1] if p.strip()], parts[-1]
	if first and not sentences and (clause := _FIRST_CLAUSE.match(rest)):
		return [clause.group(1)], rest[clause.end():]
	return sentences, rest


# Câu mở đầu chỉ để khen ("That sounds interesting!", "The night market sounds amazing."): model hay quay lại thói quen này dù prompt
# đã cấm, và khen một nơi người học vừa nói (có thể bịa) là cách AI "tin" thông tin đó. Cả câu phải khớp nên câu có nội dung không bị cắt.
_PRAISE_ADJ = (
	r"(?:interesting|amazing|fascinating|impressive|beautiful|wonderful|unique|awesome|cool|great|fun|nice|yummy|delicious|big"
	r"|unusual|intriguing|exciting|incredible|remarkable|special|lovely|charming|neat|delightful|curious)\b"
)
_PRAISE_ADVERB = r"(?:(?:a|an|so|really|very|quite|truly|pretty) )*"
_PRAISE = re.compile(
	# Có thể mở đầu bằng một cụm ngắn rồi dấu phẩy ("Golden fish, that sounds interesting." / "Wow, that's incredible!").
	r"(?:[\w' ]{1,40}, )?(?:"
	r"(?:(?:that|it|this)(?:'s| is| sounds)|[\w' ]{1,40}? sounds)(?: like)? " + _PRAISE_ADVERB + _PRAISE_ADJ + r"[^.!?,;:]*[.!?,;:]"
	# "It sounds like you had a lovely time by the lake." — khen trải nghiệm của người học
	r"|(?:that|it) sounds like you (?:had|have) [^.!?,;:]*[.!?]"
	# "That's impressive, I didn't know that." — khen rồi tin luôn là có thật
	r"|(?:that|it)'s " + _PRAISE_ADVERB + _PRAISE_ADJ + r",? I (?:didn't|did not) know(?: that| it)?[.!?]"
	r")",
	re.IGNORECASE,
)


def is_praise(sentence: str) -> bool:
	# Chỉ câu kết thúc bằng . ! ? mới bỏ: cụm cắt sớm ở dấu phẩy ("The lake sounds lovely,") mà bỏ thì phần sau thành câu cụt
	# ("especially with the golden fish.") — đo ở bench.
	sentence = sentence.strip()
	return sentence[-1:] in (".", "!", "?") and _PRAISE.fullmatch(sentence) is not None


def clean_for_speech(text: str) -> str:
	return re.sub(r"[*_#`~>]+", "", text).strip()


def resample_pcm16(pcm: bytes, src_rate: int, dst_rate: int) -> bytes:
	if src_rate == dst_rate or not pcm:
		return pcm
	samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
	positions = np.arange(int(len(samples) * dst_rate / src_rate)) * (src_rate / dst_rate)
	return np.interp(positions, np.arange(len(samples)), samples).astype(np.int16).tobytes()


# Lượt không nghe rõ vẫn phải có trong lịch sử (nếu không LLM không biết vừa xảy ra gì), nhưng không kèm chữ rác để nó khỏi đoán nghĩa.
_UNINTELLIGIBLE = "(The learner said something you could not understand.)"
_REPEAT_PROMPTS = (
	"Sorry, I didn't catch that. Could you say it again?",
	"Sorry, I still can't hear you well. Could you try a shorter sentence?",
	"I'm having trouble hearing you. Could you speak a little slower?",
)
_REPEAT_PROMPT = _REPEAT_PROMPTS[0]


def is_repeat_request(message: dict) -> bool:
	return message["role"] == "assistant" and message["content"].lower().startswith(("sorry, i didn't catch", "sorry, i still", "i'm having trouble"))


def repeat_prompt_for(history: list[dict]) -> str:
	"""Câu xin nói lại, đổi lời theo số lần xin liên tiếp ở cuối lịch sử (lặp y nguyên thì LLM 8B chép theo mãi)."""
	streak = 0
	for message in reversed(history[1:]):
		if message["role"] == "user" and message["content"] == _UNINTELLIGIBLE:
			continue
		if not is_repeat_request(message):
			break
		streak += 1
	return _REPEAT_PROMPTS[min(streak, len(_REPEAT_PROMPTS) - 1)]


def trim_history(history: list[dict]) -> list[dict]:
	"""Giữ system prompt + các tin gần nhất; chỉ giữ LẦN XIN NÓI LẠI GẦN NHẤT.

	Nhiều câu "Sorry, I didn't catch that" liên tiếp làm LLM chép mẫu và xin lỗi cả khi câu người học đã rõ (đo ở cuộc gọi thật): bỏ các cặp cũ.
	"""
	body = history[1:]
	last_repeat = max((i for i, m in enumerate(body) if is_repeat_request(m)), default=-1)
	kept: list[dict] = []
	for i, message in enumerate(body):
		if i < last_repeat and is_repeat_request(message):
			if kept and kept[-1]["role"] == "user":
				kept.pop()  # bỏ luôn câu người học (rác/không nghe rõ) đứng ngay trước lời xin lỗi cũ
			continue
		kept.append(message)
	return history[:1] + kept[-_MAX_HISTORY_MESSAGES:]


# --- Model STT/TTS: nạp lười, dùng chung cho mọi cuộc gọi ---
_models_lock = threading.Lock()
_whispers: dict = {}  # tên model Whisper -> WhisperModel đã nạp và khởi động (gọi thoại và phụ đề có thể dùng model khác nhau)
_tts_warmed = False


def ensure_models(whisper_name: str | None = None) -> None:
	"""Nạp (lần đầu: tải) faster-whisper và Kokoro. Chạy trong threadpool — lần tải đầu mất vài phút.

	whisper_name=None: whisper_model_name (phụ đề); gọi thoại truyền whisper_call_model_name. transcribe() phải dùng cùng tên.
	"""
	global _tts_warmed
	settings = get_settings()
	name = whisper_name or settings.whisper_model_name
	root = Path(settings.local_models_dir)
	with _models_lock:
		if name not in _whispers:
			from faster_whisper import WhisperModel

			model = WhisperModel(name, device="cpu", compute_type="int8", download_root=str(root / "whisper"))
			# Lần suy luận đầu của CTranslate2/ONNX chậm gấp ~2.5 lần (đo: STT 6s audio mất 3.6s lần đầu, 1.4s sau đó),
			# nên chạy thử 1 lượt ở đây — trước lúc báo "ready" — thay vì để người học chịu ở câu nói đầu tiên.
			noise = np.random.default_rng(0).normal(0, 0.01, INPUT_RATE * 2).astype(np.float32)
			list(model.transcribe(noise, language="en", beam_size=1)[0])
			_whispers[name] = model
		if not _tts_warmed:
			synthesize("Hello.")
			_tts_warmed = True


def transcribe_detailed(pcm: bytes, model: str | None = None) -> tuple[str, float | None]:
	"""(chữ, avg_logprob thấp nhất trong các đoạn). Một đoạn nghe sai là đủ để cả câu không đáng tin; None nếu không có đoạn nào."""
	audio = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768
	# vad_filter loại đoạn không phải tiếng nói để Whisper không "bịa" chữ ("Thank you.") từ tiếng ồn.
	# temperature=0: bỏ cơ chế giải mã lại ở nhiệt độ cao khi logprob thấp. Đo trên 34 câu giọng thật: có lượt mất 5,8-8,4s (13s cho 1,4s
	# audio) và ra chữ rác ("whittle of blue cotton winter"); temperature=0 giữ tối đa ~2s (small.en) và gửi chữ rác cho cổng is_unclear.
	segments, _ = _whispers[model or get_settings().whisper_model_name].transcribe(
		audio, language="en", beam_size=1, vad_filter=True, condition_on_previous_text=False, initial_prompt=_STT_HINT, temperature=0.0
	)
	segments = list(segments)
	text = " ".join(segment.text.strip() for segment in segments).strip()
	return text, min((segment.avg_logprob for segment in segments), default=None)


def transcribe(pcm: bytes, model: str | None = None) -> str:
	text = transcribe_detailed(pcm, model)[0]
	return "" if is_repetitive(text) else text  # phụ đề: bỏ hẳn vòng lặp thay vì hiện "Like, like, like..."


_REPEATED_WORD = re.compile(r"\b(\w+)(?:\W+\1\b){5,}", re.IGNORECASE)


def is_repetitive(text: str) -> bool:
	"""Whisper greedy (temperature=0) đôi khi lặp mãi một từ/cụm ("Like, like, like..."), logprob lại rất cao nên is_unclear không bắt được.

	Đo trên 34 câu thật: tỉ lệ nén zlib của vòng lặp là 31,9, mọi câu thường 0,3-1,3 (ngưỡng 2,4 là mặc định của Whisper). Vòng lặp ngắn nén
	không đủ cao nên có thêm điều kiện 6 từ giống nhau liên tiếp.
	"""
	raw = text.encode()
	if len(raw) >= 20 and len(raw) / len(zlib.compress(raw)) > 2.4:
		return True
	return _REPEATED_WORD.search(text) is not None


def is_hint_echo(text: str) -> bool:
	"""Whisper đọc lại gợi ý initial_prompt thay vì câu người học: >= 3 từ mà phần lớn nằm trong gợi ý."""
	words = re.findall(r"[a-z]+", text.lower())
	return len(words) >= 3 and sum(word in _HINT_WORDS for word in words) / len(words) >= 0.6


_SHORT_CLIP_SECONDS = 3.0
_SHORT_CLIP_SLACK = 0.3  # logprob = giá trị thấp nhất của các đoạn, clip 1-3s chỉ có 1-2 đoạn nên thấp hơn hẳn: "I am. Thank you." -0.82


def is_unclear(logprob: float | None, threshold: float, seconds: float | None = None) -> bool:
	if logprob is None:
		return False
	if seconds is not None and seconds < _SHORT_CLIP_SECONDS:
		threshold -= _SHORT_CLIP_SLACK
	return logprob < threshold


# Nói khi câu người học nghe không rõ (logprob thấp): không gọi LLM vì nó sẽ đoán nghĩa và bịa ("You mean the L'Artisan Cafe?").


def save_utterance(pcm: bytes, model: str, logprob: float | None, text: str) -> None:
	"""Chỉ chạy khi call_audio_debug_dir được đặt: lưu WAV 16kHz + 1 dòng index.tsv (file, model, logprob, text) để hiệu chuẩn STT."""
	directory = get_settings().call_audio_debug_dir
	if not directory:
		return
	try:
		root = Path(directory)
		root.mkdir(parents=True, exist_ok=True)
		name = f"{time.strftime('%Y%m%d-%H%M%S')}_{uuid.uuid4().hex[:4]}.wav"
		with wave.open(str(root / name), "wb") as wav:
			wav.setnchannels(1)
			wav.setsampwidth(2)
			wav.setframerate(INPUT_RATE)
			wav.writeframes(pcm[: len(pcm) // 2 * 2])
		line = f"{name}\t{model}\t{'' if logprob is None else f'{logprob:.2f}'}\t{' '.join(text.split())}\n"
		with open(root / "index.tsv", "a", encoding="utf-8") as index:
			index.write(line)
	except OSError:
		logger.warning("could not save call audio", exc_info=True)


def synthesize(text: str) -> bytes:
	return tts_service.synthesize_pcm(text)  # Kokoro ra thẳng 24kHz = OUTPUT_RATE, không cần resample


_call_model: str | None = None  # model đang dùng cho cuộc gọi: lumina-call, hoặc ollama_model_name nếu chưa tạo


async def _warm_ollama() -> None:
	"""Nạp model lên GPU trước khi báo "ready": lần nạp đầu mất 5-15s, không nên rơi vào lời chào của AI.

	Ưu tiên model tùy biến lumina-call (few-shot chống bịa); chưa `ollama create` thì lùi về ollama_model_name.
	"""
	global _call_model
	settings = get_settings()
	client = ollama.AsyncClient(host=settings.ollama_base_url, timeout=_WARMUP_TIMEOUT_SECONDS)
	candidates = list(dict.fromkeys([settings.ollama_call_model_name, settings.ollama_model_name]))
	for index, name in enumerate(candidates):
		try:
			await client.generate(model=name, prompt="", keep_alive=_OLLAMA_KEEP_ALIVE)
			_call_model = name
			return
		except Exception as error:  # noqa: BLE001 — phân loại (tắt/thiếu model/quá chậm) nằm trong _ollama_error
			converted = llm_service._ollama_error(error)
			if converted.code != "ollama_model_missing" or index == len(candidates) - 1:
				raise converted from error


async def _stream_ollama(history: list[dict]):
	settings = get_settings()
	client = ollama.AsyncClient(host=settings.ollama_base_url, timeout=60)
	stream = await client.chat(
		model=_call_model or settings.ollama_model_name,
		messages=history,
		stream=True,
		keep_alive=_OLLAMA_KEEP_ALIVE,
		options={"temperature": settings.ollama_temperature, "num_predict": 150},
	)
	async for part in stream:
		yield part["message"]["content"]


async def converse(
	websocket: WebSocket,
	user: User,
	scenario: Scenario | None,
	transcript: list[dict],
	prior: list[dict] | None = None,
	persona: str | None = None,
) -> str | None:
	"""Chạy 1 cuộc gọi local tới khi cúp máy/hết giờ. Trả mã lỗi (hoặc None nếu kết thúc bình thường).

	prior: transcript cuộc gọi Gemini vừa đứt (hết quota) — đưa vào system prompt để nói tiếp thay vì chào lại.
	"""
	try:
		await run_in_threadpool(ensure_models, get_settings().whisper_call_model_name)
		await _warm_ollama()
	except llm_service.AIServiceError as error:
		return error.code
	except Exception:  # noqa: BLE001 — tải model STT/TTS lỗi (mất mạng lần đầu...)
		return "local_models_unavailable"
	await websocket.send_json({"type": "ready", "max_seconds": MAX_CALL_SECONDS})

	system = build_system_prompt(user.target_level, scenario, persona) + "\n" + _LOCAL_STYLE
	opener = _GREETING
	if prior:
		recap = "\n".join(f"{'Learner' if line['role'] == 'user' else 'You'}: {line['text']}" for line in prior)
		system += f"\nThis call was cut off and reconnected. Conversation so far:\n{recap}"
		opener = "(The call reconnected. Say a very short 'sorry, we got cut off' and continue naturally from where you left off.)"
	history: list[dict] = [{"role": "system", "content": system}, {"role": "user", "content": opener}]
	# Người học ngập ngừng giữa câu thường im ~1s để nghĩ từ; 0,7s mặc định cắt lượt quá sớm. 1,0s đã thử và cắt giữa câu trên giọng thật
	# ("I like to...", "The people are friendly and...", "We should go back to the..."): mỗi mảnh kích hoạt một lượt trả lời riêng.
	# 1,3s là mức giữa 1,0s và 1,5s ban đầu; vẫn còn cắt thì tăng lại 1,5s.
	vad = EnergyVad(end_silence=1.5)  # log thật: 1,3s cắt "Can we talk about something?" / "more now? Now." thành 2 lượt; mảnh ngắn lại bị coi là không rõ
	stt_lock = asyncio.Lock()  # FIFO: các câu được nhận dạng và đưa vào hội thoại đúng thứ tự nói
	playing_until = 0.0  # thời điểm (monotonic) giọng AI đã gửi sẽ phát xong ở trình duyệt
	reply_task: asyncio.Task | None = None
	background: set[asyncio.Task] = set()
	reply_started = [0.0]  # perf_counter lúc lượt trả lời hiện tại bắt đầu, chỉ để ghi log độ trễ

	def ai_audible() -> bool:
		return (reply_task is not None and not reply_task.done()) or time.monotonic() < playing_until

	async def say(sentence: str, spoken: list[str]) -> None:
		nonlocal playing_until
		text = clean_for_speech(sentence)
		if not text:
			return
		tts_started = time.perf_counter()
		audio = await run_in_threadpool(synthesize, text)
		logger.info(
			"local call tts=%.2fs words=%d audio=%.1fs",
			time.perf_counter() - tts_started, len(text.split()), len(audio) / (OUTPUT_RATE * 2),
		)
		await websocket.send_bytes(audio)
		if not spoken:
			logger.info("local call first audio %.2fs after reply start", time.perf_counter() - reply_started[0])
		playing_until = max(playing_until, time.monotonic()) + len(audio) / (OUTPUT_RATE * 2)
		spoken.append(sentence)
		append_transcript(transcript, "ai", sentence + " ")
		await websocket.send_json({"type": "transcript", "role": "ai", "text": sentence + " "})

	async def reply() -> None:
		spoken: list[str] = []
		pending = ""
		held_praise = None  # câu khen mở đầu bị bỏ qua; chỉ đọc nếu cả lượt không có gì khác để nói
		reply_started[0] = time.perf_counter()
		try:
			async for piece in _stream_ollama(trim_history(history)):
				if not pending and not spoken and held_praise is None:
					logger.info("local call llm first token %.2fs", time.perf_counter() - reply_started[0])
				pending += piece
				sentences, pending = split_sentences(pending, first=not spoken)
				for sentence in sentences:
					if not spoken and held_praise is None and is_praise(sentence):
						held_praise = sentence
						continue
					await say(sentence, spoken)
			if pending.strip():
				await say(pending.strip(), spoken)
			if held_praise and not spoken:
				await say(held_praise, spoken)
			elif held_praise:
				logger.info("local call dropped praise: %r", held_praise)
			await websocket.send_json({"type": "turn_complete"})
		except asyncio.CancelledError:
			raise  # bị ngắt lời: phần đã nói vẫn được lưu vào hội thoại ở khối finally
		except Exception as error:  # noqa: BLE001 — Ollama lỗi giữa cuộc gọi: báo nhưng giữ cuộc gọi sống
			code = llm_service._ollama_error(error).code if not hasattr(error, "code") else error.code
			with contextlib.suppress(Exception):
				await websocket.send_json({"type": "error", "code": code})
		finally:
			if spoken:
				history.append({"role": "assistant", "content": " ".join(spoken)})

	async def stop_reply() -> None:
		# Phải đợi lượt cũ dọn xong để phần AI đã nói dở nằm TRƯỚC câu mới của người học trong lịch sử.
		if reply_task is not None and not reply_task.done():
			reply_task.cancel()
			await asyncio.gather(reply_task, return_exceptions=True)

	async def ask_repeat(prompt: str) -> None:
		reply_started[0] = time.perf_counter()
		spoken: list[str] = []
		try:
			await say(prompt, spoken)
			await websocket.send_json({"type": "turn_complete"})
		except asyncio.CancelledError:
			raise
		except Exception:  # noqa: BLE001 — trình duyệt đã đóng giữa chừng: không có gì để báo
			logger.debug("ask_repeat failed", exc_info=True)
		finally:
			if spoken:
				history.append({"role": "assistant", "content": prompt})

	async def handle_utterance(pcm: bytes) -> None:
		nonlocal reply_task
		async with stt_lock:
			started = time.perf_counter()
			settings = get_settings()
			text, logprob = await run_in_threadpool(transcribe_detailed, pcm, settings.whisper_call_model_name)
			logger.info(
				"local call stt=%.2fs audio=%.1fs logprob=%s",
				time.perf_counter() - started, len(pcm) / (INPUT_RATE * 2), "n/a" if logprob is None else f"{logprob:.2f}",
			)
			if not text:
				return
			await run_in_threadpool(save_utterance, pcm, settings.whisper_call_model_name, logprob, text)
			append_transcript(transcript, "user", text + " ")
			await websocket.send_json({"type": "transcript", "role": "user", "text": text + " "})
			await stop_reply()
			seconds = len(pcm) / (INPUT_RATE * 2)
			if is_unclear(logprob, settings.call_stt_min_logprob, seconds) or is_repetitive(text) or is_hint_echo(text):
				# Nghe không rõ (logprob thấp, Whisper lặp từ hoặc đọc lại gợi ý): xin nói lại. Chữ rác KHÔNG vào lịch sử (LLM sẽ đoán nghĩa),
				# nhưng lượt này vẫn được ghi dưới dạng đánh dấu để LLM biết vừa có lượt không nghe rõ và không "quên" mạch hội thoại.
				logger.info("local call unclear (logprob=%s), asking to repeat: %r", "n/a" if logprob is None else f"{logprob:.2f}", text[:120])
				prompt = repeat_prompt_for(history)
				history.append({"role": "user", "content": _UNINTELLIGIBLE})
				reply_task = asyncio.create_task(ask_repeat(prompt))
				return
			# Người học ngắt AI rồi nói tiếp khi lượt trước chưa được trả lời: gộp vào cùng 1 tin nhắn user.
			if history[-1]["content"] == _UNINTELLIGIBLE:
				history[-1]["content"] = text  # lời xin nói lại bị ngắt trước khi đọc xong: câu mới thay cho đánh dấu
			elif history[-1]["role"] == "user":
				history[-1]["content"] += " " + text
			else:
				history.append({"role": "user", "content": text})
			reply_task = asyncio.create_task(reply())

	reply_task = asyncio.create_task(reply())  # AI chào trước
	deadline = time.monotonic() + MAX_CALL_SECONDS
	try:
		while (remaining := deadline - time.monotonic()) > 0:
			try:
				message = await asyncio.wait_for(websocket.receive(), remaining)
			except asyncio.TimeoutError:
				break
			if message["type"] == "websocket.disconnect":
				break
			data = message.get("bytes")
			if data is None:
				with contextlib.suppress(ValueError, TypeError, AttributeError):
					if json.loads(message.get("text") or "").get("type") == "end":
						break
				continue
			if len(data) > MAX_AUDIO_FRAME_BYTES:
				continue
			for event in vad.feed(data, strict=ai_audible()):
				if event[0] == "start" and ai_audible():
					# Người học nói chen: dừng sinh/đọc tiếp và bảo trình duyệt bỏ phần giọng AI đang chờ phát.
					if reply_task is not None and not reply_task.done():
						reply_task.cancel()
					playing_until = 0.0
					await websocket.send_json({"type": "interrupted"})
				elif event[0] == "utterance":
					task = asyncio.create_task(handle_utterance(event[1]))
					background.add(task)
					task.add_done_callback(background.discard)
	finally:
		tasks = [*background, *([reply_task] if reply_task else [])]
		for task in tasks:
			task.cancel()
		await asyncio.gather(*tasks, return_exceptions=True)
	return None
