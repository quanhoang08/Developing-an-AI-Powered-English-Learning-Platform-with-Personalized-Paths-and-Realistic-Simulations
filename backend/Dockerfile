FROM python:3.12-slim

WORKDIR /app

# libpq-dev + gcc: cần để build asyncpg/psycopg2 từ source trên 1 số nền tảng.
# ffmpeg: BẮT BUỘC cho pydub (audio_utils.py) — dùng để convert audio client
# gửi lên (webm/mp3) sang PCM WAV 16kHz mono trước khi đưa vào Azure Speech SDK.
# Thiếu ffmpeg thì pydub sẽ raise lỗi "ffmpeg not found" ngay khi gọi convert,
# đây là lỗi rất hay bị bỏ sót khi deploy vì máy dev cá nhân thường đã cài sẵn ffmpeg.
# antiword: trích text file .doc (Word 97-2003) cho Notebook.
# tesseract-ocr (+eng,vie): OCR dự phòng cho PDF scan không có lớp text.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    ffmpeg \
    antiword \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-vie \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Kokoro (giọng đọc tự nhiên, app/services/tts_service.py): gói khai báo numpy>=2 còn langchain-community ghim numpy<2 nên
# pip từ chối giải trong requirements.txt. Đã chạy thử với numpy 1.26 và không lỗi, nên cài --no-deps; model tải lần đầu khi dùng.
RUN pip install --no-cache-dir --no-deps kokoro-onnx==0.6.1 \
    && pip install --no-cache-dir espeakng-loader==0.2.4 phonemizer==3.6.0

COPY . .

# Đảm bảo thư mục lưu file tồn tại kể cả khi volume chưa mount lần đầu
RUN mkdir -p storage/documents storage/audio

EXPOSE 8000

# Mặc định chạy production (không --reload). docker-compose.yml override
# command này thành có --reload cho môi trường dev.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]