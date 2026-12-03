from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from starlette.concurrency import run_in_threadpool

from app.core.dependencies import get_current_user
from app.models.user import User
from app.services import tts_service

# Giọng đọc tự nhiên (Kokoro, local, cache đĩa) cho mọi màn hình cần nghe mẫu: đề TOEIC, từ vựng, bài đọc, phát âm...
router = APIRouter(prefix="/tts", tags=["tts"])

_VOICES = {"female": tts_service.FEMALE_VOICE, "male": tts_service.MALE_VOICE}


@router.get("")
async def speak(
	text: str = Query(min_length=1, max_length=3000),
	voice: str | None = Query(default=None, pattern="^(female|male)$"),
	current_user: User = Depends(get_current_user),
) -> Response:
	"""voice bỏ trống: hội thoại ("Man: ...", "Woman: ...") tự đổi giọng theo người nói, còn lại giọng nữ."""
	try:
		wav = await run_in_threadpool(tts_service.synthesize_wav, text, _VOICES.get(voice or ""))
	except Exception as error:  # noqa: BLE001 — chưa tải/nạp được model giọng: client tự rơi về speechSynthesis
		raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="tts_unavailable") from error
	return Response(wav, media_type="audio/wav", headers={"Cache-Control": "private, max-age=604800"})
