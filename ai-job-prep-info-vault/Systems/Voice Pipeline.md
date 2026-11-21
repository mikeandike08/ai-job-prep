# Voice Pipeline

Back to [[00 - Project Home]] · Part of [[Architecture Overview]]

## Pieces
- **TTS:** Kokoro-FastAPI, `POST /v1/audio/speech` (OpenAI-compatible), `stream: true`, voice e.g. `af_heart` / `am_michael`. → [[ADR-001 TTS Engine]]
- **STT:** local Whisper behind an OpenAI-compatible endpoint. → [[ADR-004 Speech to Text]]
- **End-of-turn:** voice-activity detection (VAD) + a manual "done" button.

## Latency budget (target: interviewer starts speaking < ~2 s after the user stops)
| Step | Target |
|---|---|
| VAD decides user is done (silence window) | ~0.8–1.2 s |
| Whisper transcribes | < 0.5 s on GPU / Apple Silicon |
| Claude first sentence (streaming) | ~0.5–1 s |
| Kokoro first audio chunk | < 0.3 s |

**Trick:** don't wait for Claude's full reply. Split the stream into sentences and send each to Kokoro as soon as it completes; play chunks in order.

## Rules for spoken output
Interviewer replies are *spoken*, so `base_interviewer.md` must enforce: no markdown, no lists, no code blocks, short sentences, one question at a time. When code must be shown (technical), it goes to the editor panel as text, not into speech.

## User settings
Voice choice, speaking speed, captions on/off, push-to-talk vs auto-detect, "type instead" mode. **Review before sending** (off by default): each spoken answer lands in the composer to fix, then "Send" (with its recording) or "Record again". Hands-free listening pauses while a transcript is under review.

## As built (M3, 2026-11-18)
- **TTS:** the backend's `KokoroService` (`jobprep/voice/kokoro.py`) installs Kokoro-FastAPI (pinned tag), starts it on demand on `127.0.0.1:8880`, health-checks it, and stops it when the backend exits. The browser gets sentences over the interview WebSocket and calls `POST /api/voice/speak` per sentence. It **prefetches the next sentence while the current one plays**, so there are no gaps.
- **STT:** `WhisperTranscriber` (faster-whisper `small.en`, int8, in-process, worker thread). The browser records one answer with `MediaRecorder` (webm/opus) and posts it to `/api/interviews/{id}/transcribe`. The returned text is sent as the answer.
- **End of turn:** **hands-free** mode starts listening after the interviewer finishes speaking. It stops after **2.2 s of silence**, but only once speech has been heard, because people pause to think. **Click-to-answer** mode uses a button plus "I'm done". A 4-minute cap applies. "Type instead" is available at any time.
- **Vocabulary hint:** Whisper's `initial_prompt` is built from resume skills, then job-note terms, then common SWE terms, **capped at 25 terms**, because long hints measurably dilute the bias.
- **Recordings:** opt-in per interview (default comes from settings). Stored in `<app data>/recordings/<interview>/`. The answer carries an `audio_ref`, which the server only accepts as a bare file name that exists in that interview's folder.
- **Captions:** can be turned off, so you only hear the interviewer, which is closer to a real call.

### Known gaps / to check
- **Not tested with a real human voice.** This pane has no microphone access. Transcription was tested with Kokoro-generated speech: "p95 latency by 40%" came back perfect, but **"Redis" spoken by Kokoro came back as "Riddies"** whatever the hint, so judge real voices before tuning further. Options if it's a problem: review-before-sending (now built, opt-in in Settings → Voice), fuzzy-correct against the term list, or use the `medium.en` model.
- No barge-in yet (talking over the interviewer). That's in M4.
- Windows is untested for voice. Kokoro there runs on CPU unless we add CUDA detection.

## Borrowed ideas
VoiceMode (MIT) already does mic capture + whisper.cpp + webrtcvad/silero VAD + Kokoro. Study `voice_mode/` there before building ours. → [[TTS Repo Evaluation]]

## Browser engine (hosted app, 2026-11-18)
When hosted, the server doesn't run Kokoro or Whisper. The voice runs **in the user's browser**:
- **Libraries:** Kokoro-82M via `kokoro-js@1.2.1` speaks; Whisper `base.en` via `@huggingface/transformers@3.8.1` listens. Both run on ONNX Runtime Web (WebAssembly) in a dedicated Web Worker (`frontend/src/voice/browser/`).
- **Setup is one download per browser** (Settings → Voice → *Set up voice*), about 190 MB:
  - Kokoro q8, 92 MB;
  - Whisper encoder + decoder q8, 77 MB;
  - the 21.6 MB WebAssembly runtime.

  The browser caches it, so it then starts in about a second and works offline.
