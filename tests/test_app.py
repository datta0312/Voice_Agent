"""Automated test suite for English Speaking Coach."""

from __future__ import annotations

import io
import math
import struct
import wave
from pathlib import Path
from unittest.mock import patch

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient

from app.alignment import analyze_read_aloud
from app.config import Settings, redact_secrets
from app.database import CoachDatabase
from app.grammar_service import GrammarOutcome, analyze_grammar, generate_read_aloud_story
from app.main import create_app
from app.speech_service import SpeechServiceError, calculate_speaking_pace, validate_wav_file


def make_wav_bytes(
    *,
    sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
    duration_sec: float = 1.0,
) -> bytes:
    """Create a synthetic PCM WAV file in memory."""
    buf = io.BytesIO()
    n_frames = int(sample_rate * duration_sec)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(sample_rate)
        if sample_width == 2:
            frames = bytearray()
            for i in range(n_frames):
                val = int(12000 * math.sin(2 * math.pi * 440 * i / sample_rate))
                frames.extend(struct.pack("<h", val) * channels)
            wf.writeframes(bytes(frames))
        else:
            wf.writeframes(bytes([128] * n_frames * channels))
    return buf.getvalue()


def make_test_settings(tmp_path: Path, **overrides) -> Settings:
    defaults = dict(
        speech_key="fake-speech-secret-12345",
        speech_region="eastasia",
        anthropic_api_key="sk-ant-primary-secret-999",
        anthropic_api_key_fallback="sk-ant-fallback-secret-888",
        groq_api_key="gsk_fake_groq_secret_777",
        db_path=tmp_path / "test_coach.db",
        tmp_audio_dir=tmp_path / "tmp_audio",
    )
    defaults.update(overrides)
    return Settings(**defaults)


# ======================== 1. WAV Validation Tests ========================
def test_validate_wav_accepts_16khz_16bit_mono(tmp_path: Path):
    p = tmp_path / "ok.wav"
    p.write_bytes(make_wav_bytes(sample_rate=16000, channels=1, sample_width=2, duration_sec=1.5))
    dur = validate_wav_file(p, max_duration_sec=35.0)
    assert dur == pytest.approx(1.5, abs=0.05)


def test_validate_wav_rejects_wrong_sample_rate_and_stereo(tmp_path: Path):
    bad_rate = tmp_path / "44k.wav"
    bad_rate.write_bytes(make_wav_bytes(sample_rate=44100, channels=1, sample_width=2))
    with pytest.raises(SpeechServiceError) as exc1:
        validate_wav_file(bad_rate, max_duration_sec=35.0)
    assert exc1.value.status_code == 400

    stereo = tmp_path / "stereo.wav"
    stereo.write_bytes(make_wav_bytes(sample_rate=16000, channels=2, sample_width=2))
    with pytest.raises(SpeechServiceError) as exc2:
        validate_wav_file(stereo, max_duration_sec=35.0)
    assert exc2.value.status_code == 400


def test_validate_wav_rejects_over_duration_limit(tmp_path: Path):
    too_long = tmp_path / "long.wav"
    too_long.write_bytes(make_wav_bytes(duration_sec=40.0))
    with pytest.raises(SpeechServiceError) as exc:
        validate_wav_file(too_long, max_duration_sec=35.0)
    assert exc.value.status_code == 400


# ======================== 2. Read Aloud Alignment Tests ========================
def test_read_aloud_alignment_detects_skipped_added_repeated_misread():
    reference = "The quick brown fox jumps over the lazy dog."
    # Spoken:
    # - repeated "the" ("the the")
    # - skipped "brown"
    # - substituted "fox" -> "box" (misread)
    # - added "very" before "lazy"
    # - mispronounced "dog" with accuracy 48 (< 60)
    recognized_words = [
        {"word": "the", "accuracy_score": 95, "error_type": "None"},
        {"word": "the", "accuracy_score": 90, "error_type": "None"},
        {"word": "quick", "accuracy_score": 92, "error_type": "None"},
        {"word": "box", "accuracy_score": 88, "error_type": "None"},
        {"word": "jumps", "accuracy_score": 91, "error_type": "None"},
        {"word": "over", "accuracy_score": 89, "error_type": "None"},
        {"word": "the", "accuracy_score": 94, "error_type": "None"},
        {"word": "very", "accuracy_score": 87, "error_type": "None"},
        {"word": "lazy", "accuracy_score": 85, "error_type": "None"},
        {"word": "dog", "accuracy_score": 48, "error_type": "Mispronunciation"},
    ]

    diff = analyze_read_aloud(reference, recognized_words, low_score_threshold=60.0)
    assert "brown" in diff["skipped"]
    assert "very" in diff["added"]
    assert "the" in diff["repeated"]

    misread_expected = {m["expected"].lower() for m in diff["misread"]}
    assert "fox" in misread_expected
    assert "dog" in misread_expected


