# Mô phỏng người học nhiều ngày trên PIPELINE THẬT của app (adaptive_service.generate_quiz -> LLM sinh đề -> submit_quiz_attempt -> hàng đợi ưu tiên, DB thật).
# Chỉ phần "người học" là mô hình giả định (trạng thái kiến thức ẩn); mọi thứ còn lại (xếp hạng lỗi, sinh đề, chấm, tăng level, ghi lỗi mới) là mã của app.
#
# Người học (mỗi hồ sơ x seed): 6 khái niệm yếu = 6 lỗi của hồ sơ; độ thuần thục m[c] ban đầu ~ Beta(2,6) (TB 0,25); tốc độ học eta ~ lognormal quanh 0,2.
#   - Trả lời đúng một câu nhắm khái niệm c với xác suất 0,25 + 0,75*m[c] (đoán 25% vì 4 lựa chọn). Câu không nhắm khái niệm nào: đúng 85%.
#   - Luyện một câu nhắm c (có phản hồi): m[c] += eta*(1-m[c]).  Quên: mỗi ngày m[c] *= exp(-1/S), S = 4 ngày*(1+0,6*số lần đã luyện c) (luyện càng nhiều nhớ càng lâu).
#   - Đi học 75% số ngày (lịch cố định theo người học, như nhau ở mọi nhánh); 12 ngày; mỗi buổi 6 câu.
#   - 8% câu hỏng (đáp án sinh sai/mơ hồ, thấy ở run_adaptive_funnel.py): đoán 25%, không học được gì.
# "Câu nhắm khái niệm nào" là điểm quyết định, lấy từ ĐO THẬT (mục 7.7, người chấm tay): đề thích ứng luyện đúng lỗi được gắn thẻ 20/20, dùng 0,9 (bảo thủ); đề chung chỉ 4/20 = 0,2 rơi vào lỗi của người học.
# Các nhánh (cùng người học, cùng lịch đi học, cùng seed nhiễu): none (không luyện), generic (đề chung của app cho người chưa có lỗi), random (app nhưng chọn lỗi ngẫu nhiên thay vì theo ưu tiên), adaptive (app đầy đủ).
# Chạy:  python experiments/run_learner_sim.py pool | run | report
import asyncio
import copy
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone

import lib
from sqlalchemy import delete, select, update

from app.database import get_session_factory
from app.models.adaptive import QuizAttempt, UserError
from app.models.user import User
from app.services import adaptive_service as A
from app.services import priority_queue_service as PQ
from app.services import llm_service as L
from run_personalization import PROFILES

BIG = os.environ.get("SIM_PROFILES") == "big"
SUFFIX = "_big" if BIG else ""
OUT = lib.RESULTS_DIR / f"learner_sim{SUFFIX}.jsonl"
POOL = lib.RESULTS_DIR / "learner_sim_pool.json"
DAYS, P_ATTEND, N_Q = 12, 0.75, 6
GUESS, ITEM_FLAW, OTHER_KNOWN = 0.25, 0.08, 0.85
REL = {"adaptive": 0.9, "random": 0.9, "generic": 0.2, "rest": 0.9, "mastery": 0.9}
SEEDS = (0, 1)
# rest = app với điểm ưu tiên có trừ điểm "vừa luyện" (priority_queue_service.REST_PENALTY = 20); adaptive = điểm cũ (REST_PENALTY = 0), đã đo ở 7.11-7.12.
# mastery = app với hàng đợi ưu tiên theo mức nắm ước lượng từ lịch sử trả lời (priority_queue_service.USE_MASTERY = True), docs 7.16. Mã đó đã gỡ khỏi app sau khi đo
# (không cải thiện), nên chạy lại nhánh "mastery" trên code hiện tại cho kết quả giống "adaptive".
ARMS = ("none", "generic", "random", "adaptive", "rest", "mastery")
if BIG:
	# Người học có NHIỀU lỗi (18 > _MAX_SOURCE_ERRORS = 8 của app): chỉ khi đó thứ tự ưu tiên mới quyết định lỗi nào vào đề. Ghép 3 hồ sơ cũ thành 1.
	_names = list(PROFILES)
	SET = {f"{_names[i]}+{_names[(i + 1) % 6]}+{_names[(i + 3) % 6]}": PROFILES[_names[i]] + PROFILES[_names[(i + 1) % 6]] + PROFILES[_names[(i + 3) % 6]] for i in range(4)}
	SEEDS = (0, 1, 2)
