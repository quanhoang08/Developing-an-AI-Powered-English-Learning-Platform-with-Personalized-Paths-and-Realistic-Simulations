// Giọng đọc tự nhiên cho mọi màn hình: gọi server (Kokoro, cache đĩa) thay vì speechSynthesis của trình duyệt (giọng máy, tuỳ máy,
// lần đầu hay trễ 1-3s). Server lỗi/chưa tải xong model thì rơi về speechSynthesis để vẫn có tiếng.
import { fetchAudioObjectUrl } from "./api";

export type SpeechVoice = "female" | "male";

const cache = new Map<string, Promise<string | null>>();
let current: HTMLAudioElement | null = null;
let token = 0;

const keyOf = (text: string, voice?: SpeechVoice) => `${voice ?? ""}|${text}`;

// Tải (hoặc lấy lại từ cache) âm thanh của `text`; null nếu server không đọc được.
export function loadSpeech(text: string, voice?: SpeechVoice): Promise<string | null> {
  const key = keyOf(text, voice);
  let pending = cache.get(key);
  if (!pending) {
    const query = `text=${encodeURIComponent(text)}${voice ? `&voice=${voice}` : ""}`;
    pending = fetchAudioObjectUrl(`/api/tts?${query}`).catch(() => {
      cache.delete(key); // lần sau thử lại
      return null;
    });
    cache.set(key, pending);
  }
  return pending;
}

// Tải trước tuần tự (server đọc từng câu một) để lúc bấm Play không phải chờ. Trả hàm huỷ.
export function prefetchSpeech(texts: Array<{ text: string; voice?: SpeechVoice }>): () => void {
  let alive = true;
  void (async () => {
    for (const item of texts) {
      if (!alive) return;
      await loadSpeech(item.text, item.voice);
    }
  })();
  return () => {
    alive = false;
  };
}

export function stopSpeech(): void {
  token++;
  current?.pause();
  current = null;
  window.speechSynthesis?.cancel();
}

function speakWithBrowser(text: string): void {
  if (!("speechSynthesis" in window)) return;
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "en-US";
  const voices = window.speechSynthesis.getVoices().filter((v) => v.lang.startsWith("en"));
  utterance.voice = voices.find((v) => v.localService) ?? voices[0] ?? null; // giọng cài sẵn phát ngay, giọng online thì trễ
  window.speechSynthesis.speak(utterance);
}

// Đọc `text`. Bấm câu khác trong lúc đang chờ thì câu cũ bị bỏ (token), không phát chồng lên nhau.
export async function speak(text: string, voice?: SpeechVoice, rate = 1): Promise<void> {
  stopSpeech();
  const mine = token;
  const url = await loadSpeech(text, voice);
  if (mine !== token) return;
  if (!url) return speakWithBrowser(text);
  const audio = new Audio(url);
  audio.playbackRate = rate; // đổi tốc độ nghe (giữ nguyên cao độ), không cần sinh lại âm thanh
  current = audio;
  audio.play().catch(() => speakWithBrowser(text));
}

// Rời trang: dừng tiếng đang phát và giải phóng blob (gọi từ cleanup của component dùng prefetch lớn như ToeicPanel).
export function releaseSpeechCache(): void {
  stopSpeech();
  cache.forEach((pending) => void pending.then((url) => url && URL.revokeObjectURL(url)));
  cache.clear();
}
