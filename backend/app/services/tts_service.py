# Giọng đọc tự nhiên chạy local cho bài nghe/phát âm mẫu: Kokoro-82M (ONNX int8, ~90MB, CPU) thay cho speechSynthesis của trình
# duyệt (giọng máy, tuỳ máy) và Piper (nhanh nhưng đều đều). Piper vẫn dùng cho gọi thoại trực tiếp vì cần phát âm đầu tiên < 0.5s.
# Kết quả cache ra đĩa theo (giọng, chữ): câu đề lặp lại, và script tải sẵn cả ngân hàng đề (build_tts_cache) nên người học bấm là có tiếng ngay.
import hashlib
import io
import logging
import re
import threading
import urllib.request
import wave
from pathlib import Path

import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
_MODEL_FILES = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
FEMALE_VOICE = "af_heart"  # giọng nữ Mỹ, được đánh giá tự nhiên nhất bộ Kokoro
MALE_VOICE = "am_michael"
SAMPLE_RATE = 24000
_PAUSE_SECONDS = 0.35  # nghỉ giữa các lượt lời của hội thoại
_SPEAKER_LINE = re.compile(r"^\s*([A-Z][A-Za-z .]{0,20}):\s+(.*)$")
_MALE_LABELS = ("man", "mr", "male", "he", "boy", "customer", "guest")
_FEMALE_LABELS = ("woman", "ms", "mrs", "miss", "female", "she", "girl", "clerk", "manager")

_lock = threading.Lock()
_kokoro = None


def _cache_dir() -> Path:
	path = Path(get_settings().local_models_dir).parent / "tts_cache"
	path.mkdir(parents=True, exist_ok=True)
	return path


def _load():
	"""Nạp Kokoro (lần đầu: tải ~120MB từ GitHub release của dự án vào local_models_dir). Gọi khi đang giữ _lock."""
	global _kokoro
	if _kokoro is None:
		from kokoro_onnx import Kokoro

		root = Path(get_settings().local_models_dir) / "kokoro"
		root.mkdir(parents=True, exist_ok=True)
		for name in _MODEL_FILES:
			if not (root / name).exists():
				partial = root / f"{name}.part"
				urllib.request.urlretrieve(_RELEASE + name, partial)
				partial.replace(root / name)
		_kokoro = Kokoro(str(root / _MODEL_FILES[0]), str(root / _MODEL_FILES[1]))
	return _kokoro


def split_dialogue(text: str) -> list[tuple[str | None, str]] | None:
	"""[(nhãn người nói, lời)] nếu `text` là hội thoại ("Man: ...", "Woman: ..." >= 2 nhãn khác nhau), ngược lại None."""
	turns = []
	for line in text.splitlines():
		if not line.strip():
			continue
		match = _SPEAKER_LINE.match(line)
		turns.append((match.group(1), match.group(2)) if match else (None, line.strip()))
	labels = {label for label, _ in turns if label}
	return turns if len(labels) >= 2 else None


def _voice_for(label: str | None, order: list[str]) -> str:
	if label is None:
		return FEMALE_VOICE
	first = label.lower().split()[0].rstrip(".")
	if first in _MALE_LABELS:
		return MALE_VOICE
	if first in _FEMALE_LABELS:
		return FEMALE_VOICE
	if label not in order:
		order.append(label)
	return FEMALE_VOICE if order.index(label) % 2 == 0 else MALE_VOICE  # nhãn lạ: luân phiên nữ/nam


def _render(text: str, voice: str | None) -> np.ndarray:
	kokoro = _load()
	turns = split_dialogue(text) if voice is None else None
	if turns is None:
		samples, _ = kokoro.create(text, voice=voice or FEMALE_VOICE, speed=1.0, lang="en-us")
		return samples
	order: list[str] = []
	pause = np.zeros(int(SAMPLE_RATE * _PAUSE_SECONDS), dtype=np.float32)
	parts = []
	for label, line in turns:
		samples, _ = kokoro.create(line, voice=_voice_for(label, order), speed=1.0, lang="en-us")
		parts += [samples, pause]
	return np.concatenate(parts)


def synthesize_pcm(text: str, voice: str | None = None) -> bytes:
	"""PCM int16 24kHz mono không header, cho gọi thoại trực tiếp. Không cache: câu hội thoại hiếm khi lặp lại."""
	with _lock:
		samples, _ = _load().create(text, voice=voice or FEMALE_VOICE, speed=1.0, lang="en-us")
	return (np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes()


def synthesize_wav(text: str, voice: str | None = None) -> bytes:
	"""WAV 24kHz mono. voice=None: hội thoại tự đổi giọng nữ/nam theo người nói, còn lại giọng nữ mặc định. Chạy trong threadpool."""
	text = text.strip()
	key = hashlib.sha1(f"{voice}|{text}".encode()).hexdigest()
	path = _cache_dir() / f"{key}.wav"
	if path.exists():
		return path.read_bytes()
	with _lock:  # Kokoro/ONNX session dùng chung: một lượt một lúc
		if path.exists():  # luồng khác vừa sinh xong trong lúc chờ khoá
			return path.read_bytes()
		samples = _render(text, voice)
	out = io.BytesIO()
	with wave.open(out, "wb") as wav:
		wav.setnchannels(1)
		wav.setsampwidth(2)
		wav.setframerate(SAMPLE_RATE)
		wav.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())
	data = out.getvalue()
	partial = path.with_suffix(".part")
	partial.write_bytes(data)
	partial.replace(path)
	return data
