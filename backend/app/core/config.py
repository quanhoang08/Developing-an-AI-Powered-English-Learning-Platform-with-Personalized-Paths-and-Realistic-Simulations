from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# Tập trung toàn bộ cấu hình runtime của backend vào một object duy nhất.
# Pydantic Settings tự đọc biến môi trường và backend/.env, đồng thời kiểm tra kiểu dữ liệu.
class Settings(BaseSettings):
	# Mỗi thuộc tính = một biến môi trường cùng tên (không phân biệt hoa/thường); thiếu thì dùng giá trị mặc định.
	# Alias: ENV/ENVIRONMENT -> environment, SECRET_KEY/JWT_SECRET_KEY -> secret_key.
	app_name: str = "Lumina API"
	environment: str = Field(default="development", validation_alias=AliasChoices("ENV", "ENVIRONMENT"))
	debug: bool = False
	secret_key: str = Field(
		default="development-only-change-this-secret-key",
		validation_alias=AliasChoices("SECRET_KEY", "JWT_SECRET_KEY"),
	)
	access_token_expire_minutes: int = 30
	# Email qua Brevo HTTP API (không dùng SMTP vì nhiều host chặn cổng SMTP). BREVO_API_KEY rỗng -> chỉ log mã (dev).
	# MAIL_FROM_EMAIL phải là sender đã xác minh trong Brevo.
	brevo_api_key: str = ""
	# SMTP (vd. Gmail + App Password): SMTP_USER và SMTP_PASSWORD đều có -> dùng SMTP, bỏ qua Brevo.
	smtp_host: str = "smtp.gmail.com"
	smtp_port: int = 587
	smtp_user: str = ""
	smtp_password: str = ""
	mail_from_email: str = "no-reply@lumina.local"
	mail_from_name: str = "Lumina"
	# True (production): chưa xác minh email thì không đăng nhập được.
	require_email_verification: bool = False
	# OAuth Client ID (Web) của Google Cloud để "Continue with Google"; rỗng = ẩn nút, chỉ còn email/mật khẩu.
	google_client_id: str = ""
	# True: địa chỉ @gmail.com bắt buộc đăng ký/đăng nhập bằng Google (Google xác minh chủ email). False để test bằng mật khẩu.
	require_google_for_gmail: bool = False
	# Số request/phút/IP cho mỗi endpoint /auth/*; 0 = tắt (production đặt ~20).
	auth_rate_limit_per_minute: int = 0
	refresh_token_expire_days: int = 30
	# Độ lệch UTC (giờ) dùng để xác định "ngày học" của streak; mặc định UTC+7 (Việt Nam).
	study_utc_offset_hours: int = Field(
		default=7, validation_alias=AliasChoices("STUDY_UTC_OFFSET_HOURS")
	)
	storage_documents_dir: str = "storage/documents"
	storage_video_dir: str = "storage/videos"
	storage_audio_dir: str = Field(
		default="storage/audio", validation_alias=AliasChoices("STORAGE_AUDIO_DIR")
	)
	cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
	database_url: str = (
		"postgresql+psycopg://lumina_user:changeme_use_a_strong_password"
		"@localhost:5432/lumina_db"
	)
	database_url_sync: str = (
		"postgresql+psycopg://lumina_user:changeme_use_a_strong_password"
		"@localhost:5432/lumina_db"
	)
	google_api_key: str = Field(default="", validation_alias=AliasChoices("GOOGLE_API_KEY"))
	gemini_model_name: str = Field(
		default="gemini-3.6-flash", validation_alias=AliasChoices("GEMINI_MODEL_NAME")
	)
	gemini_temperature: float = Field(
		default=0.7, validation_alias=AliasChoices("GEMINI_TEMPERATURE")
	)
	gemini_max_output_tokens: int = Field(
		default=4096, validation_alias=AliasChoices("GEMINI_MAX_OUTPUT_TOKENS")
	)
	# Model Gemini Live (audio vào/ra theo luồng) cho gọi thoại 2 chiều — xem live_call_service.
	gemini_live_model: str = Field(
		default="models/gemini-2.5-flash-native-audio-latest",
		validation_alias=AliasChoices("GEMINI_LIVE_MODEL"),
	)
	# Gọi thoại chạy hoàn toàn local (chọn "ollama" ở tab Live call): STT faster-whisper + Ollama + TTS Piper,
	# cả hai chạy trên CPU để không tranh VRAM với Ollama. Model tải lần đầu vào local_models_dir (đã mount,
	# không mất khi rebuild container).
	local_models_dir: str = Field(default="storage/models", validation_alias=AliasChoices("LOCAL_MODELS_DIR"))
	whisper_model_name: str = Field(default="small.en", validation_alias=AliasChoices("WHISPER_MODEL_NAME"))
	# STT riêng cho gọi thoại (F22). Trên giọng tổng hợp base.en nhanh hơn 3,6 lần (0,43s so với 1,57s) và đúng ngang small.en, nhưng
	# trên 34 câu giọng thật của người học Việt small.en đúng hơn rõ ("hang out with my friends, get the local food" so với "my fang,
	# hit the rock ball foot"), đổi lại chậm hơn ~0,8s (trung vị 1,26s so với 0,46s, temperature=0). Phụ đề trực tiếp dùng whisper_model_name.
	whisper_call_model_name: str = Field(default="small.en", validation_alias=AliasChoices("WHISPER_CALL_MODEL_NAME"))
	# Gọi thoại: câu nhận dạng có avg_logprob thấp nhất dưới ngưỡng này thì AI xin nói lại thay vì đoán. Hiệu chuẩn trên 34 câu giọng
	# thật (small.en, temperature=0, tôi tự đọc đúng/sai nên chỉ là ước lượng): câu đúng nằm -0,37..-0,68, vùng -0,8..-1,0 gần như
	# toàn câu sai; -1,0 (ngưỡng mặc định của Whisper) chỉ bắt 6/34, -0,8 bắt khoảng 11/34. Xem cột logprob trong call_audio_debug_dir/index.tsv.
	call_stt_min_logprob: float = Field(default=-0.8, validation_alias=AliasChoices("CALL_STT_MIN_LOGPROB"))
	# Khác rỗng: lưu mỗi câu người học nói (WAV 16kHz) + index.tsv (file, model, logprob, text) để so sánh model STT trên giọng thật.
	# Mặc định tắt vì là giọng người dùng; bật bằng biến môi trường (docker-compose.yml bật cho máy dev, thư mục không được commit).
	call_audio_debug_dir: str = Field(default="", validation_alias=AliasChoices("CALL_AUDIO_DEBUG_DIR"))
	piper_voice: str = Field(default="en_US-lessac-medium", validation_alias=AliasChoices("PIPER_VOICE"))
	# Phụ đề trực tiếp (caption_service): có SONIOX_API_KEY thì dùng Soniox (STT + dịch real-time), không thì tự
	# chạy local (whisper + Ollama). Để trống = luôn local; Soniox lỗi giữa chừng cũng tự lùi về local.
	soniox_api_key: str = Field(default="", validation_alias=AliasChoices("SONIOX_API_KEY"))
	soniox_model: str = Field(default="stt-rt-v5", validation_alias=AliasChoices("SONIOX_MODEL"))
	gemini_embedding_model: str = Field(
		default="models/gemini-embedding-001",
		validation_alias=AliasChoices("GEMINI_EMBEDDING_MODEL"),
	)

	# LLM provider mac dinh cho writing/reading (tao de, cham diem, sua bai) --
	# "gemini" hoac "ollama". Chat (Notebook RAG) co provider rieng theo tung request,
	# mac dinh gemini, khong phu thuoc bien nay (xem llm_service.answer_grounded_question).
	llm_provider: str = Field(default="ollama", validation_alias=AliasChoices("LLM_PROVIDER"))
	ollama_base_url: str = Field(
		default="http://localhost:11434", validation_alias=AliasChoices("OLLAMA_BASE_URL")
	)
	ollama_model_name: str = Field(
		default="qwen2.5:7b-instruct-q4_K_M", validation_alias=AliasChoices("OLLAMA_MODEL_NAME")
	)
	# Model riêng cho các tác vụ CHẤM điểm (vd chấm câu đặt với từ vựng): benchmark 9 câu cho thấy
	# llama3.1:8b nhận ra câu vô nghĩa mà qwen2.5:7b bỏ sót. Chưa pull thì tự lùi về ollama_model_name.
	ollama_judge_model_name: str = Field(
		default="llama3.1:8b", validation_alias=AliasChoices("OLLAMA_JUDGE_MODEL_NAME")
	)
	# Chấm bài Writing (grade_open_essay): nemotron-3.5-bolt e2b ngang lumina-writing-qwen cũ về chất lượng trên 12 bài tự soạn
	# (Spearman 0,97, tăng nghiêm ngặt 9/9, CEFR đúng 53%) nhưng nhanh gấp đôi (6,7 so với 14,1 s/bài); xem
	# experiments/results/writing_eval.md. Chưa đo trên bài thật BEA-2019 (model cũ chỉ 0,37, docs/thuc_nghiem_bo_sung.md): chưa đủ
	# bằng chứng để coi là model chấm tốt. Dùng model gốc, không tạo Modelfile riêng. Chưa pull thì tự lùi về ollama_model_name.
	ollama_writing_model_name: str = Field(
		default="nemotron-3.5-bolt:e2b-q4_K_M", validation_alias=AliasChoices("OLLAMA_WRITING_MODEL_NAME")
	)
	# Model tùy biến (Modelfile num_ctx 2048, nhanh hơn 20-30% trên GPU 6GB) cho sinh/giải đề TOEIC và viết truyện, tạo bằng
	# `python modelfiles/create_models.py`. Chưa tạo thì tự lùi về ollama_judge_model_name / ollama_model_name.
	ollama_toeic_model_name: str = Field(
		default="lumina-toeic-llama", validation_alias=AliasChoices("OLLAMA_TOEIC_MODEL_NAME")
	)
	# Cửa sổ ngữ cảnh gửi kèm MỌI lời gọi Ollama. Không đặt thì nemotron mặc định 65536 trong khi RAG đặt 4096: Ollama coi là hai cấu hình
	# khác nhau và nạp lại model liên tục khi nhiều người dùng cùng lúc (đo bằng /api/ps: ctx đổi 4096 <-> 65536, RAG chậm 23-36 s).
	ollama_num_ctx: int = Field(default=4096, validation_alias=AliasChoices("OLLAMA_NUM_CTX"))
	# Tra từ (nghĩa VI + CEFR): nemotron-3.5-bolt e2b đo top1 95% so với 79% của qwen2.5:7b, nhanh hơn, nằm gọn GPU 6GB
	# (experiments/results/small_model.md). Chưa pull thì tự lùi về ollama_model_name.
	ollama_lookup_model_name: str = Field(
		default="nemotron-3.5-bolt:e2b-q4_K_M", validation_alias=AliasChoices("OLLAMA_LOOKUP_MODEL_NAME")
	)
	# Model nhanh cho các tác vụ SINH bài (truyện, bài đọc, câu hỏi, đề IELTS...): nemotron-3.5-bolt e2b thay lumina-fast-gemma vì dùng chung
	# model với tra từ/RAG/Writing (không phải đổi model giữa các lời gọi) và đo tốt hơn: câu hỏi nghe đồng thuận solver 98% so với 84%,
	# nhanh hơn (20,9 so với 28,5 s); quiz thích ứng (bật suy luận) 100% đề hợp lệ so với 65%, 18,2 so với 22,1 s
	# (experiments/results/item_quality_nemotron.md, small_model.md). Chưa pull thì tự lùi về ollama_model_name.
	ollama_fast_model_name: str = Field(
		default="nemotron-3.5-bolt:e2b-q4_K_M", validation_alias=AliasChoices("OLLAMA_FAST_MODEL_NAME")
	)
	# Gọi thoại local (F22): llama3.1:8b làm theo luật "không bình luận tên riêng, chỉ hỏi lại" tốt hơn qwen2.5:7b (6 câu bịa:
	# 3/6 trả lời sạch so với 1/6). `lumina-call` (llama + few-shot, create_models.py) đo kém hơn: hay đoán thêm chi tiết.
	# llama3.2:3b nhanh hơn ~0,9s/lượt (4,1s so với 5,0s) nhưng hay bình luận, suy đoán và nói quá 2 câu về nơi bịa: không dùng.
	# Chưa pull thì cuộc gọi tự lùi về ollama_model_name.
	ollama_call_model_name: str = Field(
		default="llama3.1:8b", validation_alias=AliasChoices("OLLAMA_CALL_MODEL_NAME")
	)
	ollama_temperature: float = Field(
		default=0.7, validation_alias=AliasChoices("OLLAMA_TEMPERATURE")
	)
	# Model Ollama tùy biến (Modelfile: SYSTEM + tham số cố định) dành riêng cho RAG chat bám tài liệu —
	# tạo bằng `python modelfiles/create_models.py`. Chưa tạo thì tự lùi về ollama_model_name.
	ollama_rag_model_name: str = Field(
		default="nemotron-3.5-bolt:e2b-q4_K_M", validation_alias=AliasChoices("OLLAMA_RAG_MODEL_NAME")
	)

	# Rerank sau truy hồi (experiments/results/large_store.md, mục 7.9): lấy `rag_rerank_candidates` đoạn gần nhất bằng pgvector, nemotron chấm 0-10 từng đoạn,
	# giữ `rag_rerank_top_k` đoạn điểm cao. Đo trên kho 271 đoạn có nhiễu: đúng end-to-end +23,7 điểm % với câu hỏi diễn đạt lại, đổi lại thêm ~3,5-4 s/câu.
	# 20 ứng viên chỉ thêm ~1-5 điểm % (khoảng tin cậy chứa 0) mà chậm gấp đôi nên giữ 10. Chỉ áp dụng khi trả lời bằng model local (ollama).
	# Mặc định TẮT: đo qua API thật cho thấy chat chậm 0,6 → 3,8 s (1 người) và 1,1 → 9,2 s (3 người cùng lúc). Bật bằng RAG_RERANK_ENABLED=true.
	rag_rerank_enabled: bool = Field(default=False, validation_alias=AliasChoices("RAG_RERANK_ENABLED"))
	rag_rerank_candidates: int = Field(default=10, validation_alias=AliasChoices("RAG_RERANK_CANDIDATES"))
	rag_rerank_top_k: int = Field(default=3, validation_alias=AliasChoices("RAG_RERANK_TOP_K"))

	# Embedding cho RAG: "ollama" (bge-m3 local, đa ngữ, 1024 chiều → cột embedding_local) hoặc
	# "gemini" (cloud, 768 chiều → cột embedding). Chọn theo thực nghiệm experiments/run_retrieval.py.
	embedding_provider: str = Field(default="ollama", validation_alias=AliasChoices("EMBEDDING_PROVIDER"))
	ollama_embedding_model: str = Field(
		default="bge-m3", validation_alias=AliasChoices("OLLAMA_EMBEDDING_MODEL")
	)

	# Chunking cho RAG (xem app/utils/chunking.py): chia theo câu, ~120 từ/chunk, chồng lấp 1 câu.
	chunk_strategy: str = Field(default="sentence", validation_alias=AliasChoices("CHUNK_STRATEGY"))
	chunk_max_words: int = Field(default=120, validation_alias=AliasChoices("CHUNK_MAX_WORDS"))
	chunk_overlap_sentences: int = Field(default=1, validation_alias=AliasChoices("CHUNK_OVERLAP_SENTENCES"))
	# Azure Speech/ElevenLabs: speech_service kiểm tra key rỗng để raise SpeechServiceError rõ ràng thay vì lỗi SDK mơ hồ.
	azure_speech_key: str = Field(default="", validation_alias=AliasChoices("AZURE_SPEECH_KEY"))
	azure_speech_region: str = Field(
		default="southeastasia", validation_alias=AliasChoices("AZURE_SPEECH_REGION")
	)
	azure_speech_default_voice: str = Field(
		default="en-US-AvaMultilingualNeural",
		validation_alias=AliasChoices("AZURE_SPEECH_DEFAULT_VOICE"),
	)
	elevenlabs_api_key: str = Field(
		default="", validation_alias=AliasChoices("ELEVENLABS_API_KEY")
	)

	# Cho phép đọc file .env nhưng bỏ qua các biến dành riêng cho dịch vụ khác.
	model_config = SettingsConfigDict(
		env_file=".env",
		env_file_encoding="utf-8",
		extra="ignore",
	)


@lru_cache
def get_settings() -> Settings:
	# Điểm truy cập cấu hình duy nhất: nạp 1 lần (lru_cache), chuẩn hoá URL DB, và chặn khởi động nếu cấu hình production không an toàn.
	# Cache settings để mọi module dùng cùng một cấu hình trong suốt vòng đời process.
	settings = Settings()
	# Nhiều nhà cung cấp Postgres cấp URL dạng postgres:// hoặc postgresql://; SQLAlchemy cần chỉ rõ driver psycopg.
	for field in ("database_url", "database_url_sync"):
		url = getattr(settings, field)
		for prefix in ("postgres://", "postgresql://"):
			if url.startswith(prefix):
				setattr(settings, field, "postgresql+psycopg://" + url[len(prefix):])
	# Secret mặc định nằm trong mã nguồn công khai -> ai cũng ký được JWT giả. Chặn khởi động ở production.
	if settings.environment == "production" and settings.secret_key.startswith("development-only"):
		raise RuntimeError("SECRET_KEY phải được đặt khi ENV=production")
	return settings