else:
	SET = PROFILES


def learner(profile: str, seed: int) -> dict:
	rng = random.Random(f"{profile}:{seed}")
	attend = [True] + [rng.random() < P_ATTEND for _ in range(DAYS - 1)]
	count = len(SET[profile])
	return {"m0": [rng.betavariate(2, 6) for _ in range(count)], "eta": min(0.5, 0.2 * math.exp(rng.gauss(0, 0.4))), "attend": attend, "ages": [rng.uniform(0, 13) for _ in range(count)]}


class Mind:
	def __init__(self, params: dict) -> None:
		self.m, self.n, self.eta = list(params["m0"]), [0] * len(params["m0"]), params["eta"]

	def decay(self, days: float) -> None:
		for c in range(len(self.m)):
			self.m[c] *= math.exp(-days / (4 * (1 + 0.6 * self.n[c])))

	def p_correct(self, target: int | None) -> float:
		return OTHER_KNOWN if target is None else GUESS + (1 - GUESS) * self.m[target]

	def practise(self, target: int | None) -> None:
		if target is not None:
			self.m[target] += self.eta * (1 - self.m[target])
			self.n[target] += 1

	def test(self) -> float:
		"""Điểm kỳ vọng của bài kiểm tra cố định 6 câu (mỗi khái niệm 1 câu)."""
		return sum(GUESS + (1 - GUESS) * m for m in self.m) / len(self.m)


def true_target(rng: random.Random, arm: str, tagged: int | None, count: int) -> int | None:
	if arm == "generic":
		return rng.randrange(count) if rng.random() < REL["generic"] else None
	return tagged if tagged is not None and rng.random() < REL[arm] else None


def answer(rng: random.Random, mind: Mind, target: int | None, flawed: bool, correct: int, count: int) -> int:
	if rng.random() < (GUESS if flawed else mind.p_correct(target)):
		return correct
	return rng.choice([i for i in range(count) if i != correct])


