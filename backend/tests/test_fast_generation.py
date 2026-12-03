import asyncio

from app.services import llm_service


def _question(i: int) -> dict:
	return {"question": f"Q{i}?", "options": [f"a{i}", f"b{i}", f"c{i}", f"d{i}"], "correct_index": 0}


def test_exact_questions_forces_count_without_touching_the_base_schema() -> None:
	base = llm_service._TFNG_QUESTIONS_SCHEMA
	array = llm_service._exact_questions(base, 5)["properties"]["questions"]
	assert array["minItems"] == array["maxItems"] == 5
	assert "minItems" not in base["properties"]["questions"]
	# Nhánh Gemini không có minItems/maxItems trong Schema: phải gỡ được.
	assert "minItems" not in str(llm_service._without_array_bounds(llm_service._exact_questions(base, 5)))


def test_verified_mcq_drops_questions_the_solver_disagrees_with(monkeypatch) -> None:
	async def solver(items, provider=None, model=None):
		# Đồng ý với đáp án sinh, trừ 2 câu đầu (trả lựa chọn khác).
		return [[(item["correct_index"] + 1) % 4] if n < 2 else [item["correct_index"]] for n, item in enumerate(items)]

	monkeypatch.setattr(llm_service, "solve_toeic_items", solver)
	kept = asyncio.run(llm_service._verified_mcq([_question(i) for i in range(7)], "text", "question", "correct_index", 5))
	assert [q["question"] for q in kept] == ["Q2?", "Q3?", "Q4?", "Q5?", "Q6?"]


def test_verified_mcq_returns_unverified_when_solver_fails_or_rejects_almost_all(monkeypatch) -> None:
	questions = [_question(i) for i in range(7)]

	async def broken(items, provider=None, model=None):
		raise llm_service.AIServiceError("x", "ollama_timeout")

	monkeypatch.setattr(llm_service, "solve_toeic_items", broken)
	assert len(asyncio.run(llm_service._verified_mcq(questions, "text", "question", "correct_index", 5))) == 5

	async def reject_all(items, provider=None, model=None):
		return [[(item["correct_index"] + 1) % 4] for item in items]

	monkeypatch.setattr(llm_service, "solve_toeic_items", reject_all)
	assert len(asyncio.run(llm_service._verified_mcq(questions, "text", "question", "correct_index", 5))) == 5


def test_verified_mcq_skips_malformed_questions(monkeypatch) -> None:
	async def solver(items, provider=None, model=None):
		return [[item["correct_index"]] for item in items]

	monkeypatch.setattr(llm_service, "solve_toeic_items", solver)
	bad = [{"question": "dup", "options": ["x", "x", "y", "z"], "correct_index": 0}, {"question": "idx", "options": ["a", "b", "c", "d"], "correct_index": 4}]
	kept = asyncio.run(llm_service._verified_mcq(bad + [_question(i) for i in range(3)], "text", "question", "correct_index", 3))
	assert [q["question"] for q in kept] == ["Q0?", "Q1?", "Q2?"]


def test_fast_text_strips_markdown_emphasis(monkeypatch) -> None:
	monkeypatch.setattr(llm_service, "_generate_text", lambda prompt, provider=None, model=None: "A **tight** budget and a __strict__ deadline.\n")
	assert llm_service._fast_text("p") == "A tight budget and a strict deadline."


def test_questions_in_two_halves_splits_count_runs_both_and_drops_duplicates(monkeypatch) -> None:
	calls = []

	def fake(prompt, schema, temperature=None):
		count = schema["properties"]["questions"]["minItems"]
		calls.append((count, "FIRST" if "FIRST half" in prompt else "SECOND"))
		return {"questions": [_question(i) for i in range(count)]}  # cả hai nửa trả Q0.. nên Q0..Q2 trùng

	monkeypatch.setattr(llm_service, "_fast_json", fake)
	merged = asyncio.run(llm_service._questions_in_two_halves("p", llm_service._TFNG_QUESTIONS_SCHEMA, 7, 0.3))
	assert sorted(calls) == [(3, "SECOND"), (4, "FIRST")]
	assert [q["question"] for q in merged] == ["Q0?", "Q1?", "Q2?", "Q3?"]


def test_shuffle_key_keeps_the_correct_option_and_spreads_positions() -> None:
	q = {"question": "Q?", "options": ["a", "b", "c", "d"], "correct_index": 0}
	positions = set()
	for _ in range(80):
		out = llm_service._shuffle_key(q, "correct_index")
		assert out["options"][out["correct_index"]] == "a" and sorted(out["options"]) == ["a", "b", "c", "d"]
		positions.add(out["correct_index"])
	assert positions == {0, 1, 2, 3}
	bad = {"question": "Q?", "options": ["a", "b"], "correct_index": 5}
	assert llm_service._shuffle_key(bad, "correct_index") is bad


