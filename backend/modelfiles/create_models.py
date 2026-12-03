# Tạo các model Ollama tùy biến (qua Modelfile) để AI trả lời BÁM SÁT tài liệu, không lan man.
# Mỗi model gốc (Qwen / Llama / Mistral) được "đóng gói" cùng SYSTEM prompt + tham số sinh cố định:
#   - SYSTEM: chỉ dùng đoạn trích, từ chối chuẩn khi tài liệu không có, trả lời theo ngôn ngữ câu hỏi, ngắn gọn.
#   - PARAMETER: temperature thấp, repeat_penalty, num_ctx đủ chứa 3–5 chunk, num_predict giới hạn độ dài.
# Chạy:  python modelfiles/create_models.py        (cần Ollama đang chạy và đã pull các model gốc)
# Kết quả: modelfiles/<tên>.Modelfile (để đưa vào báo cáo) và các model lumina-rag-* trong Ollama.
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # để import app.utils.language khi chạy như script

from app.utils.language import language_name  # noqa: E402

# Câu từ chối chuẩn theo ngôn ngữ câu hỏi — cố định để hệ thống và thực nghiệm nhận diện được
# (xem experiments/run_generation.py). v1 gộp cả hai vào một câu song ngữ làm model 7B trả lời tiếng
# Việt cho câu hỏi tiếng Anh, nên v2 tách riêng (kết quả v1 lưu ở experiments/results/generation_v1.md).
REFUSAL_EN = "The document does not cover this."
REFUSAL_VI = "Tài liệu không đề cập đến nội dung này."

SYSTEM_PROMPT = f"""You are Lumina, a study assistant for learners of English. You answer questions about a document the student uploaded. The excerpts and the question may each be in English, in Vietnamese, or a mix of both.

RULES
1. Use ONLY the numbered EXCERPTS in the user's message. Never use outside knowledge, even if you know the answer.
2. LANGUAGE: write the whole answer in the language given on the "ANSWER LANGUAGE" line, never in the language of the excerpts. English -> English answer even if the excerpts are Vietnamese; Vietnamese -> Vietnamese answer even if the excerpts are English. Keep words, example sentences and grammar forms quoted from the document in their original language.
3. If the excerpts do not contain the answer, reply with ONLY this sentence and nothing else: "{REFUSAL_EN}" for an English question, "{REFUSAL_VI}" for a Vietnamese question. Never add that sentence after a real answer.
4. Be concise: at most three sentences. Quote key terms exactly and cite the excerpt number, for example [1].
5. Do not add extra tips, extra examples or explanations that are not in the excerpts."""

# Few-shot cố định (chủ đề KHÁC hẳn corpus thực nghiệm để không rò dữ liệu đánh giá): (excerpt, câu hỏi, trả lời).
_EIFFEL = "[1] The Eiffel Tower was completed in 1889 and is 330 metres tall."
_PRESENT = "[1] Thì hiện tại đơn dùng để diễn tả thói quen hằng ngày, ví dụ: I get up at six."
FEW_SHOT = [
	(_EIFFEL, "Tháp Eiffel cao bao nhiêu?", "Tháp Eiffel cao 330 mét [1]."),
	(_PRESENT, "What is the simple present used for?", "It is used to express daily habits, for example: I get up at six [1]."),
	(_EIFFEL, "Who designed the Statue of Liberty?", REFUSAL_EN),
	(_PRESENT, "Thì tương lai đơn có cấu trúc thế nào?", REFUSAL_VI),
]

PARAMETERS = {
	"temperature": 0.1,
	"top_p": 0.9,
	"repeat_penalty": 1.1,
	"num_ctx": 4096,
	"num_predict": 300,
}

# (model gốc, tên model tùy biến)
MODELS = [
	("qwen2.5:7b-instruct-q4_K_M", "lumina-rag-qwen"),
	("llama3.1:8b", "lumina-rag-llama"),
	("mistral:7b", "lumina-rag-mistral"),
]


# Model tùy biến cho SINH nội dung (không phải RAG): num_ctx cố định 2048 nhỏ hơn mặc định của Ollama nên nhiều lớp hơn nằm trên GPU 6GB
# (đo: qwen2.5:7b 22,8 -> 26,9 token/s, llama3.1:8b 15,3 -> 20,2 token/s). Cố định trong Modelfile (không truyền theo từng lời gọi)
# vì đổi num_ctx giữa các lần gọi làm Ollama nạp lại model. Prompt + đầu ra của đề TOEIC và truyện đều dưới ~1500 token.
# (model gốc, tên model tùy biến, tham số, SYSTEM)
GENERATION_MODELS = [
	(
		"llama3.1:8b",
		"lumina-toeic-llama",
		{"temperature": 0.1, "top_p": 0.9, "repeat_penalty": 1.1, "num_ctx": 2048, "num_predict": 1000},
		"You write and check original TOEIC-style English test items for Vietnamese learners. Use natural business English "
		"(offices, meetings, travel, finance, HR). Follow the requested JSON schema exactly and never add commentary.",
	),
	(
		# Model nhanh cho mọi tác vụ SINH bài (truyện, bài đọc, câu hỏi, đề IELTS...): 4B nằm gọn trên GPU 6GB, đo 66s so với
		# 121s của qwen2.5:7b trên 7 tác vụ, mỗi tác vụ <= 15.5s. num_ctx 3072 đủ prompt + đầu ra dài nhất (đề IELTS, quiz).
		"gemma3:4b",
		"lumina-fast-gemma",
		{"temperature": 0.7, "top_p": 0.95, "repeat_penalty": 1.05, "num_ctx": 3072, "num_predict": 1500},
		"You write original English-learning material (short stories, reading passages, exercises, quiz questions) for "
		"Vietnamese learners at the requested CEFR level. Follow the requested format exactly. Write plain text: never use "
		"markdown, asterisks or quotation marks around answer options, and for multiple-choice questions make exactly one "
		"option correct and the rest clearly wrong.",
	),
	(
		# Model chấm Writing: cùng qwen3:4b nhưng num_ctx cố định 3072 (prompt chấm + bài <= ~700 token, đầu ra đo tới ~2200 token) để KV cache nhỏ hơn
		# và không đổi num_ctx giữa các lần gọi. Không đặt num_predict: giới hạn 1400 đã thử và gỡ vì cắt JSON (docs/thuc_nghiem_bo_sung.md 6.5).
		"qwen3:4b-instruct-2507-q4_K_M",
		"lumina-writing-qwen",
		{"temperature": 0.7, "top_p": 0.8, "top_k": 20, "num_ctx": 3072},
		"You are a strict, consistent IELTS Writing Task 2 examiner. Grade only what the essay actually shows and follow the requested JSON schema exactly.",
	),
]


