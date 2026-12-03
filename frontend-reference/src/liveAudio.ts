// Âm thanh cho gọi thoại 2 chiều (Gemini Live): thu micro liên tục thành PCM16 16kHz gửi theo luồng,
// và phát nối tiếp các mẩu PCM16 24kHz Gemini trả về (dừng ngay được khi người học nói chen).
import { downsample } from "./wavRecorder";

const INPUT_RATE = 16000;
const OUTPUT_RATE = 24000;

type AudioContextCtor = typeof AudioContext;
const AudioContextClass = (): AudioContextCtor =>
  window.AudioContext || (window as unknown as { webkitAudioContext: AudioContextCtor }).webkitAudioContext;

export function floatToPcm16(samples: Float32Array): ArrayBuffer {
  const out = new Int16Array(samples.length);
  for (let index = 0; index < samples.length; index++) {
    const clamped = Math.max(-1, Math.min(1, samples[index]));
    out[index] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
  }
  return out.buffer;
}

export function pcm16ToFloat(buffer: ArrayBuffer): Float32Array {
  const input = new Int16Array(buffer);
  const out = new Float32Array(input.length);
  for (let index = 0; index < input.length; index++) out[index] = input[index] / 0x8000;
  return out;
}

export interface LiveMic {
  stop: () => void;
}

// Cùng cách thu với wavRecorder (ScriptProcessor), nhưng đẩy từng mẩu ~128ms đi ngay thay vì gom lại.
// echoCancellation mặc định bật: không có nó, giọng AI lọt lại vào mic và Gemini tưởng người học đang nói chen.
// Phụ đề trực tiếp tắt nó để cổng chống vọng ở server (echo_gate) tự quyết, vì trình duyệt không biết loa đang phát gì ở tab khác.
export interface MicOptions {
  // Mức âm 0..1 (RMS) của từng mẩu ~128ms, để UI hiện thanh mức mic và báo "không nghe thấy bạn".
  onLevel?: (rms: number) => void;
  // Trả true khi loa đang phát giọng AI: mẩu mic nhỏ hơn ECHO_GATE_RMS lúc đó được coi là tiếng vọng và thay bằng im lặng,
  // người học nói to/gần mic vẫn lọt qua để ngắt lời. Không có cổng này, tiếng AI dội lại mic bị Gemini nhận nhầm là lời người học.
  suppressEcho?: () => boolean;
}

const ECHO_GATE_RMS = 0.04;

export async function startLiveMic(
  onChunk: (pcm: ArrayBuffer) => void,
  echoCancellation = true,
  options: MicOptions = {},
): Promise<LiveMic> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation, noiseSuppression: true, autoGainControl: true },
  });
  return captureStream(stream, onChunk, options);
}

// Âm thanh của tab/cửa sổ/màn hình người học chọn để chia sẻ (video đang phát...). Trình duyệt bắt buộc xin cả video
// nên bỏ luôn track video; nếu người học không tick "chia sẻ âm thanh" thì báo lỗi thay vì im lặng.
export async function startSystemAudio(onChunk: (pcm: ArrayBuffer) => void, onEnded?: () => void): Promise<LiveMic> {
  const display = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
  display.getVideoTracks().forEach((track) => track.stop());
  const audioTracks = display.getAudioTracks();
  if (audioTracks.length === 0) throw new Error("no_system_audio");
  audioTracks[0].onended = () => onEnded?.();
  return captureStream(new MediaStream(audioTracks), onChunk);
}

// Phụ đề trực tiếp ghép 2 nguồn vào 1 socket: byte đầu = nguồn (0 mic, 1 âm thanh hệ thống).
export function tagSource(source: 0 | 1, pcm: ArrayBuffer): ArrayBuffer {
  const out = new Uint8Array(pcm.byteLength + 1);
  out[0] = source;
  out.set(new Uint8Array(pcm), 1);
  return out.buffer;
}

async function captureStream(stream: MediaStream, onChunk: (pcm: ArrayBuffer) => void, options: MicOptions = {}): Promise<LiveMic> {
  const Ctor = AudioContextClass();
  const context = new Ctor({ sampleRate: INPUT_RATE });
  const source = context.createMediaStreamSource(stream);
  const processor = context.createScriptProcessor(2048, 1, 1);
  processor.onaudioprocess = (event) => {
    let samples = downsample(new Float32Array(event.inputBuffer.getChannelData(0)), context.sampleRate);
    let sum = 0;
    for (let index = 0; index < samples.length; index++) sum += samples[index] * samples[index];
    const rms = Math.sqrt(sum / (samples.length || 1));
    options.onLevel?.(rms);
    if (options.suppressEcho?.() && rms < ECHO_GATE_RMS) samples = new Float32Array(samples.length);
    onChunk(floatToPcm16(samples));
  };
  source.connect(processor);
  processor.connect(context.destination);
  if (context.state === "suspended") await context.resume().catch(() => undefined);
  return {
    stop: () => {
      processor.onaudioprocess = null;
      processor.disconnect();
      source.disconnect();
      stream.getTracks().forEach((track) => track.stop());
      void context.close();
    },
  };
}

export class PcmPlayer {
  private context: AudioContext;
  private analyser: AnalyserNode;
  private samples = new Uint8Array(512);
  private nextStart = 0;
  private sources = new Set<AudioBufferSourceNode>();

  constructor() {
    const Ctor = AudioContextClass();
    this.context = new Ctor({ sampleRate: OUTPUT_RATE });
    this.analyser = this.context.createAnalyser();
    this.analyser.fftSize = this.samples.length;
    this.analyser.connect(this.context.destination);
  }

  // Gọi trong thao tác click để trình duyệt cho phép phát âm thanh (chính sách autoplay).
  resume(): Promise<void> {
    return this.context.resume().catch(() => undefined);
  }

  play(pcm: ArrayBuffer): void {
    const data = pcm16ToFloat(pcm);
    if (data.length === 0) return;
    const buffer = this.context.createBuffer(1, data.length, OUTPUT_RATE);
    buffer.copyToChannel(data, 0);
    const source = this.context.createBufferSource();
    source.buffer = buffer;
    source.connect(this.analyser);
    // Xếp nối đuôi mẩu trước; đệm 50ms ở mẩu đầu để mạng chập chờn không làm giọng bị vấp.
    const startAt = Math.max(this.context.currentTime + 0.05, this.nextStart);
    source.start(startAt);
    this.nextStart = startAt + buffer.duration;
    this.sources.add(source);
    source.onended = () => this.sources.delete(source);
  }

  // Người học nói chen (Gemini báo "interrupted"): bỏ toàn bộ phần giọng AI đang chờ phát.
  interrupt(): void {
    this.sources.forEach((source) => {
      source.onended = null;
      source.stop();
    });
    this.sources.clear();
    this.nextStart = 0;
  }

  get speaking(): boolean {
    return this.sources.size > 0;
  }

  // Biên độ 0..1 hiện tại cho mèo nhép miệng (giống SpeakingView).
  level(): number {
    this.analyser.getByteTimeDomainData(this.samples);
    let sum = 0;
    for (let index = 0; index < this.samples.length; index++) {
      const centered = (this.samples[index] - 128) / 128;
      sum += centered * centered;
    }
    return Math.min(1, Math.sqrt(sum / this.samples.length) * 6);
  }

  close(): void {
    this.interrupt();
    void this.context.close();
  }
}
