"""Backlog 4.6 (XP tuần), 5.1 (tự chấm bài giao), 3.7 (báo cáo mẹo), 3.5 (chủ đề), 1.6 (cụm từ lỗi), 2.4 (chỉ số Speaking)."""
import asyncio
import uuid

from fastapi.testclient import TestClient

from app.database import get_db as db_dependency
from app.main import app
from app.services import adaptive_service, ielts_service, reading_service
from app.services.gamification_service import award_activity
from tests.test_social_class import signup
from tests.test_vocab_integration import login, vocab_client  # noqa: F401  (fixture)


def _user_id(client: TestClient, headers: dict) -> uuid.UUID:
	return uuid.UUID(client.get("/api/users/me", headers=headers).json()["id"])


def _in_db(coro_fn) -> None:
	async def run() -> None:
		async for db in app.dependency_overrides[db_dependency]():
			await coro_fn(db)
			await db.commit()

	asyncio.run(run())


def test_weekly_xp_on_leaderboard(vocab_client: TestClient) -> None:
	_, a = signup(vocab_client)
	uid = _user_id(vocab_client, a)

	async def seed(db) -> None:
		await award_activity(db, uid, "writing_submitted")  # 30 XP

	_in_db(seed)
	for period, key in (("all", "total_xp"), ("week", "weekly_xp")):
		row = vocab_client.get("/api/friends/leaderboard", headers=a, params={"period": period}).json()[0]
		assert row[key] == 30 and row["weekly_xp"] == 30
	assert vocab_client.get("/api/friends/leaderboard", headers=a, params={"period": "x"}).status_code == 422


def test_assignment_autograde_by_skill(vocab_client: TestClient) -> None:
	_, owner = signup(vocab_client)
	_, student = signup(vocab_client)
	room = vocab_client.post("/api/classes", headers=owner, json={"name": "Auto"}).json()
	cid = room["id"]
	vocab_client.post("/api/classes/join", headers=student, json={"code": room["join_code"]})
	vocab_client.post(f"/api/classes/{cid}/assignments", headers=owner, json={"title": "Write", "skill": "writing"})
	vocab_client.post(f"/api/classes/{cid}/assignments", headers=owner, json={"title": "Free"})

	def states(headers) -> dict:
		return {a["title"]: a for a in vocab_client.get(f"/api/classes/{cid}", headers=headers).json()["assignments"]}

	assert states(student)["Write"]["done"] is False and states(student)["Write"]["auto_graded"] is True
	assert states(student)["Free"]["auto_graded"] is False

	sid = _user_id(vocab_client, student)

	async def seed(db) -> None:
		await award_activity(db, sid, "reading_completed")  # sai kỹ năng: không tính
		await award_activity(db, sid, "writing_submitted")

	_in_db(seed)
	assert states(student)["Write"]["done"] is True and states(student)["Free"]["done"] is False
	owner_view = vocab_client.get(f"/api/classes/{cid}", headers=owner).json()
	by_title = {a["title"]: a for a in owner_view["assignments"]}
	assert (by_title["Write"]["done_count"], by_title["Write"]["total_students"]) == (1, 1) and by_title["Free"]["done_count"] == 0
	assert (owner_view["students"][0]["assignments_done"], owner_view["students"][0]["assignments_total"]) == (1, 2)


def test_reported_mnemonic_hidden_after_threshold(vocab_client: TestClient) -> None:
	owner, *others = [login(vocab_client) for _ in range(5)]
	term = "Report-" + owner["Authorization"][-8:]
	vocab_client.post("/api/vocab/mnemonics", headers=owner, json={"term": term, "text": "mẹo không phù hợp"})
	mid = vocab_client.get("/api/vocab/mnemonics", headers=owner, params={"term": term}).json()[0]["id"]
	assert vocab_client.post(f"/api/vocab/mnemonics/{mid}/report", headers=owner).status_code == 409  # không tự báo cáo

	def visible(headers) -> int:
		return len(vocab_client.get("/api/vocab/mnemonics", headers=headers, params={"term": term}).json())

	b, c, d, e = others
	assert vocab_client.post(f"/api/vocab/mnemonics/{mid}/report", headers=b).status_code == 204
	assert vocab_client.post(f"/api/vocab/mnemonics/{mid}/report", headers=b).status_code == 204  # idempotent
	assert (visible(b), visible(c)) == (0, 1)  # người báo cáo không thấy lại; người khác vẫn thấy khi chưa đủ ngưỡng
	vocab_client.post(f"/api/vocab/mnemonics/{mid}/report", headers=c)
	assert visible(e) == 1
	vocab_client.post(f"/api/vocab/mnemonics/{mid}/report", headers=d)
	assert visible(e) == 0 and visible(owner) == 1  # đủ 3 báo cáo: ẩn với người khác, chủ mẹo vẫn thấy


