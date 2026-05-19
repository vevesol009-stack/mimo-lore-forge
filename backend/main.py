"""FastAPI orchestrator for MiMo Lore Forge."""
from __future__ import annotations
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .stages import run_pipeline

app = FastAPI(title="MiMo Lore Forge", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


class ForgeRequest(BaseModel):
    prompt: str


@app.get("/", response_class=HTMLResponse)
async def root():
    idx = FRONTEND_DIR / "index.html"
    if idx.exists():
        return HTMLResponse(idx.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>MiMo Lore Forge</h1>")


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "mimo-lore-forge"}


@app.post("/api/forge/stream")
async def forge_stream(req: ForgeRequest):
    if not req.prompt or len(req.prompt.strip()) < 10:
        raise HTTPException(status_code=400, detail="Prompt must be at least 10 characters")

    async def event_gen():
        try:
            async for evt in run_pipeline(req.prompt.strip()):
                yield f"event: {evt['event']}\ndata: {json.dumps(evt['data'])}\n\n"
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")
