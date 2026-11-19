// Messages between the page and the browser-voice worker (vault: Systems/Voice Pipeline.md).

export const TTS_MODEL = 'onnx-community/Kokoro-82M-v1.0-ONNX'
export const STT_MODEL = 'onnx-community/whisper-base.en'
/** The big files: present in the browser cache means the voice is downloaded. */
export const MODEL_FILES = [
  `${TTS_MODEL}/resolve/main/onnx/model_quantized.onnx`,
  `${STT_MODEL}/resolve/main/onnx/encoder_model_quantized.onnx`,
  `${STT_MODEL}/resolve/main/onnx/decoder_model_merged_quantized.onnx`,
]
/** About what a first download fetches (models, runtime and small files). */
export const DOWNLOAD_MB = 190

export type ToWorker =
  | { type: 'load' }
  | { type: 'speak'; id: number; text: string; voice: string; speed: number }
  | { type: 'transcribe'; id: number; audio: Float32Array }

export type FromWorker =
  | { type: 'progress'; loaded: number; total: number }
  | { type: 'loaded'; device: string }
  | { type: 'audio'; id: number; wav: ArrayBuffer }
  | { type: 'text'; id: number; text: string }
  | { type: 'error'; id?: number; message: string }