async def run_arm(profile: str, seed: int, arm: str, pool: list) -> dict:
	params = learner(profile, seed)
	mind, rng = Mind(params), random.Random(f"{profile}:{seed}:{arm}")
	days, uid, row_concept = [], None, {}
	# Nhánh "rest" cần priority_queue_service.REST_PENALTY (điểm ưu tiên trừ điểm lỗi vừa luyện). Hằng đó đã bị gỡ khỏi app sau khi đo (mục 7.13: không cải thiện điểm),
	# nên nếu chạy lại nhánh "rest" trên code hiện tại, nó giống hệt "adaptive". Bản vá nằm ở docs 7.13 nếu cần dựng lại.
	original_list_errors, default_rest = A.list_errors, getattr(PQ, "REST_PENALTY", 0.0)
	PQ.REST_PENALTY = default_rest if arm == "rest" else 0.0  # các nhánh khác chạy điểm cũ như lúc đo 7.11-7.12
	PQ.USE_MASTERY = arm == "mastery"
	async with get_session_factory()() as db:
		try:
			if arm in ("random", "adaptive", "rest", "mastery"):
				user = User(email=f"sim_{profile.lower()}_{seed}_{arm}@example.com", password_hash="x")
				db.add(user)
				await db.flush()
				uid, now = user.id, datetime.now(timezone.utc)
				for i, source in enumerate(SET[profile]):
					error = UserError(user_id=uid, error_type=source["error_type"], detail=source["detail"], created_at=now - timedelta(days=params["ages"][i]))
					db.add(error)
					await db.flush()
					row_concept[str(error.id)] = i
				await db.commit()
			for day in range(DAYS):
				if day > 0:
					mind.decay(1)
					if uid:  # mô phỏng 1 ngày trôi qua: lỗi "già" thêm 1 ngày (error_priority dùng tuổi lỗi)
						await db.execute(update(UserError).where(UserError.user_id == uid).values(created_at=UserError.created_at - timedelta(days=1)))
						await db.execute(update(QuizAttempt).where(QuizAttempt.user_id == uid).values(completed_at=QuizAttempt.completed_at - timedelta(days=1)))
						await db.commit()
				entry = {"day": day, "attended": params["attend"][day] and arm != "none"}
				if entry["attended"]:
					started, quiz = time.time(), None
					try:
						if arm == "generic":
							questions = copy.deepcopy(pool[(seed * 7 + day) % len(pool)])
						else:
							if arm == "random":
								async def shuffled(*args, **kwargs):
									ranked = await original_list_errors(*args, **kwargs)
									rng.shuffle(ranked)
									return ranked
								A.list_errors = shuffled
							quiz = await A.generate_quiz(db, uid, None, N_Q)
							questions = quiz.questions
					except (L.AIServiceError, ValueError) as error:
						if "connect to Ollama" in str(error):
							raise  # Ollama chết giữa chừng (vd tự cập nhật): dừng để không ghi bản ghi hỏng; chạy lại sẽ tiếp tục từ chỗ dừng
						entry.update(failed=str(error), seconds=round(time.time() - started, 1))
						days.append({**entry, "mean_m": round(sum(mind.m) / len(mind.m), 4)})
						continue
					finally:
						A.list_errors = original_list_errors
					answers, targets = [], []
					for q in questions:
						tagged = row_concept.get(q.get("error_id")) if quiz else None
						target, flawed = true_target(rng, arm, tagged, len(mind.m)), rng.random() < ITEM_FLAW
						answers.append(answer(rng, mind, target, flawed, q["correct_option_index"], len(q["options"])))
						targets.append(target)
						mind.practise(None if flawed else target)
					if quiz is not None:
						result = await A.submit_quiz_attempt(db, uid, quiz.id, answers)
						score = result["score"]
						for error in (await db.scalars(select(UserError).where(UserError.quiz_attempt_id == result["attempt_id"]))).all():
							for q, target in zip(questions, targets):
								if q["question_text"] == (error.detail or {}).get("question_text"):
									row_concept[str(error.id)] = target
					else:
						score = round(100 * sum(a == q["correct_option_index"] for a, q in zip(answers, questions)) / len(questions), 2)
					entry.update(score=score, targets=targets, seconds=round(time.time() - started, 1))
				days.append({**entry, "mean_m": round(sum(mind.m) / len(mind.m), 4)})
		finally:
			A.list_errors, PQ.REST_PENALTY, PQ.USE_MASTERY = original_list_errors, default_rest, False
			if uid:
				await db.rollback()
				await db.execute(delete(User).where(User.id == uid))
				await db.commit()
	immediate = mind.test()
	mind.decay(3)  # kiểm tra trễ 3 ngày sau buổi cuối
	return {"profile": profile, "seed": seed, "arm": arm, "sessions": sum(d.get("score") is not None for d in days), "failed": sum("failed" in d for d in days),
		"immediate": round(immediate, 4), "delayed": round(mind.test(), 4), "practice": mind.n, "days": days}


async def make_pool() -> None:
	pool = json.loads(POOL.read_text(encoding="utf-8")) if POOL.exists() else []
	while len(pool) < 28:
		try:
			generated = await L.generate_adaptive_quiz(A._FALLBACK_SOURCES, N_Q)
		except L.AIServiceError:
			continue
		questions = A.validate_questions(generated, A._FALLBACK_SOURCES)
		if questions:
			A.shuffle_options(questions)
			pool.append(questions)
			POOL.write_text(json.dumps(pool, ensure_ascii=False), encoding="utf-8")
			print("pool", len(pool), len(questions), flush=True)


