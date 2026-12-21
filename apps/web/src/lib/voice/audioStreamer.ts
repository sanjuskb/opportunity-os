'use client';

export interface VoiceStreamCallbacks {
  onStatusChange?: (status: 'idle' | 'connecting' | 'live' | 'fallback' | 'closed' | 'error') => void;
  onUserTranscript?: (text: string) => void;
  onAiTranscript?: (text: string) => void;
  onToolExecuted?: (toolName: string) => void;
  onTurnComplete?: () => void;
  onSessionPersisted?: (status?: string) => void;
  onError?: (message: string) => void;
}

/**
 * Bidirectional browser Web Audio + WebSocket PCM 16kHz/24kHz controller
 * connecting to FastAPI /api/v1/voice/stream with single-use ticket auth.
 */
export class AudioStreamingService {
  private ws: WebSocket | null = null;
  private mediaStream: MediaStream | null = null;
  private inputAudioContext: AudioContext | null = null;
  private playbackAudioContext: AudioContext | null = null;
  private processorNode: ScriptProcessorNode | null = null;
  private workletNode: AudioWorkletNode | null = null;
  private mutedGainNode: GainNode | null = null;
  private nextPlaybackTime = 0;
  private activeSources: AudioBufferSourceNode[] = [];
  private callbacks: VoiceStreamCallbacks;

  constructor(callbacks: VoiceStreamCallbacks = {}) {
    this.callbacks = callbacks;
  }

  async connect(wsUrl: string, language: string): Promise<boolean> {
    this.callbacks.onStatusChange?.('connecting');
    return new Promise((resolve) => {
      const socket = new WebSocket(wsUrl);
      socket.binaryType = 'arraybuffer';
      this.ws = socket;

      let isLive = false;
      const timer = window.setTimeout(() => {
        if (socket.readyState !== WebSocket.OPEN) {
          socket.close();
          this.callbacks.onStatusChange?.('error');
          resolve(false);
        }
      }, 8000);

      socket.onopen = () => {
        window.clearTimeout(timer);
        socket.send(
          JSON.stringify({
            event: 'session_init',
            language,
            mode: 'live',
          })
        );
      };

      socket.onmessage = (event) => {
        if (typeof event.data !== 'string') return;
        try {
          const msg = JSON.parse(event.data) as Record<string, unknown>;
          const ev = String(msg.event || '');
          if (ev === 'live_connected') {
            isLive = true;
            this.callbacks.onStatusChange?.('live');
            resolve(true);
          } else if (ev === 'session_acknowledged') {
            // Wait briefly for live_connected; otherwise caller uses fallback or text_turn
            window.setTimeout(() => {
              if (!isLive && this.ws?.readyState === WebSocket.OPEN) {
                this.callbacks.onStatusChange?.('fallback');
              }
              resolve(true);
            }, 900);
          } else if (ev === 'live_degraded') {
            if (!isLive) {
              this.callbacks.onStatusChange?.('fallback');
            }
            resolve(true);
          } else if (ev === 'user_transcript' && typeof msg.text === 'string') {
            this.callbacks.onUserTranscript?.(msg.text);
          } else if (ev === 'ai_transcript' && typeof msg.text === 'string') {
            this.callbacks.onAiTranscript?.(msg.text);
          } else if (ev === 'tool_executed' && typeof msg.tool === 'string') {
            this.callbacks.onToolExecuted?.(msg.tool);
          } else if (ev === 'turn_complete') {
            this.callbacks.onTurnComplete?.();
          } else if (ev === 'session_persisted') {
            this.callbacks.onSessionPersisted?.(typeof msg.status === 'string' ? msg.status : undefined);
          } else if (ev === 'audio_delta' && typeof msg.data === 'string') {
            this.playBase64Pcm24k(msg.data);
          } else if (ev === 'playback_cancelled') {
            this.stopPlayback();
          }
        } catch {
          // Ignore non-JSON frames cleanly
        }
      };

      socket.onerror = () => {
        window.clearTimeout(timer);
        this.callbacks.onStatusChange?.('error');
        this.callbacks.onError?.('Voice WebSocket connection failed.');
        resolve(false);
      };

      socket.onclose = () => {
        this.stopMicrophone();
        this.callbacks.onStatusChange?.('closed');
      };
    });
  }