def test_vocab_topics_add_without_llm(vocab_client: TestClient) -> None:
	h = login(vocab_client)
	topics = {t["id"]: t for t in vocab_client.get("/api/vocab/topics", headers=h).json()}
	assert {"ff_economy", "ff_health", "ff_environment"} <= set(topics) and not any(w["saved"] for w in topics["ff_economy"]["words"])
	added = vocab_client.post("/api/vocab/topics/ff_economy/add", headers=h)
	assert added.status_code == 200 and len(added.json()) == len(topics["ff_economy"]["words"])
	assert vocab_client.post("/api/vocab/topics/ff_economy/add", headers=h).json() == []
	assert all(w["saved"] for t in vocab_client.get("/api/vocab/topics", headers=h).json() if t["id"] == "ff_economy" for w in t["words"])
	assert vocab_client.post("/api/vocab/topics/nope/add", headers=h).status_code == 404


def test_from_errors_takes_short_speaking_phrases_only(vocab_client: TestClient, monkeypatch) -> None:
	async def fake_lookup(term: str, context: str) -> dict:
		return {"definition": f"nghia {term}", "ipa": None, "example_sentence": "", "synonyms": [], "antonyms": []}

	monkeypatch.setattr(reading_service, "lookup_term", fake_lookup)
	h = login(vocab_client)
	uid = _user_id(vocab_client, h)

	async def seed(db) -> None:
		for natural in ("take a photo", "Take  a photo", "I would really like to take a photo of the lake today"):
			adaptive_service.record_error(db, uid, "vocabulary", {"source": "speaking_literal_translation", "original_text": "make photo", "corrected_text": natural})

	_in_db(seed)
	assert [i["term"] for i in vocab_client.post("/api/vocab/from-errors", headers=h).json()] == ["take a photo"]


def test_speech_summary_aggregates_answers() -> None:
	assert ielts_service.speech_summary([{"filler_count": 2, "lexical_diversity": 0.5}, {"filler_count": 1, "lexical_diversity": 0.7}]) == {"filler_count": 3, "lexical_diversity": 0.6}
	assert ielts_service.speech_summary([{"transcript": "old attempt"}]) == {"filler_count": None, "lexical_diversity": None}


def test_practice_question_replaces_trailing_ai_question(monkeypatch) -> None:
	from app.services import llm_service, speaking_service

	async def fake_question(description: str, learner_text: str, notes: list[str]) -> str:
		assert notes == ['grammar: "I have 20 years old" -> "I am 20 years old"']  # lỗi không có bản sửa bị bỏ
		return "How old is your brother?"

	monkeypatch.setattr(llm_service, "generate_practice_question", fake_question)
	reply = {"response_text": "Nice to meet you! What do you like to do?"}
	asyncio.run(speaking_service._add_practice_question(reply, "class", "hi", ['grammar: "I have 20 years old" -> "I am 20 years old"', 'spelling: "teh"']))
	assert reply["response_text"] == "Nice to meet you! How old is your brother?"

	same = {"response_text": "Great."}
	asyncio.run(speaking_service._add_practice_question(same, "class", "hi", []))  # không có lỗi cũ: giữ nguyên
	assert same["response_text"] == "Great."


def test_memory_question_only_every_third_turn_and_never_when_learner_asks():
	from app.services import speaking_service

	def turns(count: int) -> list[dict]:
		return [{"role": role, "content": "x"} for _ in range(count) for role in ("learner", "partner")]

	allowed = speaking_service._memory_question_allowed
	# Chỉ lượt thứ 3, 6...: lỗi cũ không còn bị hỏi lại ở mọi lượt (từng khiến AI hỏi thời tiết liên tục).
	assert [allowed(turns(done), "I like music.") for done in range(6)] == [False, False, True, False, False, True]
	# Người học đang hỏi hoặc nhờ gợi ý: không bao giờ chen câu hỏi ôn lỗi.
	assert not allowed(turns(2), "Could you give me some suggestions?")
	assert not allowed(turns(2), "What do you think about it")


