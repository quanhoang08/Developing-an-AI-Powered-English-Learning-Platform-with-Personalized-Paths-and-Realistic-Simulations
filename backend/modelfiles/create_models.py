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

from app.utils.rag_rules import FEW_SHOT, PARAMETERS, REFUSAL_EN, REFUSAL_VI, SYSTEM_PROMPT  # noqa: E402,F401

# (model gốc, tên model tùy biến)
MODELS = [
	("llama3.1:8b", "lumina-rag-llama"),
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