  async startMicrophone(): Promise<void> {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error('Browser microphone API is unavailable.');
    }
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        sampleRate: 16000,
        echoCancellation: true,
        noiseSuppression: true,
      },
    });
    this.mediaStream = stream;

    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new AudioCtx({ sampleRate: 16000 });
    this.inputAudioContext = ctx;
    const source = ctx.createMediaStreamSource(stream);
    // Keep graph active without echoing raw mic input to speakers.
    const mutedGain = ctx.createGain();
    mutedGain.gain.value = 0;
    this.mutedGainNode = mutedGain;

    if (ctx.audioWorklet && typeof AudioWorkletNode !== 'undefined') {
      try {
        await ctx.audioWorklet.addModule('/pcm-worklet-processor.js');
        const worklet = new AudioWorkletNode(ctx, 'pcm-capture-worklet');
        this.workletNode = worklet;
        worklet.port.onmessage = (ev: MessageEvent<Float32Array>) => {
          if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
          const pcm = downsampleToPcm16(ev.data, ctx.sampleRate, 16000);
          if (pcm.byteLength > 0) {
            this.ws.send(pcm.buffer);
          }
        };
        source.connect(worklet);
        worklet.connect(mutedGain);
        mutedGain.connect(ctx.destination);
        return;
      } catch {
        // Gracefully fall back to ScriptProcessorNode below when worklet asset is blocked
      }
    }

    const processor = ctx.createScriptProcessor(4096, 1, 1);
    this.processorNode = processor;

    processor.onaudioprocess = (ev) => {
      if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
      const input = ev.inputBuffer.getChannelData(0);
      const pcm = downsampleToPcm16(input, ctx.sampleRate, 16000);
      if (pcm.byteLength > 0) {
        this.ws.send(pcm.buffer);
      }
    };

    source.connect(processor);
    processor.connect(mutedGain);
    mutedGain.connect(ctx.destination);
  }

  sendTextTurn(text: string, language: string): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
    this.ws.send(
      JSON.stringify({
        event: 'text_turn',
        text,
        language,
      })
    );
  }

  interrupt(): void {
    this.stopPlayback();
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ event: 'interrupted' }));
    }
  }

  stopMicrophone(): void {
    if (this.workletNode) {
      this.workletNode.disconnect();
      this.workletNode = null;
    }
    if (this.processorNode) {
      this.processorNode.disconnect();
      this.processorNode = null;
    }
    if (this.mutedGainNode) {
      this.mutedGainNode.disconnect();
      this.mutedGainNode = null;
    }
    if (this.mediaStream) {
      for (const track of this.mediaStream.getTracks()) {
        track.stop();
      }
      this.mediaStream = null;
    }
    if (this.inputAudioContext) {
      void this.inputAudioContext.close();
      this.inputAudioContext = null;
    }
  }

  disconnect(): void {
    this.stopMicrophone();
    this.stopPlayback();
    const sock = this.ws;
    this.ws = null;
    if (!sock) return;
    if (sock.readyState === WebSocket.OPEN) {
      try {
        sock.send(JSON.stringify({ event: 'end_session' }));
      } catch {
        // Ignore send errors on closing sockets
      }
      window.setTimeout(() => {
        try {
          if (sock.readyState === WebSocket.OPEN || sock.readyState === WebSocket.CONNECTING) {
            sock.close();
          }
        } catch {
          // Ignore already-closed sockets
        }
      }, 150);
      return;
    }
    if (sock.readyState === WebSocket.CONNECTING) {
      sock.close();
    }
  }

  private stopPlayback(): void {
    for (const src of this.activeSources) {
      try {
        src.stop();
      } catch {
        // Ignore already-stopped nodes
      }
    }
    this.activeSources = [];
    this.nextPlaybackTime = 0;
  }

  private playBase64Pcm24k(b64: string): void {
    try {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!this.playbackAudioContext) {
        this.playbackAudioContext = new AudioCtx({ sampleRate: 24000 });
      }
      const ctx = this.playbackAudioContext;
      const binary = window.atob(b64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) {
        bytes[i] = binary.charCodeAt(i);
      }
      const int16 = new Int16Array(bytes.buffer);
      const float32 = new Float32Array(int16.length);
      for (let i = 0; i < int16.length; i++) {
        float32[i] = int16[i] / 32768;
      }
      const audioBuffer = ctx.createBuffer(1, float32.length, 24000);
      audioBuffer.copyToChannel(float32, 0);
      const source = ctx.createBufferSource();
      source.buffer = audioBuffer;
      source.connect(ctx.destination);
      const startAt = Math.max(ctx.currentTime, this.nextPlaybackTime);
      source.start(startAt);
      this.nextPlaybackTime = startAt + audioBuffer.duration;
      this.activeSources.push(source);
      source.onended = () => {
        this.activeSources = this.activeSources.filter((s) => s !== source);
      };
    } catch {
      // Audio playback errors must not break transcript display
    }
  }
}

