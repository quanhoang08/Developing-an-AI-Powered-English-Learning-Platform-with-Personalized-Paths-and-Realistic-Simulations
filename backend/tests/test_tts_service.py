from app.services import tts_service


def test_dialogue_is_split_and_voiced_by_speaker() -> None:
	text = "Man: Did you book the room?\nWoman: Not yet, I'll call now.\nMan: Great."
	turns = tts_service.split_dialogue(text)
	assert turns == [("Man", "Did you book the room?"), ("Woman", "Not yet, I'll call now."), ("Man", "Great.")]
	order: list[str] = []
	voices = [tts_service._voice_for(label, order) for label, _ in turns]
	assert voices == [tts_service.MALE_VOICE, tts_service.FEMALE_VOICE, tts_service.MALE_VOICE]


def test_unknown_speaker_labels_alternate_voices() -> None:
	order: list[str] = []
	assert tts_service._voice_for("Alex", order) == tts_service.FEMALE_VOICE
	assert tts_service._voice_for("Sam", order) == tts_service.MALE_VOICE
	assert tts_service._voice_for("Alex", order) == tts_service.FEMALE_VOICE


def test_plain_text_and_single_speaker_are_not_dialogue() -> None:
	assert tts_service.split_dialogue("Hello everyone. Today we will review the budget.") is None
	assert tts_service.split_dialogue("Note: this is a single label line") is None
