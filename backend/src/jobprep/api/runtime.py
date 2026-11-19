"""Serve the Pyodide runtime (Python in WebAssembly) for the in-browser code sandbox.

Downloaded once from jsDelivr on first use into <data>/runtime/pyodide/<version>/ and served
locally after that, so coding interviews work offline once it's cached. Only an allow-list of
files is fetched. See vault: Systems/Code Editor.md (PR 3).
"""

from __future__ import annotations

import asyncio
import re
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, Response, StreamingResponse

router = APIRouter(tags=["runtime"])

PYODIDE_VERSION = "314.0.7"
CDN = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/"
FILES = {
    "pyodide.mjs": "text/javascript",
    "pyodide.asm.js": "text/javascript",
    "pyodide.asm.mjs": "text/javascript",
    "pyodide.asm.wasm": "application/wasm",
    "python_stdlib.zip": "application/zip",
    "pyodide-lock.json": "application/json",
}


async def _http(request: Request) -> httpx.AsyncClient:
    client = getattr(request.app.state, "runtime_http", None)
    if client is None:
        client = request.app.state.runtime_http = httpx.AsyncClient(
            timeout=httpx.Timeout(60, read=300), follow_redirects=True
        )
    return client


async def _cached(request: Request, url: str, path: Path, media_type: str, what: str) -> Response:
    """Serve `path`, downloading it from `url` the first time. A first download is streamed
    to the browser while it's saved, so progress bars move. Each download writes its own temp
    file and renames it when complete: no lock is held while streaming (a stalled client
    must never block everyone else), and two simultaneous first downloads just both finish."""
    headers = {"Cache-Control": "public, max-age=31536000, immutable"}
    if await asyncio.to_thread(path.is_file):
        return FileResponse(path, media_type=media_type, headers=headers)
    client = await _http(request)
    try:
        upstream = await client.send(client.build_request("GET", url), stream=True)
    except httpx.HTTPError as e:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Couldn't download the {what}. Check your connection.",
        ) from e
    if upstream.status_code != 200:
        await upstream.aclose()
        code = status.HTTP_404_NOT_FOUND if upstream.status_code == 404 else 503
        raise HTTPException(code, detail=f"Couldn't download the {what}.")

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.part")

    async def body() -> AsyncIterator[bytes]:
        done = False
        try:
            with tmp.open("wb") as f:
                async for chunk in upstream.aiter_bytes(1 << 20):  # decoded (e.g. gunzipped)
                    f.write(chunk)
                    yield chunk
            tmp.replace(path)
            done = True
        finally:
            await upstream.aclose()
            if not done:
                tmp.unlink(missing_ok=True)

    # The upstream length is only right if the bytes aren't compressed in transit (CDNs gzip
    # text files, and we forward them decoded).
    encoding = upstream.headers.get("content-encoding", "identity").lower()
    if "content-length" in upstream.headers and encoding == "identity":
        headers["Content-Length"] = upstream.headers["content-length"]
    return StreamingResponse(body(), media_type=media_type, headers=headers)


@router.get("/api/runtime/pyodide/{name}")
async def pyodide_file(name: str, request: Request) -> Response:
    if name not in FILES:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    folder = request.app.state.settings.data_dir / "runtime" / "pyodide" / PYODIDE_VERSION
    return await _cached(request, CDN + name, folder / name, FILES[name], "Python runtime")


# ---- browser voice (vault: Systems/Voice Pipeline.md, browser engine) -------------------
# The hosted app speaks and listens in the browser: Kokoro TTS and Whisper STT run on ONNX
# Runtime (WebAssembly). Its runtime and the model files come through here, pinned and cached,
# so the page never talks to a CDN (CSP connect-src 'self') and works offline once cached.

TRANSFORMERS_VERSION = "3.8.1"  # keep in step with frontend/package.json
ORT_CDN = f"https://cdn.jsdelivr.net/npm/@huggingface/transformers@{TRANSFORMERS_VERSION}/dist/"
ORT_FILES = {
    "ort-wasm-simd-threaded.jsep.wasm": "application/wasm",
    "ort-wasm-simd-threaded.jsep.mjs": "text/javascript",
}

# repo -> (pinned commit, allowed files). Model weights are allow-listed one by one.
HF_MODELS: dict[str, tuple[str, frozenset[str]]] = {
    "onnx-community/Kokoro-82M-v1.0-ONNX": (
        "1939ad2a8e416c0acfeecc08a694d14ef25f2231",
        frozenset({"onnx/model_quantized.onnx", "onnx/model.onnx", "onnx/model_fp16.onnx"}),
    ),
    "onnx-community/whisper-base.en": (
        "51eefc0af78b103839eda9e7e4f4186acc6517fe",
        frozenset(
            {
                "onnx/encoder_model_quantized.onnx",
                "onnx/decoder_model_merged_quantized.onnx",
                "onnx/encoder_model.onnx",
                "onnx/decoder_model_merged.onnx",
            }
        ),
    ),
}
HF = "https://huggingface.co/"
_SEGMENT = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_MEDIA = {".json": "application/json", ".txt": "text/plain", ".onnx": "application/octet-stream",
          ".bin": "application/octet-stream"}  # fmt: skip


def _allowed(repo: str, file: str) -> bool:
    _, weights = HF_MODELS[repo]
    parts = file.split("/")
    if not all(_SEGMENT.match(p) and p not in (".", "..") for p in parts):
        return False
    if file in weights:
        return True
    if len(parts) == 1:  # config, tokenizer and other small metadata files
        return file.endswith((".json", ".txt"))
    return parts[0] == "voices" and len(parts) == 2 and file.endswith(".bin")


@router.get("/api/runtime/ort/{name}")
async def ort_file(name: str, request: Request) -> Response:
    if name not in ORT_FILES:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    path = request.app.state.settings.data_dir / "runtime" / "ort" / TRANSFORMERS_VERSION / name
    return await _cached(request, ORT_CDN + name, path, ORT_FILES[name], "voice runtime")


@router.get("/api/runtime/hf/{owner}/{name}/resolve/{revision}/{file:path}")
async def model_file(owner: str, name: str, revision: str, file: str, request: Request) -> Response:
    repo = f"{owner}/{name}"
    if repo not in HF_MODELS:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    sha, _ = HF_MODELS[repo]
    if revision not in ("main", sha) or not _allowed(repo, file):
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    path = request.app.state.settings.data_dir / "runtime" / "hf" / owner / name / sha / file
    media = _MEDIA.get(Path(file).suffix, "application/octet-stream")
    return await _cached(request, f"{HF}{repo}/resolve/{sha}/{file}", path, media, "voice model")
