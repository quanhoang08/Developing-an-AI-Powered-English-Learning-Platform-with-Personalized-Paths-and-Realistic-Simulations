"""Tổng hợp sẵn giọng đọc (Kokoro) cho mọi câu nghe của ngân hàng đề TOEIC, để người học bấm Play là có tiếng ngay.

Part 1: 4 lựa chọn mỗi ảnh; Part 2: câu hỏi + lựa chọn; Part 3/4: cả bài nghe (hội thoại tự đổi giọng nữ/nam). Kết quả nằm trong
cache đĩa của tts_service nên chạy lại chỉ tổng hợp phần mới. Chạy (trong container api), lần đầu tải model ~120MB:
  python -m app.scripts.build_tts_cache
"""
import asyncio

from sqlalchemy import select

from app.database import get_session_factory
from app.models.toeic import ToeicBankUnit
from app.services import toeic_service, tts_service


def _texts(part: int, unit: dict) -> list[str]:
	first = unit["questions"][0]
	if part == 2:
		return [first["prompt"], *first["options"]]
	return [first["passage"]] if part in (3, 4) and first.get("passage") else []


async def collect() -> list[str]:
	texts: list[str] = []
	for item in toeic_service._part1_items().values():
		texts += [item["correct"], *item["wrong"]]
	async with get_session_factory()() as db:
		rows = (await db.execute(select(ToeicBankUnit.part, ToeicBankUnit.unit).where(ToeicBankUnit.part.in_((2, 3, 4)), ToeicBankUnit.disabled.is_(False)))).all()
	for part, unit in rows:
		texts += _texts(part, unit)
	return list(dict.fromkeys(t.strip() for t in texts if t and t.strip()))


async def main() -> None:
	texts = await collect()
	print(f"{len(texts)} đoạn cần đọc", flush=True)
	for number, text in enumerate(texts, 1):
		await asyncio.to_thread(tts_service.synthesize_wav, text)
		if number % 20 == 0 or number == len(texts):
			print(f"  {number}/{len(texts)}", flush=True)


if __name__ == "__main__":
	asyncio.run(main())
