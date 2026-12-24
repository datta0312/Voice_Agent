"""FastAPI backend for English Speaking Coach."""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import BASE_DIR, Settings, get_settings, redact_secrets
from app.database import CoachDatabase
from app.grammar_service import (
    StoryGenerationError,
    analyze_grammar,
    generate_read_aloud_story,
)
from app.speech_service import (
    ALLOWED_VOICES,
    DEFAULT_VOICE,
    SpeechServiceError,
    assess_free_speaking,
    assess_read_aloud,
    calculate_speaking_pace,
    synthesize_speech,
)

STATIC_DIR = BASE_DIR / "static"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024  # 12 MB (plenty for 2 min of 16 kHz 16-bit mono WAV ~3.84 MB)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1500)
    voice: str = Field(default=DEFAULT_VOICE)


class StoryRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=120)
    difficulty: str = Field(default="medium")


def _safe_delete_file(path: Path) -> None:
    """Delete temporary audio file reliably (handles brief Windows file handle release)."""
    for attempt in range(5):
        try:
            if path.exists():
                os.unlink(path)
            return
        except PermissionError:
            if attempt == 4:
                return
            time.sleep(0.15)
        except OSError:
            return


async def _write_temp_wav(audio: UploadFile, settings: Settings) -> Path:
    """Persist uploaded audio to a unique temporary WAV file for SDK processing."""
    data = await audio.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Audio file is too large. Please keep recordings within the time limit.",
        )

    settings.tmp_audio_dir.mkdir(parents=True, exist_ok=True)
    temp_path = settings.tmp_audio_dir / f"rec_{uuid.uuid4().hex}.wav"
    temp_path.write_bytes(data)
    return temp_path