async def run() -> None:
	pool = json.loads(POOL.read_text(encoding="utf-8"))
	done = {(r["profile"], r["seed"], r["arm"]) for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())} if OUT.exists() else set()
	for seed in SEEDS:
		for profile in SET:
			for arm in ARMS:
				if (profile, seed, arm) in done:
					continue
				record = await run_arm(profile, seed, arm, pool)
				with OUT.open("a", encoding="utf-8") as handle:
					handle.write(json.dumps(record, ensure_ascii=False) + "\n")
				print(profile, seed, arm, record["sessions"], record["immediate"], record["delayed"], flush=True)


def report() -> None:
	rows = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()]
	by = {(r["profile"], r["seed"], r["arm"]): r for r in rows}
	learners = sorted({(p, s) for p, s, _ in by if all((p, s, a) in by for a in ARMS)})
	rng = random.Random(0)

	def mean(values):
		return sum(values) / len(values)

	def ci(diffs):
		boots = sorted(mean([rng.choice(diffs) for _ in diffs]) for _ in range(5000))
		return mean(diffs), boots[125], boots[4875]

	lines = [f"# Mô phỏng người học nhiều ngày trên pipeline thật ({len(learners)} người học x {len(ARMS)} nhánh, {DAYS} ngày)", "",
		"| Nhánh | Số buổi TB | Lỗi sinh đề | Điểm kiểm tra ngay | Điểm kiểm tra trễ 3 ngày | Câu nhắm đúng khái niệm yếu | Số khái niệm yếu đã luyện (/số lỗi của hồ sơ) | Giây mỗi đề |", "|---|---|---|---|---|---|---|---|"]
	for arm in ARMS:
		runs = [by[(p, s, arm)] for p, s in learners]
		asked = [t for r in runs for d in r["days"] for t in d.get("targets", [])]
		seconds = [d["seconds"] for r in runs for d in r["days"] if d.get("score") is not None]
		lines.append(f"| {arm} | {mean([r['sessions'] for r in runs]):.1f} | {sum(r['failed'] for r in runs)} | {mean([r['immediate'] for r in runs]):.3f} | {mean([r['delayed'] for r in runs]):.3f} | "
			+ (f"{sum(t is not None for t in asked) / len(asked):.0%}" if asked else "-") + f" | {mean([sum(c > 0 for c in r['practice']) for r in runs]):.1f} | " + (f"{mean(seconds):.1f}" if seconds else "-") + " |")
	lines += ["", "Chênh điểm kiểm tra trễ theo cặp (cùng người học), trung bình [khoảng tin cậy bootstrap 95%]:", ""]
	for a, b in (("mastery", "adaptive"), ("mastery", "random"), ("mastery", "generic"), ("mastery", "none"), ("rest", "adaptive"), ("adaptive", "none"), ("adaptive", "generic"), ("adaptive", "random"), ("random", "generic"), ("generic", "none")):
		mean_diff, low, high = ci([by[(p, s, a)]["delayed"] - by[(p, s, b)]["delayed"] for p, s in learners])
		wins = sum(by[(p, s, a)]["delayed"] > by[(p, s, b)]["delayed"] for p, s in learners)
		lines.append(f"- {a} − {b}: {mean_diff:+.3f} [{low:+.3f}, {high:+.3f}], {a} hơn ở {wins}/{len(learners)} người học")
	lines += ["", "Độ thuần thục TB (mọi khái niệm yếu) theo ngày:", "", "| Ngày | " + " | ".join(ARMS) + " |", "|---|" + "---|" * len(ARMS)]
	for day in (0, 3, 6, 9, DAYS - 1):
		lines.append(f"| {day} | " + " | ".join(f"{mean([by[(p, s, arm)]['days'][day]['mean_m'] for p, s in learners]):.3f}" for arm in ARMS) + " |")
	(lib.RESULTS_DIR / f"learner_sim{SUFFIX}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
	print("\n".join(lines))


if __name__ == "__main__":
	{"pool": lambda: asyncio.run(make_pool()), "run": lambda: asyncio.run(run()), "report": report}[sys.argv[1]]()