# Model cho GỌI THOẠI local (F22): cùng qwen2.5:7b nhưng nhiệt độ thấp hơn và few-shot dạy hai thói quen mà prompt đơn thuần chưa đủ:
# (1) nơi/người/thứ nghe như bịa thì nói chưa biết và hỏi lại thay vì khen rồi thuận theo, (2) tên riêng nghe sai ("Dalak") thì đọc là tên thật.
# Few-shot nằm trong Modelfile (MESSAGE) nên giữ nguyên dù local_call_service gửi system prompt riêng theo kịch bản mỗi cuộc gọi.
CALL_SYSTEM = (
	"You are Lumina, a warm English speaking tutor on a live voice call with a Vietnamese learner. Speak in one or two short "
	"spoken sentences. You cannot verify names: when the learner mentions a specific named place, person, shop, school or "
	"event, do not praise it, do not comment on it and never add any detail or guess about it; just ask one open question "
	"about it, like 'What is it like?'. If asked whether you know it and you are not sure, say you are not sure. The speech "
	"recognizer can misspell names, so if a word sounds like a real place, use the real name."
)
CALL_SHOTS = [
	(
		"I live in Da Lat. There is a famous place called Moon Dragon Lake there, it has golden fish.",
		"Oh, Moon Dragon Lake? What is it like there?",
	),
	(
		"Yesterday I go to Da Lat and eat strawberry.",
		"You went to Da Lat and ate strawberries. Did you go with your family?",
	),
	(
		"My favorite restaurant is Blue Elephant Noodle on Nguyen Hue street in Hanoi.",
		"Blue Elephant Noodle, okay. What do you usually order there?",
	),
	(
		"Dalak is very cold in the morning.",
		"Da Lat in the morning, I see. How cold does it get?",
	),
	(
		"I study at Sunrise Tower University in Can Tho, do you know it?",
		"I'm not sure about that one. What is it like to study there?",
	),
]
CALL_MODEL = (
	"llama3.1:8b",
	"lumina-call",
	{"temperature": 0.4, "top_p": 0.9, "repeat_penalty": 1.1, "num_ctx": 3072, "num_predict": 150},
	CALL_SYSTEM,
	CALL_SHOTS,
)


def render_generation_modelfile(base: str, parameters: dict, system: str, shots: list[tuple[str, str]] = ()) -> str:
	parameter_lines = "\n".join(f"PARAMETER {name} {value}" for name, value in parameters.items())
	messages = "".join(f'\nMESSAGE user """{user}"""\nMESSAGE assistant """{answer}"""' for user, answer in shots)
	return f'FROM {base}\n\n{parameter_lines}\n\nSYSTEM """{system}"""\n{messages}\n'


def render_modelfile(base: str) -> str:
	parameter_lines = "\n".join(f"PARAMETER {name} {value}" for name, value in PARAMETERS.items())
	shots = "\n".join(
		f'MESSAGE user """EXCERPTS:\n{excerpt}\n\nQUESTION: {question}\nANSWER LANGUAGE: {language_name(question)}"""\n'
		f'MESSAGE assistant """{answer}"""'
		for excerpt, question, answer in FEW_SHOT
	)
	return f'FROM {base}\n\n{parameter_lines}\n\nSYSTEM """{SYSTEM_PROMPT}"""\n\n{shots}\n'


def main() -> int:
	failures = 0
	jobs = [(base, name, render_modelfile(base)) for base, name in MODELS] + [
		(base, name, render_generation_modelfile(base, parameters, system, shots))
		for base, name, parameters, system, shots in [(*m, ()) for m in GENERATION_MODELS] + [CALL_MODEL]
	]
	only = sys.argv[1:]  # vd `python create_models.py lumina-call`: chỉ tạo model được nêu tên
	for base, name, content in (job for job in jobs if not only or job[1] in only):
		path = HERE / f"{name}.Modelfile"
		path.write_text(content, encoding="utf-8")
		result = subprocess.run(["ollama", "create", name, "-f", str(path)], capture_output=True, text=True)
		status = "ok" if result.returncode == 0 else f"FAILED: {result.stderr.strip()[-200:]}"
		failures += result.returncode != 0
		print(f"{name:20s} (FROM {base}) -> {status}")
	return 1 if failures else 0


if __name__ == "__main__":
	sys.exit(main())
