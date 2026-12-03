# Hàm thuần trích text từ .docx/.doc/.pdf và chia chunk — không đụng DB/network, dễ unit test riêng.
import io
import re
import subprocess
from pathlib import Path

from docx import Document as DocxDocument
from PIL import Image, ImageOps
from pypdf import PdfReader

from app.utils.chunking import chunk_document

# ~120 từ/chunk theo thực nghiệm experiments/run_retrieval.py: chunk 60 từ mất ngữ cảnh, 200+ từ
# làm loãng embedding; chia theo câu + chồng lấp giữ trọn bằng chứng (coverage 1.0 ở mọi cỡ).
DEFAULT_CHUNK_WORDS = 120


def extract_docx_text(path: str) -> str:
	"""Trích toàn bộ text từ file .docx (theo thứ tự paragraph, bỏ paragraph rỗng)."""
	document = DocxDocument(path)
	paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs]
	return "\n".join(paragraph for paragraph in paragraphs if paragraph)


def _tesseract(data: bytes, *args: str) -> str:
	result = subprocess.run(
		["tesseract", "stdin", "stdout", *args], input=data, capture_output=True, timeout=120, check=True
	)
	return result.stdout.decode("utf-8", errors="ignore").strip()


def _prepare_scan(data: bytes) -> bytes:
	"""Chuẩn hóa ảnh chụp/scan: theo EXIF, xám + tăng tương phản, xoay đúng chiều theo OSD của tesseract.

	Ảnh chụp điện thoại hay bị ngược/nghiêng 90-180° -> OCR ra rác nếu không xoay trước.
	"""
	image = ImageOps.autocontrast(ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("L"))
	buffer = io.BytesIO()
	image.save(buffer, format="PNG")
	try:
		osd = _tesseract(buffer.getvalue(), "--psm", "0")
		match = re.search(r"Rotate:\s*(\d+)", osd)
		angle = int(match.group(1)) if match else 0
	except (OSError, subprocess.SubprocessError):
		angle = 0  # OSD fail (ảnh ít chữ) -> giữ nguyên chiều
	if angle:
		image = image.rotate(-angle, expand=True)  # OSD báo góc cần xoay theo chiều kim đồng hồ
	# Ảnh điện thoại ~3000px+ làm tesseract kém chính xác; ~2200px cạnh dài cho độ tin cậy cao nhất (đo thực tế).
	image.thumbnail((2200, 2200), Image.LANCZOS)
	buffer = io.BytesIO()
	image.save(buffer, format="PNG")
	return buffer.getvalue()


def _ocr_image(data: bytes) -> str:
	"""OCR 1 ảnh bằng tesseract CLI — Việt là chính, kèm Anh. Lỗi/thiếu tesseract -> chuỗi rỗng."""
	try:
		return _tesseract(_prepare_scan(data), "-l", "vie+eng", "--psm", "4")
	except (OSError, subprocess.SubprocessError):
		return ""


def extract_pdf_text(path: str) -> str:
	"""Trích text từ PDF; trang không có lớp text (PDF scan) thì OCR ảnh nhúng trong trang."""
	texts = []
	for page in PdfReader(path).pages:
		text = (page.extract_text() or "").strip()
		if not text:
			# ponytail: chỉ OCR ảnh nhúng (PDF scan chuẩn), không render trang vector; đủ cho tài liệu scan.
			text = "\n".join(filter(None, (_ocr_image(image.data) for image in page.images)))
		if text:
			texts.append(text)
	return "\n".join(texts)


def extract_doc_text(path: str) -> str:
	"""Trích text từ .doc (Word 97-2003) qua antiword — python-docx không đọc được định dạng nhị phân cũ."""
	return subprocess.run(
		["antiword", path], capture_output=True, text=True, check=True, timeout=60
	).stdout.strip()


EXTRACTORS = {".docx": extract_docx_text, ".doc": extract_doc_text, ".pdf": extract_pdf_text}


def extract_text(path: str) -> str:
	"""Chọn hàm trích theo extension; KeyError nếu định dạng không hỗ trợ."""
	return EXTRACTORS[Path(path).suffix.lower()](path)


def chunk_text(text: str, max_words: int = DEFAULT_CHUNK_WORDS) -> list[str]:
	"""Chia text theo câu (có chồng lấp 1 câu) — giữ tên hàm cũ cho code gọi trực tiếp; pipeline ingest
	dùng chunk_document với cấu hình trong Settings (rag_service.ingest_document)."""
	return chunk_document(text, "sentence", max_words, overlap_sentences=1)