# ======================== 3. Grammar Fallback Tests ========================
def _fake_request() -> httpx.Request:
    return httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def test_grammar_retries_fallback_on_auth_and_rate_limit(tmp_path: Path):
    settings = make_test_settings(tmp_path)
    expected_json = {
        "is_correct": False,
        "corrected": "I went to the store yesterday.",
        "reason": "Use 'went' for past time.",
        "more_natural": "I stopped by the store yesterday.",
    }

    calls = []

    def fake_anthropic(api_key, model, transcript):
        calls.append((api_key, model))
        if api_key == settings.anthropic_api_key:
            resp = httpx.Response(429, request=_fake_request())
            raise anthropic.RateLimitError("rate limited", response=resp, body=None)
        return expected_json

    with patch("app.grammar_service._call_anthropic", side_effect=fake_anthropic):
        outcome = analyze_grammar("i go to store yesterday", settings)

    assert len(calls) == 2
    assert calls[0][0] == settings.anthropic_api_key
    assert calls[0][1] == "claude-haiku-5-5"
    assert calls[1][0] == settings.anthropic_api_key_fallback
    assert outcome.feedback == expected_json
    assert outcome.used_fallback is True
    assert outcome.error is None


def test_grammar_falls_back_to_groq_when_anthropic_keys_fail(tmp_path: Path):
    settings = make_test_settings(tmp_path)
    groq_json = {
        "is_correct": True,
        "corrected": "I enjoy learning English every day.",
        "reason": "Your sentence is clear and grammatically correct.",
        "more_natural": "I really enjoy practicing English every day.",
    }

    def fail_anthropic(api_key, model, transcript):
        resp = httpx.Response(401, request=_fake_request())
        raise anthropic.AuthenticationError("invalid key", response=resp, body=None)

    with (
        patch("app.grammar_service._call_anthropic", side_effect=fail_anthropic),
        patch("app.grammar_service._call_groq", return_value=groq_json) as mock_groq,
    ):
        outcome = analyze_grammar("I enjoy learning English every day", settings)

    assert mock_groq.call_count == 1
    assert outcome.feedback == groq_json
    assert outcome.provider.startswith("Groq")
    assert outcome.error is None


def test_grammar_returns_clear_error_if_all_fail(tmp_path: Path):
    settings = make_test_settings(tmp_path, groq_api_key="")

    def fail_anthropic(api_key, model, transcript):
        resp = httpx.Response(500, request=_fake_request())
        raise anthropic.InternalServerError("server error", response=resp, body=None)

    with patch("app.grammar_service._call_anthropic", side_effect=fail_anthropic):
        outcome = analyze_grammar("hello world", settings)

    assert outcome.feedback is None
    assert outcome.error is not None
    assert "still shown above" in outcome.error
    # Ensure keys never appear in error messages
    assert settings.anthropic_api_key not in outcome.error
    assert settings.anthropic_api_key_fallback not in outcome.error


# ======================== 4. SQLite History & Mistakes Tests ========================
def test_database_saves_history_and_aggregates_mistakes(tmp_path: Path):
    db = CoachDatabase(tmp_path / "coach.db")
    sid = db.save_session(
        mode="free_speaking",
        transcript="I go to work yesterday",
        pronunciation_score=74.5,
        accuracy_score=72.0,
        fluency_score=78.0,
        words=[
            {"word": "I", "accuracy_score": 95.0, "is_low": False},
            {"word": "yesterday", "accuracy_score": 45.0, "is_low": True},
        ],
        low_score_words=[{"word": "yesterday", "accuracy_score": 45.0, "is_low": True}],
        grammar={
            "is_correct": False,
            "corrected": "I went to work yesterday.",
            "reason": "Use past tense 'went'.",
            "more_natural": "I went into work yesterday.",
        },
        grammar_provider="Groq",
        duration_sec=3.2,
    )

    sessions = db.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["id"] == sid

    mistakes = db.get_common_mistakes()
    assert mistakes["summary"]["total_sessions"] == 1
    assert mistakes["mispronounced_words"][0]["word"] == "yesterday"
    assert mistakes["grammar_mistakes"][0]["corrected"] == "I went to work yesterday."

    assert db.delete_session(sid) is True
    assert db.list_sessions() == []