- **No CDN, strict CSP kept:**
  - the backend proxies and caches the files (`/api/runtime/ort/*`, `/api/runtime/hf/<repo>/resolve/<rev>/<file>`);
  - models are pinned to a commit SHA with an allow-list of files;
  - first downloads are streamed through, so progress is real.
  - kokoro-js hardcodes huggingface.co for voice files, so the worker pre-fills its `kokoro-voices` cache from our proxy.
- **Privacy:** the recording is decoded to 16 kHz in the page and transcribed in the worker. Audio is never uploaded, so there are no saved recordings in hosted mode.
- **Speed:** the page is cross-origin isolated (COOP + **COEP `require-corp`**, added to every response), which lets ONNX Runtime use threads. Measured on an M-series Mac:

  | | Single thread | Isolated (threads) |
  |---|---|---|
  | Speech, 6.9 s sentence | 9.9 s (too slow) | 5.7 s (~1.2× real time) |
  | Recognition, 6.9 s | 2.1 s | 0.84 s |
  | Load from cache | | ~1 s |

  In a real interview the first question started **3.5 s** after Start, with gaps under 1 s between sentences.
- **Accuracy:** the same as the server engine on our test sentence ("Redis" still comes out as "Rides"). Review-before-sending helps.
- **The desktop app and Docker** keep the server engine (better models, already installed).
- **Bug fixed along the way:** the runtime proxy forwarded jsDelivr's *gzipped* Content-Length with decoded bytes, truncating the module, and it held a lock across the stream. Now the length is only forwarded for uncompressed responses, and there's no lock (each download writes its own temp file).

**Later:** WebGPU (fp32 Kokoro is 326 MB, but much faster), `whisper-small.en` as an opt-in for accuracy, and a term list to fix "Redis".

## Transcribe while speaking (2026-11-20)
**Problem:** the owner measured that transcription was the slow part. A 2-minute answer took about a minute to transcribe after they stopped; the AI then answered in about 2 s.

**How it works now:**
- **Two recorders share the mic.**
  - A **piece recorder** restarts at every natural pause: at least 2 s of audio, then ≥ 0.5 s of silence, with a forced cut at 10 s (was 3 s / 0.7 s / 30 s until 2026-11-21). Each piece is a complete file.
  - A **whole recorder** runs only for saved recordings.
- **Pieces are transcribed in order while you keep talking** (`voice/streamingTranscript.ts`):
  - desktop/Docker: `POST /transcribe?save=false`;
  - hosted: the browser worker.
- **Boundary context:** each piece is sent with the last ~200 characters of text so far, which Whisper gets as context so words cut at a boundary survive.
- **When you stop,** only the last piece is left to wait for.
- **Your words show live** in the voice bar while you speak.
- **Saved recordings:** the whole answer is uploaded once to `POST /recording`; pieces are never saved.

**Faster first audio:**
- **Warm-up:** when the room opens with voice ready, it synthesises "Okay." and discards it (server: after starting the service; browser: after loading the models).
- **First clause:** a turn's first sentence over 90 characters is spoken in two parts, cut at its first comma (`voice/firstClause.ts`).

**Not verified with a real microphone** (the pane has none). Covered by unit and room tests.

## Speed and hang fixes (2026-11-21)
**Reported:** on the owner's PC, "Transcribing…" spun for over 2 minutes with v0.4.0.

**Measured on the Mac (M5)**, with a fake mic playing a recorded answer in the browser pane:
- Whisper `small.en`, model loaded: 1.4 s for 20 s of audio, 4 s for 60 s.
- Continuous speech used to go as one big piece (only cut at 30 s); now it goes in 10 s pieces, and the last piece was ready 49 ms after the speech ended. The answer is sent about 2.3 s after you stop, which is mostly the 2.2 s silence wait in hands-free mode ("I'm done" skips it).
- Kokoro: MP3 encoding was over half the time. A long sentence took 1.1 s as MP3 and 0.46 s as WAV, so speech is now **WAV**. A cold Kokoro start is about 8 s.

**Changes:**
- **Nothing can hang:** each piece times out after 30 s and is skipped. If any piece failed, the answer opens for review instead of being sent with a gap. The whole-answer recording is always reported, even when empty (an empty one used to make saving wait forever). Pressing "I'm done" stops piece cutting first.
- **Warm start:** at app launch, Whisper is loaded and run once on silence, and Kokoro starts in the background. Both used to start only with the first answer or when the room opened.
- **Diagnosable:** the app's own log lines now reach `backend.log`: `speech recognition ready in X s` and `transcribed X s of audio in Y s`. Before, only uvicorn's lines were written there.
- **Mic retry:** after a blocked microphone prompt, "Start answering" asks again instead of staying disabled.

**Still unknown:** the exact cause on the PC. Its `backend.log` (`%APPDATA%\AIJobPrep\logs\backend.log`) will show the timings once it runs this build.