def test_with_trap_notes_writes_notes_per_batch_and_falls_back_on_failure(monkeypatch) -> None:
	questions = [{**_question(i), "evidence_quote": f"quote {i}"} for i in range(3)]

	def fake(prompt, schema, temperature=None):
		count = schema["properties"]["notes"]["minItems"]
		return {"notes": [f"note for {count}"] * count}

	monkeypatch.setattr(llm_service, "_fast_json", fake)
	out = asyncio.run(llm_service._with_trap_notes(questions, "text"))
	assert [q["trap_note"] for q in out] == ["note for 2", "note for 2", "note for 1"]

	def broken(prompt, schema, temperature=None):
		raise llm_service.AIServiceError("x", "ollama_timeout")

	monkeypatch.setattr(llm_service, "_fast_json", broken)
	out = asyncio.run(llm_service._with_trap_notes(questions, "text"))
	assert out[0]["trap_note"] == 'The audio says: "quote 0"' and len(out) == 3


def test_with_trap_notes_replaces_a_note_that_quotes_another_questions_options(monkeypatch) -> None:
	questions = [
		{"question": "Q0", "options": ["alpha one", "beta two", "gamma three", "delta four"], "correct_index": 0, "evidence_quote": "quote 0"},
		{"question": "Q1", "options": ["red hat", "blue hat", "green hat", "pink hat"], "correct_index": 0, "evidence_quote": "quote 1"},
	]
	# Model đảo ghi chú: ghi chú đặt ở câu 0 nói về câu 1 và ngược lại; cả hai phải về ghi chú dự phòng.
	monkeypatch.setattr(llm_service, "_fast_json", lambda prompt, schema, temperature=None: {"notes": ["A listener might pick 'blue hat'." if "Q0" in prompt else "A listener might pick 'beta two'."]})
	out = asyncio.run(llm_service._with_trap_notes(questions, "text"))
	assert [q["trap_note"] for q in out] == ['The audio says: "quote 0"', 'The audio says: "quote 1"']


def test_split_glued_options_repairs_options_the_model_joined_into_one_string() -> None:
	# Ba mẫu lỗi thật của gemma (đề nghe): lựa chọn gộp bằng dấu ngoặc cong.
	cases = [
		(["To host sports", "To protect China from invaders", "To serve as a landmark”, “To provide housing"], ["To host sports", "To protect China from invaders", "To serve as a landmark", "To provide housing"]),
		(["5,000 kilometers”, “18,890 meters”, “21,000 kilometers”, “100 meters"], ["5,000 kilometers", "18,890 meters", "21,000 kilometers", "100 meters"]),
	]
	for glued, expected in cases:
		assert llm_service._split_glued_options({"options": glued, "correct_index": 1})["options"] == expected
	ok = {"options": ["a", "b", "c", "d"]}
	assert llm_service._split_glued_options(ok) is ok  # đã đủ 4: không đụng
	short = {"options": ["only one", "two"]}
	assert llm_service._split_glued_options(short) is short  # không ra đúng 4: giữ nguyên để bị loại như cũ


def test_answer_supported_rejects_an_answer_the_evidence_does_not_contain() -> None:
	wrong = {"options": ["Twelve hundred dollars", "Fourteen hundred dollars", "Five hundred dollars", "Nine hundred dollars"], "correct_index": 1, "evidence_quote": "Man: Then forty people is fine."}
	assert not llm_service._answer_supported(wrong)
	right = {"options": ["Monday.", "Thursday.", "Friday.", "Next week."], "correct_index": 1, "evidence_quote": "so it will take until Thursday."}
	assert llm_service._answer_supported(right)
	assert llm_service._answer_supported({"options": ["Yes", "No", "Maybe", "Never"], "correct_index": 0, "evidence_quote": "anything"})
	assert llm_service._answer_supported({"options": ["a", "b"], "correct_index": 7, "evidence_quote": ""})  # sai hình dạng: không tự loại


def test_clean_options_strips_letter_labels_the_model_wrote_into_the_text() -> None:
	labeled = {"options": ["b) A training day", "A: A birthday party", "(c) A wedding", "D. A conference"], "correct_index": 0}
	assert llm_service._clean_options(labeled)["options"] == ["A training day", "A birthday party", "A wedding", "A conference"]
	plain = {"options": ["Thursday.", "A late train", "B12 vitamins", "a"], "correct_index": 0}
	assert llm_service._clean_options(plain)["options"] == plain["options"]  # không nhãn: giữ nguyên (kể cả "a" đơn lẻ)