export function downsampleToPcm16(samples: Float32Array, inputRate: number, targetRate = 16000): Int16Array {
  if (inputRate === targetRate) {
    const out = new Int16Array(samples.length);
    for (let i = 0; i < samples.length; i++) {
      const clamped = Math.max(-1, Math.min(1, samples[i]));
      out[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    }
    return out;
  }
  const ratio = inputRate / targetRate;
  const newLength = Math.floor(samples.length / ratio);
  const out = new Int16Array(newLength);
  for (let i = 0; i < newLength; i++) {
    const idx = Math.min(samples.length - 1, Math.floor(i * ratio));
    const clamped = Math.max(-1, Math.min(1, samples[idx]));
    out[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
  }
  return out;
}

export interface RecordedAudioResult {
  blob: Blob;
  durationSeconds: number;
  mimeType: string;
}

export function describeMicrophoneError(err: unknown): string {
  if (typeof DOMException !== 'undefined' && err instanceof DOMException) {
    if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
      return 'Microphone permission was denied. Allow microphone access in your browser address bar or use the text input below.';
    }
    if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
      return 'No microphone device was detected. Connect a microphone or continue using typed text input.';
    }
    if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
      return 'Your microphone is in use by another application. Close other audio apps or use text input.';
    }
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return 'Microphone access is unavailable in this browser; please use typed input.';
}

export class SarvamAudioRecorder {
  private mediaStream: MediaStream | null = null;
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private startedAt = 0;
  private audioCtx: AudioContext | null = null;
  private levelTimer: number | null = null;
  private resolvedMimeType = 'audio/webm';

  async start(onLevel?: (level: number) => void): Promise<void> {
    if (
      typeof navigator === 'undefined' ||
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === 'undefined'
    ) {
      throw new Error('Browser audio recording is not supported here. Please type your response below.');
    }

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    this.mediaStream = stream;

    const preferredTypes = [
      'audio/webm;codecs=opus',
      'audio/webm',
      'audio/ogg;codecs=opus',
      'audio/mp4',
    ];
    const supported = preferredTypes.find((t) =>
      typeof MediaRecorder.isTypeSupported === 'function' ? MediaRecorder.isTypeSupported(t) : false
    );

    this.chunks = [];
    this.recorder = supported
      ? new MediaRecorder(stream, { mimeType: supported })
      : new MediaRecorder(stream);
    this.resolvedMimeType = this.recorder.mimeType || supported || 'audio/webm';

    this.recorder.ondataavailable = (ev: BlobEvent) => {
      if (ev.data && ev.data.size > 0) {
        this.chunks.push(ev.data);
      }
    };

    if (onLevel) {
      try {
        const AudioCtx =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const ctx = new AudioCtx();
        this.audioCtx = ctx;
        const src = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        src.connect(analyser);
        const data = new Uint8Array(analyser.frequencyBinCount);
        this.levelTimer = window.setInterval(() => {
          analyser.getByteFrequencyData(data);
          let sum = 0;
          for (let i = 0; i < data.length; i++) sum += data[i];
          const avg = sum / Math.max(1, data.length);
          onLevel(Math.min(1, avg / 90));
        }, 120);
      } catch {
        onLevel(0.25);
      }
    }

    this.startedAt = Date.now();
    this.recorder.start(250);
  }

