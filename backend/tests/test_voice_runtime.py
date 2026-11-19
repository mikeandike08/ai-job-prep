"""Browser voice: the ONNX runtime and model files are proxied, pinned and cached."""

import httpx

from jobprep.api.runtime import HF_MODELS

KOKORO = "onnx-community/Kokoro-82M-v1.0-ONNX"
WHISPER = "onnx-community/whisper-base.en"


def mock(app, status=200, body=b"model-bytes"):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(status, content=body, headers={"content-length": str(len(body))})

    app.state.runtime_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return calls


def test_model_files_are_pinned_and_cached(app, client, settings):
    calls = mock(app)
    sha = HF_MODELS[KOKORO][0]
    url = f"/api/runtime/hf/{KOKORO}/resolve/main/onnx/model_quantized.onnx"
    r = client.get(url)
    assert r.status_code == 200 and r.content == b"model-bytes"
    assert r.headers["content-length"] == "11"
    assert calls == [f"https://huggingface.co/{KOKORO}/resolve/{sha}/onnx/model_quantized.onnx"]
    assert client.get(url).content == b"model-bytes" and len(calls) == 1  # from disk now
    cached = settings.data_dir / "runtime" / "hf" / KOKORO / sha / "onnx" / "model_quantized.onnx"
    assert cached.read_bytes() == b"model-bytes"
    assert "immutable" in client.get(url).headers["cache-control"]

    allowed = [
        f"/api/runtime/hf/{KOKORO}/resolve/{sha}/voices/af_heart.bin",
        f"/api/runtime/hf/{WHISPER}/resolve/main/tokenizer.json",
        f"/api/runtime/hf/{WHISPER}/resolve/main/onnx/encoder_model_quantized.onnx",
    ]
    for ok in allowed:
        assert client.get(ok).status_code == 200, ok


def test_only_allow_listed_files(app, client):
    calls = mock(app)
    bad = [
        "/api/runtime/hf/someone/else/resolve/main/config.json",  # unknown repo
        f"/api/runtime/hf/{KOKORO}/resolve/other-branch/config.json",  # unpinned revision
        f"/api/runtime/hf/{KOKORO}/resolve/main/onnx/model_q4.onnx",  # weights not listed
        f"/api/runtime/hf/{KOKORO}/resolve/main/voices/../../x.bin",
        f"/api/runtime/hf/{KOKORO}/resolve/main/voices/a/b.bin",
        f"/api/runtime/hf/{KOKORO}/resolve/main/run.py",
        "/api/runtime/ort/evil.wasm",
    ]
    for path in bad:
        assert client.get(path).status_code == 404, path
    assert calls == []


def test_ort_runtime_and_upstream_errors(app, client, settings):
    calls = mock(app, body=b"\x00asm")
    r = client.get("/api/runtime/ort/ort-wasm-simd-threaded.jsep.wasm")
    assert r.status_code == 200 and r.headers["content-type"] == "application/wasm"
    assert calls[0].endswith(
        "/@huggingface/transformers@3.8.1/dist/ort-wasm-simd-threaded.jsep.wasm"
    )

    mock(app, status=404)  # optional files transformers.js probes for: must look missing
    missing = client.get(f"/api/runtime/hf/{WHISPER}/resolve/main/added_tokens.json")
    assert missing.status_code == 404
    mock(app, status=500)
    assert client.get(f"/api/runtime/hf/{WHISPER}/resolve/main/config.json").status_code == 503
    leftovers = list((settings.data_dir / "runtime").rglob("*.part"))
    assert leftovers == []


def test_runtime_matches_frontend_version():
    import json
    from pathlib import Path

    from jobprep.api.runtime import TRANSFORMERS_VERSION

    pkg = Path(__file__).parents[2] / "frontend" / "package.json"
    deps = json.loads(pkg.read_text())["dependencies"]
    assert deps["@huggingface/transformers"] == TRANSFORMERS_VERSION


def test_compressed_upstream_is_served_whole(app, client, settings):
    """jsDelivr gzips text files: forward the decoded bytes, without the compressed length."""
    import gzip

    js = b"export default function init() {}\n" * 500
    packed = gzip.compress(js)

    def handler(request):
        return httpx.Response(
            200,
            content=packed,
            headers={"content-encoding": "gzip", "content-length": str(len(packed))},
        )

    app.state.runtime_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    r = client.get("/api/runtime/ort/ort-wasm-simd-threaded.jsep.mjs")
    assert r.status_code == 200 and r.content == js
    assert r.headers.get("content-length") != str(len(packed))
    saved = settings.data_dir / "runtime" / "ort" / "3.8.1" / "ort-wasm-simd-threaded.jsep.mjs"
    assert saved.read_bytes() == js
    assert client.get("/api/runtime/ort/ort-wasm-simd-threaded.jsep.mjs").content == js
