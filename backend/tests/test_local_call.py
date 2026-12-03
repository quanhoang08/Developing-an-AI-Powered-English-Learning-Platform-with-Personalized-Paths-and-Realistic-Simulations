# Gọi thoại local (F22, nhánh Ollama): các phần logic thuần, không cần model/GPU/mạng.
import numpy as np

from app.services.local_call_service import (
	EnergyVad,
	clean_for_speech,
	is_praise,
	is_repetitive,
	_UNINTELLIGIBLE,
	is_hint_echo,
	is_unclear,
	repeat_prompt_for,
	resample_pcm16,
	save_utterance,
	split_sentences,
	trim_history,
)

FRAME = 2048  # mẫu/frame mic (~128ms ở 16kHz)


def _frame(amplitude: int) -> bytes:
	t = np.arange(FRAME)
	return (amplitude * np.sin(2 * np.pi * 220 * t / 16000)).astype(np.int16).tobytes()


def _run(vad: EnergyVad, frames: list[bytes], strict: bool = False) -> list[tuple]:
	return [event for frame in frames for event in vad.feed(frame, strict)]


def test_vad_cuts_one_utterance_after_trailing_silence():
	vad = EnergyVad()
	events = _run(vad, [_frame(0)] * 5 + [_frame(6000)] * 8 + [_frame(0)] * 8)
	assert [e[0] for e in events] == ["start", "utterance"]
	# Có preroll (không mất âm đầu) nhưng không kéo dài quá nhiều im lặng.
	assert 8 * FRAME * 2 <= len(events[1][1]) <= (8 + 2 + 6) * FRAME * 2


def test_vad_ignores_short_click_and_silence():
	vad = EnergyVad()
	assert _run(vad, [_frame(0)] * 10) == []
	# 2 frame lớn rồi im: vẫn là "start" nhưng quá ngắn (< min_speech) nên bị bỏ chứ không đưa đi nhận dạng.
	events = _run(vad, [_frame(6000)] * 2 + [_frame(0)] * 8)
	assert [e[0] for e in events] == ["start", "discard"]
	assert _run(EnergyVad(), [_frame(6000)]) == []  # 1 frame không đủ để bắt đầu


def test_vad_strict_mode_ignores_echo_but_hears_real_barge_in():
	echo, speech = _frame(600), _frame(9000)  # tiếng vọng nhỏ so với người thật nói chen
	assert _run(EnergyVad(), [echo] * 6, strict=True) == []
	assert [e[0] for e in _run(EnergyVad(), [speech] * 4, strict=True)] == ["start"]


def test_split_sentences_streams_complete_sentences_only():
	assert split_sentences("Hi! How are you") == (["Hi!"], "How are you")
	assert split_sentences("One. Two? Thr") == (["One.", "Two?"], "Thr")
	assert split_sentences("No end yet") == ([], "No end yet")


def test_split_sentences_first_chunk_cuts_early_at_clause():
	long = "Well, that sounds great, but we should plan"
	assert split_sentences(long) == ([], long)  # mặc định: chờ câu trọn vẹn
	assert split_sentences(long, first=True) == (["Well, that sounds great,"], "but we should plan")
	assert split_sentences("Oh, wow", first=True) == ([], "Oh, wow")  # cụm < 3 từ: không cắt
	assert split_sentences("Hi! Well, that sounds", first=True) == (["Hi!"], "Well, that sounds")  # có câu trọn thì ưu tiên


def test_is_praise_only_matches_pure_praise_sentences():
	for sentence in (
		"That sounds interesting!",
		"That's fascinating!",
		"That sounds like a really impressive cave.",
		"The night market sounds amazing.",
		"The Golden Bell Festival sounds like an amazing event.",
		"Golden fish, that sounds interesting.",  # cụm mở đầu + dấu phẩy
		"Wow, that's incredible!",
		"That sounds unusual.",
		"It sounds like you had a lovely time by the lake.",
		"That's impressive, I didn't know that.",  # khen rồi tin luôn là có thật
		"That's really interesting, I did not know it.",
	):
		assert is_praise(sentence), sentence
	for sentence in (
		"What is it like inside the cave?",
		"Da Lat is a beautiful city.",  # câu khẳng định có nội dung, không phải câu khen đệm
		"That sounds interesting, what is it like?",  # còn câu hỏi trong cùng câu: giữ nguyên
		"Hoan Kiem Lake, I've heard of it.",
		"Yes, that sounds interesting, what is it like?",  # còn câu hỏi trong cùng câu: giữ nguyên
		"Golden fish, you say?",
		"The lake sounds lovely,",  # cụm cắt sớm ở dấu phẩy: bỏ đi thì phần sau thành câu cụt
		"That's impressive, I know a place like it.",
		"It sounds like you had a long trip, did you rest?",
	):
		assert not is_praise(sentence), sentence