def create_app(settings_override: Settings | None = None) -> FastAPI:
    app = FastAPI(
        title="English Speaking Coach",
        description="Pronunciation assessment, grammar & naturalness coaching, read-aloud analysis, and TTS playback.",
        version="1.0.0",
    )

    def _cfg() -> Settings:
        return settings_override or get_settings()

    def _db() -> CoachDatabase:
        return CoachDatabase(_cfg().db_path)

    # Ensure database schema exists at startup
    _db()

    @app.exception_handler(SpeechServiceError)
    async def speech_error_handler(_request: Request, exc: SpeechServiceError) -> JSONResponse:
        safe_msg = redact_secrets(str(exc), _cfg())
        return JSONResponse(status_code=exc.status_code, content={"detail": safe_msg})

    @app.exception_handler(StoryGenerationError)
    async def story_error_handler(_request: Request, exc: StoryGenerationError) -> JSONResponse:
        safe_msg = redact_secrets(str(exc), _cfg())
        return JSONResponse(status_code=exc.status_code, content={"detail": safe_msg})

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", **_cfg().public_status(), "voices": ALLOWED_VOICES}

    @app.post("/api/generate-story")
    def generate_story(payload: StoryRequest) -> dict[str, Any]:
        return generate_read_aloud_story(
            topic=payload.topic,
            difficulty=payload.difficulty,
            settings=_cfg(),
        )

    @app.post("/api/free-speaking")
    async def free_speaking(audio: UploadFile = File(...)) -> dict[str, Any]:
        settings = _cfg()
        temp_path = await _write_temp_wav(audio, settings)
        try:
            speech_result = assess_free_speaking(temp_path, settings)
        finally:
            _safe_delete_file(temp_path)

        grammar_outcome = analyze_grammar(speech_result["transcript"], settings)
        pace = speech_result.get("pace") or calculate_speaking_pace(
            len(speech_result.get("words") or []) or len(speech_result["transcript"].split()),
            speech_result.get("duration_sec"),
        )

        session_id = _db().save_session(
            mode="free_speaking",
            transcript=speech_result["transcript"],
            pronunciation_score=speech_result["pronunciation_score"],
            accuracy_score=speech_result["accuracy_score"],
            fluency_score=speech_result["fluency_score"],
            words=speech_result["words"],
            low_score_words=speech_result["low_score_words"],
            grammar=grammar_outcome.feedback,
            grammar_provider=grammar_outcome.provider,
            grammar_error=grammar_outcome.error,
            duration_sec=speech_result.get("duration_sec"),
            wpm=pace.get("wpm"),
        )

        return {
            "session_id": session_id,
            "mode": "free_speaking",
            "duration_sec": speech_result.get("duration_sec"),
            "pace": pace,
            "transcript": speech_result["transcript"],
            "scores": {
                "pronunciation": speech_result["pronunciation_score"],
                "accuracy": speech_result["accuracy_score"],
                "fluency": speech_result["fluency_score"],
            },
            "words": speech_result["words"],
            "low_score_words": speech_result["low_score_words"],
            "grammar": grammar_outcome.feedback,
            "grammar_provider": grammar_outcome.provider,
            "grammar_error": grammar_outcome.error,
            "used_fallback": grammar_outcome.used_fallback,
        }

    @app.post("/api/read-aloud")
    async def read_aloud(
        audio: UploadFile = File(...),
        reference_text: str = Form(...),
    ) -> dict[str, Any]:
        settings = _cfg()
        temp_path = await _write_temp_wav(audio, settings)
        try:
            speech_result = assess_read_aloud(temp_path, reference_text, settings)
        finally:
            _safe_delete_file(temp_path)

        pace = speech_result.get("pace") or calculate_speaking_pace(
            len(speech_result.get("words") or []) or len(speech_result["transcript"].split()),
            speech_result.get("duration_sec"),
        )

        session_id = _db().save_session(
            mode="read_aloud",
            reference_text=reference_text.strip(),
            transcript=speech_result["transcript"],
            pronunciation_score=speech_result["pronunciation_score"],
            accuracy_score=speech_result["accuracy_score"],
            fluency_score=speech_result["fluency_score"],
            completeness_score=speech_result.get("completeness_score"),
            words=speech_result["words"],
            low_score_words=speech_result["low_score_words"],
            read_aloud_diff=speech_result["read_aloud_diff"],
            duration_sec=speech_result.get("duration_sec"),
            wpm=pace.get("wpm"),
        )

        return {
            "session_id": session_id,
            "mode": "read_aloud",
            "duration_sec": speech_result.get("duration_sec"),
            "pace": pace,
            "reference_text": reference_text.strip(),
            "transcript": speech_result["transcript"],
            "scores": {
                "pronunciation": speech_result["pronunciation_score"],
                "accuracy": speech_result["accuracy_score"],
                "fluency": speech_result["fluency_score"],
                "completeness": speech_result.get("completeness_score"),
            },
            "words": speech_result["words"],
            "low_score_words": speech_result["low_score_words"],
            "diff": speech_result["read_aloud_diff"],
        }

    @app.post("/api/tts")
    def text_to_speech(payload: TTSRequest) -> Response:
        audio_bytes, media_type = synthesize_speech(
            text=payload.text,
            settings=_cfg(),
            voice=payload.voice,
        )
        return Response(
            content=audio_bytes,
            media_type=media_type,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/history")
    def get_history(limit: int = 50, mode: str | None = None) -> dict[str, Any]:
        safe_limit = max(1, min(limit, 200))
        sessions = _db().list_sessions(limit=safe_limit, mode=mode)
        return {"sessions": sessions}

    @app.get("/api/history/{session_id}")
    def get_history_item(session_id: int) -> dict[str, Any]:
        session = _db().get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found.")
        return session

    @app.delete("/api/history/{session_id}")
    def delete_history_item(session_id: int) -> dict[str, Any]:
        deleted = _db().delete_session(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Session not found.")
        return {"deleted": True, "id": session_id}

    @app.delete("/api/history")
    def clear_history() -> dict[str, Any]:
        count = _db().clear_sessions()
        return {"deleted_count": count}

    @app.get("/api/mistakes")
    def get_mistakes() -> dict[str, Any]:
        return _db().get_common_mistakes()

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        index_path = STATIC_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="Frontend not found.")
        return FileResponse(str(index_path))

    return app


app = create_app()