  async stop(): Promise<RecordedAudioResult> {
    const recorder = this.recorder;
    if (!recorder) {
      this.cleanup();
      throw new Error('No active recording found.');
    }

    const blob = await new Promise<Blob>((resolve, reject) => {
      const timeout = window.setTimeout(() => {
        reject(new Error('Audio recording timed out while finalizing.'));
      }, 4000);

      recorder.onstop = () => {
        window.clearTimeout(timeout);
        const merged = new Blob(this.chunks, { type: this.resolvedMimeType });
        resolve(merged);
      };
      recorder.onerror = () => {
        window.clearTimeout(timeout);
        reject(new Error('Browser MediaRecorder failed while stopping capture.'));
      };
      if (recorder.state !== 'inactive') {
        recorder.stop();
      } else {
        window.clearTimeout(timeout);
        resolve(new Blob(this.chunks, { type: this.resolvedMimeType }));
      }
    });

    const durationSeconds = Math.max(0.2, Number(((Date.now() - this.startedAt) / 1000).toFixed(2)));
    const mimeType = blob.type || this.resolvedMimeType;
    this.cleanup();
    return { blob, durationSeconds, mimeType };
  }

  cancel(): void {
    try {
      if (this.recorder && this.recorder.state !== 'inactive') {
        this.recorder.stop();
      }
    } catch {
      // Ignore cancel cleanup errors
    }
    this.cleanup();
  }

  private cleanup(): void {
    if (this.levelTimer !== null) {
      window.clearInterval(this.levelTimer);
      this.levelTimer = null;
    }
    if (this.audioCtx) {
      void this.audioCtx.close().catch(() => undefined);
      this.audioCtx = null;
    }
    if (this.mediaStream) {
      for (const track of this.mediaStream.getTracks()) {
        track.stop();
      }
      this.mediaStream = null;
    }
    this.recorder = null;
    this.chunks = [];
  }
}

export class Base64AudioPlayer {
  private audio: HTMLAudioElement | null = null;
  private currentUrl: string | null = null;

  play(
    audioBase64: string,
    mimeType: string = 'audio/wav',
    handlers?: { onStart?: () => void; onEnd?: () => void; onError?: () => void }
  ): void {
    this.stop();
    try {
      const binary = window.atob(audioBase64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) {
        bytes[i] = binary.charCodeAt(i);
      }
      const blob = new Blob([bytes], { type: mimeType || 'audio/wav' });
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      this.currentUrl = url;
      this.audio = audio;

      audio.onplay = () => handlers?.onStart?.();
      audio.onended = () => {
        this.revokeCurrentUrl();
        handlers?.onEnd?.();
      };
      audio.onerror = () => {
        this.revokeCurrentUrl();
        handlers?.onError?.();
      };
      void audio.play().catch(() => {
        this.revokeCurrentUrl();
        handlers?.onError?.();
      });
    } catch {
      handlers?.onError?.();
    }
  }

  stop(): void {
    if (this.audio) {
      try {
        this.audio.pause();
        this.audio.currentTime = 0;
      } catch {
        // Ignore pause errors
      }
      this.audio = null;
    }
    this.revokeCurrentUrl();
  }

  private revokeCurrentUrl(): void {
    if (this.currentUrl) {
      URL.revokeObjectURL(this.currentUrl);
      this.currentUrl = null;
    }
  }
}
