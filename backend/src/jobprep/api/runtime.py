"""Serve the Pyodide runtime (Python in WebAssembly) for the in-browser code sandbox.

Downloaded once from jsDelivr on first use into <data>/runtime/pyodide/<version>/ and served
locally after that, so coding interviews work offline once it's cached. Only an allow-list of
files is fetched. See vault: Systems/Code Editor.md (PR 3).
"""

from __future__ import annotations

import asyncio

import httpx
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse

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
_locks: dict[str, asyncio.Lock] = {}


@router.get("/api/runtime/pyodide/{name}")
async def pyodide_file(name: str, request: Request) -> FileResponse:
    if name not in FILES:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    folder = request.app.state.settings.data_dir / "runtime" / "pyodide" / PYODIDE_VERSION
    path = folder / name
    async with _locks.setdefault(name, asyncio.Lock()):
        if not path.is_file():
            client: httpx.AsyncClient = getattr(request.app.state, "runtime_http", None) or (
                httpx.AsyncClient(timeout=120, follow_redirects=True)
            )
            try:
                r = await client.get(CDN + name)
                r.raise_for_status()
            except httpx.HTTPError as e:
                raise HTTPException(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Couldn't download the Python runtime. Check your connection.",
                ) from e
            folder.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".part")
            tmp.write_bytes(r.content)
            tmp.replace(path)
    return FileResponse(
        path, media_type=FILES[name], headers={"Cache-Control": "public, max-age=31536000"}
    )