# ======================== 5. API Endpoints, Temp Audio Deletion & Secret Safety ========================
def test_free_speaking_endpoint_deletes_audio_and_keeps_scores_on_grammar_failure(tmp_path: Path):
    settings = make_test_settings(tmp_path)
    app = create_app(settings_override=settings)
    client = TestClient(app)

    fake_speech = {
        "transcript": "I has a dog",
        "pronunciation_score": 81.2,
        "accuracy_score": 79.0,
        "fluency_score": 84.5,
        "words": [
            {"word": "I", "accuracy_score": 95.0, "error_type": "None", "is_low": False},
            {"word": "has", "accuracy_score": 52.0, "error_type": "Mispronunciation", "is_low": True},
        ],
        "low_score_words": [
            {"word": "has", "accuracy_score": 52.0, "error_type": "Mispronunciation", "is_low": True}
        ],
        "duration_sec": 1.2,
    }
    failed_grammar = GrammarOutcome(
        feedback=None,
        provider=None,
        error="Grammar check unavailable. Your transcript and pronunciation scores are still shown above.",
    )

    wav = make_wav_bytes(duration_sec=1.2)
    with (
        patch("app.main.assess_free_speaking", return_value=fake_speech),
        patch("app.main.analyze_grammar", return_value=failed_grammar),
    ):
        res = client.post(
            "/api/free-speaking",
            files={"audio": ("clip.wav", wav, "audio/wav")},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["transcript"] == "I has a dog"
    assert body["scores"]["pronunciation"] == 81.2
    assert len(body["low_score_words"]) == 1
    assert body["grammar"] is None
    assert "still shown above" in body["grammar_error"]

    # Temp audio MUST be deleted
    remaining = list(settings.tmp_audio_dir.glob("*.wav"))
    assert remaining == []


def test_temp_audio_deleted_even_when_speech_fails(tmp_path: Path):
    settings = make_test_settings(tmp_path)
    app = create_app(settings_override=settings)
    client = TestClient(app)

    wav = make_wav_bytes(duration_sec=1.0)
    with patch(
        "app.main.assess_free_speaking",
        side_effect=SpeechServiceError("No speech detected", status_code=422),
    ):
        res = client.post(
            "/api/free-speaking",
            files={"audio": ("clip.wav", wav, "audio/wav")},
        )

    assert res.status_code == 422
    assert list(settings.tmp_audio_dir.glob("*.wav")) == []


def test_health_never_leaks_api_keys(tmp_path: Path):
    settings = make_test_settings(tmp_path)
    app = create_app(settings_override=settings)
    client = TestClient(app)

    res = client.get("/api/health")
    assert res.status_code == 200
    raw = res.text
    for secret in settings.secret_values():
        assert secret not in raw

    # Redactor also strips secrets from arbitrary error strings
    leaked = f"Auth failed for {settings.speech_key} and {settings.groq_api_key}"
    sanitized = redact_secrets(leaked, settings)
    assert settings.speech_key not in sanitized
    assert settings.groq_api_key not in sanitized


# ======================== 6. WPM Pace, Streaks, Trend & AI Story Generator Tests ========================
def test_calculate_speaking_pace_bands():
    assert calculate_speaking_pace(10, 8.0)["label"] == "Too Slow"  # 75 WPM
    assert calculate_speaking_pace(18, 10.0)["label"] == "Slightly Slow"  # 108 WPM
    ideal = calculate_speaking_pace(22, 10.0)  # 132 WPM
    assert ideal["wpm"] == 132
    assert ideal["label"] == "Ideal Pace"
    assert ideal["status"] == "ideal"
    assert calculate_speaking_pace(28, 10.0)["label"] == "Slightly Fast"  # 168 WPM
    assert calculate_speaking_pace(35, 10.0)["label"] == "Too Fast"  # 210 WPM


def test_streak_and_progress_trend_in_database(tmp_path: Path):
    from datetime import date, datetime, timedelta, timezone

    db = CoachDatabase(tmp_path / "streak.db")
    for idx, (pron, acc, flu, wpm) in enumerate(
        [(70.0, 68.0, 72.0, 110), (78.0, 76.0, 80.0, 125), (86.0, 85.0, 88.0, 134)]
    ):
        db.save_session(
            mode="free_speaking",
            transcript=f"Sample sentence number {idx}",
            pronunciation_score=pron,
            accuracy_score=acc,
            fluency_score=flu,
            duration_sec=5.0,
            wpm=wpm,
        )

    # Backdate the first two sessions to 2 days ago and yesterday to verify a 3-day streak
    now = datetime.now(timezone.utc)
    with db._connect() as conn:
        conn.execute(
            "UPDATE sessions SET created_at = ? WHERE id = 1",
            ((now - timedelta(days=2)).isoformat(),),
        )
        conn.execute(
            "UPDATE sessions SET created_at = ? WHERE id = 2",
            ((now - timedelta(days=1)).isoformat(),),
        )

    data = db.get_common_mistakes()
    assert data["streak"]["current_streak"] == 3
    assert data["streak"]["best_streak"] == 3
    assert data["streak"]["practiced_today"] is True
    assert len(data["streak"]["last_7_days"]) == 7
    assert data["summary"]["avg_wpm"] == 123

    # Progress trend must be chronological (oldest -> newest)
    trend = data["progress_trend"]
    assert [t["pronunciation"] for t in trend] == [70.0, 78.0, 86.0]


def test_generate_story_endpoint(tmp_path: Path):
    settings = make_test_settings(tmp_path, anthropic_api_key="", anthropic_api_key_fallback="")
    app = create_app(settings_override=settings)
    client = TestClient(app)

    fake_story = {
        "title": "A Rocket to Mars",
        "level": "Easy",
        "text": "Line one.\nLine two.\nLine three.\nLine four.\nLine five.\nLine six.",
    }
    with patch("app.grammar_service._call_groq_story", return_value=fake_story):
        res = client.post(
            "/api/generate-story",
            json={"topic": "space", "difficulty": "easy"},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["title"] == "A Rocket to Mars"
    assert body["level"] == "Easy"
    assert len(body["text"].splitlines()) == 6

