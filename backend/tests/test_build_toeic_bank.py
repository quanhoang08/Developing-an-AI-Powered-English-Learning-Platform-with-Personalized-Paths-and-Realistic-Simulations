from app.scripts.build_toeic_bank import _is_new


def test_part5_items_stay_new_after_a_unit_was_added() -> None:
	"""Hồi quy: passage rỗng của Part 2/5 từng lọt vào `seen` làm mọi câu sau câu đầu tiên bị loại."""
	item = {"prompt": "The manager asked for a ___ report.", "passage": None}
	seen = {"another question ___ here", ""}  # `""` là thứ bank thêm vào sau khi nhận 1 bài Part 2/5
	assert _is_new(item, seen)


def test_duplicates_and_repeated_passages_are_still_rejected() -> None:
	assert not _is_new({"prompt": "Same question ___", "passage": None}, {"same question ___"})
	assert not _is_new({"prompt": "Q?", "passage": "Hello team, the meeting starts at nine."}, {"Hello team, the meeting starts at nine."[:80]})