def test_is_unclear_only_when_logprob_below_threshold():
	assert is_unclear(-1.4, -1.0)
	assert not is_unclear(-0.4, -1.0)
	assert not is_unclear(None, -1.0)  # không có đoạn nào: không coi là "nghe không rõ"


def test_is_repetitive_catches_whisper_loops_but_not_normal_speech():
	assert is_repetitive("Like, like, like, like, like, like, like, like, like, like, like, like, like, like, like, like.")
	assert is_repetitive("Okay. Okay. Okay. Okay. Okay. Okay. Okay.")  # vòng lặp ngắn: bắt bằng 6 từ giống nhau liên tiếp
	assert is_repetitive("N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N, N")
	for normal in (
		"Hang out with my friends, get the local food, and chill, coming to the hill.",
		"No, no, I'm not listening to music, I'm just surfing it. We should go back to the...",
		"I like Vietnam, Da Lat, Hanoi.",
		"No, no, no.",  # lặp tự nhiên 3 lần: không phải vòng lặp
		"",
	):
		assert not is_repetitive(normal), normal


def test_save_utterance_writes_wav_and_index_only_when_enabled(tmp_path, monkeypatch):
	from types import SimpleNamespace

	from app.services import local_call_service as service

	pcm = np.zeros(1600, dtype=np.int16).tobytes()
	monkeypatch.setattr(service, "get_settings", lambda: SimpleNamespace(call_audio_debug_dir=""))
	save_utterance(pcm, "base.en", -0.5, "hi")
	assert not list(tmp_path.iterdir())  # tắt: không ghi gì
	monkeypatch.setattr(service, "get_settings", lambda: SimpleNamespace(call_audio_debug_dir=str(tmp_path / "out")))
	save_utterance(pcm, "base.en", -0.53, "hello\tthere\nfriend")
	assert len(list((tmp_path / "out").glob("*.wav"))) == 1
	fields = (tmp_path / "out" / "index.tsv").read_text(encoding="utf-8").rstrip("\n").split("\t")
	assert fields[1:] == ["base.en", "-0.53", "hello there friend"]  # tab/xuống dòng trong chữ không làm vỡ cột


def test_clean_for_speech_drops_markdown():
	assert clean_for_speech("**Great** job! `ok`") == "Great job! ok"


def test_resample_changes_length_by_rate_ratio():
	pcm = np.zeros(22050, dtype=np.int16).tobytes()
	assert len(resample_pcm16(pcm, 22050, 24000)) // 2 == 24000
	assert resample_pcm16(pcm, 24000, 24000) == pcm


def test_trim_history_keeps_system_prompt():
	history = [{"role": "system", "content": "S"}] + [{"role": "user", "content": str(i)} for i in range(50)]
	trimmed = trim_history(history)
	assert trimmed[0]["content"] == "S" and len(trimmed) == 21 and trimmed[-1]["content"] == "49"


def test_vad_with_call_setting_keeps_a_thinking_pause_inside_one_utterance():
	# Người học dừng ~1,2s giữa câu để nghĩ từ: với end_silence=1.5 của phiên gọi vẫn là MỘT lượt; ngưỡng mặc định 0,7s thì cắt làm đôi.
	frames = [_frame(6000)] * 6 + [_frame(0)] * 9 + [_frame(6000)] * 6 + [_frame(0)] * 13
	assert [e[0] for e in _run(EnergyVad(end_silence=1.5), frames)] == ["start", "utterance"]
	assert [e[0] for e in _run(EnergyVad(), frames)].count("utterance") == 2


def test_is_unclear_relaxed_for_short_clips():
	assert not is_unclear(-0.89, -0.8, seconds=1.8)  # "Well done." trước đây bị chặn
	assert is_unclear(-0.89, -0.8, seconds=4.6)
	assert is_unclear(-1.38, -0.8, seconds=2.9)  # chữ rác vẫn bị chặn


def test_is_hint_echo():
	assert is_hint_echo("Da Lat, Hanoi, Hue, Hoi An.")
	assert not is_hint_echo("I live in Da Lat with my family.")
	assert not is_hint_echo("Hue")


def test_repeat_requests_vary_and_old_ones_dropped():
	sys = {"role": "system", "content": "s"}
	h = [sys, {"role": "assistant", "content": "Hi!"}]
	assert repeat_prompt_for(h).startswith("Sorry, I didn't catch")
	for _ in range(2):
		h += [{"role": "user", "content": _UNINTELLIGIBLE}, {"role": "assistant", "content": repeat_prompt_for(h)}]
	assert not repeat_prompt_for(h).startswith("Sorry, I didn't catch")
	h += [{"role": "user", "content": "I like pho."}]
	trimmed = trim_history(h)
	assert sum(m["content"] == _UNINTELLIGIBLE for m in trimmed) == 1  # chỉ giữ lần xin nói lại gần nhất
	assert trimmed[-1]["content"] == "I like pho." and trimmed[1]["content"] == "Hi!"