def test_drop_role_reversal_removes_only_a_trailing_question_asking_the_learner_to_choose_for_the_ai() -> None:
	from app.services import speaking_service

	reversed_reply = {"response_text": "I'd suggest an iced latte or a cold brew. Which drink do you think I should have?"}
	speaking_service._drop_role_reversal(reversed_reply)
	assert reversed_reply["response_text"] == "I'd suggest an iced latte or a cold brew."

	normal = {"response_text": "I'd suggest an iced latte. What do you usually enjoy?"}  # hỏi về sở thích của người học: giữ
	speaking_service._drop_role_reversal(normal)
	assert normal["response_text"] == "I'd suggest an iced latte. What do you usually enjoy?"

	only = {"response_text": "What do you suggest?"}  # chỉ có một câu: không bao giờ để phản hồi rỗng
	speaking_service._drop_role_reversal(only)
	assert only["response_text"] == "What do you suggest?"


def test_drop_self_reference_removes_sentences_naming_the_model_but_never_empties_the_reply() -> None:
	from app.services import speaking_service

	leaked = {"response_text": "Hi there! Nice to meet you. I'm Qwen. We must be in a lot of the same classes, right?"}
	speaking_service._drop_self_reference(leaked)
	assert leaked["response_text"] == "Hi there! Nice to meet you. We must be in a lot of the same classes, right?"

	clean = {"response_text": "Hi, I'm Linh. Nice to meet you."}  # tên người thông thường: giữ
	speaking_service._drop_self_reference(clean)
	assert clean["response_text"] == "Hi, I'm Linh. Nice to meet you."

	only = {"response_text": "I'm Qwen, made by Alibaba Cloud."}  # chỉ có một câu: không bao giờ để phản hồi rỗng
	speaking_service._drop_self_reference(only)
	assert only["response_text"] == "I'm Qwen, made by Alibaba Cloud."


def test_generate_clean_reply_regenerates_once_when_filters_leave_a_near_empty_reply(monkeypatch) -> None:
	from app.services import llm_service, speaking_service

	replies = iter(
		[
			{"response_text": "Sure! Which drink do you think I should have?"},  # bộ lọc đảo vai bỏ câu hỏi -> chỉ còn "Sure!"
			{"response_text": "I'd suggest the mango smoothie or the iced tea."},
		]
	)
	calls = []

	async def fake_turn(*args, **kwargs) -> dict:
		calls.append(1)
		return next(replies)

	monkeypatch.setattr(llm_service, "generate_conversation_turn", fake_turn)
	reply = asyncio.run(speaking_service._generate_clean_reply({"description": "d"}, [], "suggest", None, [], None, False))
	assert reply["response_text"] == "I'd suggest the mango smoothie or the iced tea."
	assert len(calls) == 2

	calls.clear()
	replies = iter([{"response_text": "I'd suggest the mango smoothie or the iced tea."}])
	reply = asyncio.run(speaking_service._generate_clean_reply({"description": "d"}, [], "suggest", None, [], None, False))
	assert len(calls) == 1  # đủ dài: không sinh lại


def test_drop_ask_back_keeps_a_real_answer_and_drops_only_the_trailing_question() -> None:
	from app.services import speaking_service

	told = {"response_text": "Vietnam fought against France before the American war, ending at Dien Bien Phu in 1954. Do you want more?"}
	speaking_service._drop_ask_back(told)
	assert told["response_text"] == "Vietnam fought against France before the American war, ending at Dien Bien Phu in 1954."

	thin = {"response_text": "Sure, I can share a bit. Which era do you like?"}  # phần còn lại quá ngắn: giữ để _generate_clean_reply sinh lại
	speaking_service._drop_ask_back(thin)
	assert thin["response_text"] == "Sure, I can share a bit. Which era do you like?"
	assert speaking_service._ASKING_TO_BE_TOLD.search("I want to hear from you. Don't ask me.")


def test_chosen_item_found_only_when_the_learner_picks_something_not_when_asking_for_suggestions() -> None:
	from app.services import speaking_service

	chosen = speaking_service._chosen_item
	assert chosen("Maybe how about a matcha latte?") == "matcha latte"
	assert chosen("I'll take the iced tea, please.") == "iced tea"
	assert chosen("I would like a coffee and a cake.") == "coffee"
	assert chosen("I would like some cold drinks. Could you give me some suggestions?") is None
	assert chosen("I like science and math.") is None
