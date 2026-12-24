"""Azure Speech SDK service for Pronunciation Assessment and Text-to-Speech.

Follows official Microsoft Azure Speech SDK Python patterns:
- Unscripted continuous recognition for Free Speaking (up to 30s)
- Scripted continuous recognition + difflib alignment for Read Aloud (up to 2 min)
- AudioDataStream with audio_config=None for Neural Text-to-Speech
"""

from __future__ import annotations

import gc
import json
import threading
import wave
from pathlib import Path
from typing import Any

import azure.cognitiveservices.speech as speechsdk

from app.alignment import analyze_read_aloud
from app.config import Settings, redact_secrets

LOW_SCORE_THRESHOLD = 60.0

ALLOWED_VOICES: dict[str, str] = {
    "en-US-JennyNeural": "Jenny (US Female, Clear)",
    "en-US-GuyNeural": "Guy (US Male, Natural)",
    "en-US-AriaNeural": "Aria (US Female, Warm)",
    "en-US-AvaMultilingualNeural": "Ava (US Female, Expressive)",
    "en-US-AndrewMultilingualNeural": "Andrew (US Male, Warm)",
}
DEFAULT_VOICE = "en-US-JennyNeural"


class SpeechServiceError(Exception):
    """Raised when Azure Speech processing or WAV validation fails."""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.status_code = status_code


def validate_wav_file(wav_path: Path, max_duration_sec: float) -> float:
    """Validate 16 kHz, 16-bit, mono PCM WAV format and duration.

    Returns the audio duration in seconds.
    """
    try:
        with wave.open(str(wav_path), "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            n_frames = wf.getnframes()
            comp_type = wf.getcomptype()
    except (wave.Error, EOFError, OSError) as exc:
        raise SpeechServiceError(
            "Invalid WAV audio file. Please record or upload a valid 16 kHz 16-bit mono WAV file.",
            status_code=400,
        ) from exc

    if comp_type != "NONE":
        raise SpeechServiceError(
            "Audio must be uncompressed PCM WAV (16 kHz, 16-bit, mono).",
            status_code=400,
        )
    if channels != 1 or sample_width != 2 or sample_rate != 16000:
        raise SpeechServiceError(
            f"Expected 16 kHz, 16-bit, mono WAV (got {sample_rate} Hz, {sample_width * 8}-bit, {channels} ch).",
            status_code=400,
        )
    if n_frames <= 0:
        raise SpeechServiceError("Recording is empty. Please speak and try again.", status_code=400)

    duration_sec = n_frames / float(sample_rate)
    if duration_sec < 0.25:
        raise SpeechServiceError(
            "Recording is too short. Please speak for at least half a second.",
            status_code=400,
        )
    if duration_sec > max_duration_sec:
        raise SpeechServiceError(
            f"Recording is too long ({duration_sec:.1f}s). Maximum allowed is {int(max_duration_sec)} seconds.",
            status_code=400,
        )
    return round(duration_sec, 2)


def _extract_segment_data(result: speechsdk.SpeechRecognitionResult) -> dict[str, Any]:
    """Extract scores and word details from a single Azure recognized segment."""
    pa_result = speechsdk.PronunciationAssessmentResult(result)
    raw_json_str = result.properties.get(
        speechsdk.PropertyId.SpeechServiceResponse_JsonResult, ""
    )

    words: list[dict[str, Any]] = []
    json_nbest: dict[str, Any] = {}
    if raw_json_str:
        try:
            payload = json.loads(raw_json_str)
            nbest_list = payload.get("NBest") or []
            if nbest_list:
                json_nbest = nbest_list[0]
        except json.JSONDecodeError:
            json_nbest = {}

    # Prefer SDK word objects; fall back to raw JSON Words if needed
    sdk_words = list(pa_result.words or [])
    if sdk_words:
        for w in sdk_words:
            score = float(getattr(w, "accuracy_score", 0.0) or 0.0)
            error_type = str(getattr(w, "error_type", "None") or "None")
            words.append(
                {
                    "word": str(w.word),
                    "accuracy_score": round(score, 1),
                    "error_type": error_type,
                    "is_low": score < LOW_SCORE_THRESHOLD and error_type != "Omission",
                }
            )
    elif json_nbest.get("Words"):
        for w in json_nbest["Words"]:
            pa = w.get("PronunciationAssessment") or {}
            score = float(pa.get("AccuracyScore", 0.0) or 0.0)
            error_type = str(pa.get("ErrorType", "None") or "None")
            words.append(
                {
                    "word": str(w.get("Word", "")),
                    "accuracy_score": round(score, 1),
                    "error_type": error_type,
                    "is_low": score < LOW_SCORE_THRESHOLD and error_type != "Omission",
                }
            )

    pa_json = json_nbest.get("PronunciationAssessment") or {}
    pron_score = float(
        pa_result.pronunciation_score
        if pa_result.pronunciation_score is not None
        else pa_json.get("PronScore", 0.0)
    )
    acc_score = float(
        pa_result.accuracy_score
        if pa_result.accuracy_score is not None
        else pa_json.get("AccuracyScore", 0.0)
    )
    flu_score = float(
        pa_result.fluency_score
        if pa_result.fluency_score is not None
        else pa_json.get("FluencyScore", 0.0)
    )
    comp_score = float(
        pa_result.completeness_score
        if pa_result.completeness_score is not None
        else pa_json.get("CompletenessScore", 0.0)
    )

    return {
        "text": (result.text or "").strip(),
        "pronunciation_score": pron_score,
        "accuracy_score": acc_score,
        "fluency_score": flu_score,
        "completeness_score": comp_score,
        "words": words,
    }


def _run_continuous_assessment(
    wav_path: Path,
    settings: Settings,
    reference_text: str | None,
    enable_miscue: bool,
    timeout_sec: float = 150.0,
) -> dict[str, Any]:
    """Run Azure continuous pronunciation assessment on a WAV file."""
    if not settings.speech_key or not settings.speech_region:
        raise SpeechServiceError(
            "Azure Speech key or region is missing in .env (SPEECH_KEY / SPEECH_REGION).",
            status_code=503,
        )

    speech_config = speechsdk.SpeechConfig(
        subscription=settings.speech_key,
        region=settings.speech_region,
    )
    speech_config.speech_recognition_language = "en-US"
    # Give learners generous silence tolerance so natural pauses do not cut off speech
    speech_config.set_property(
        speechsdk.PropertyId.SpeechServiceConnection_InitialSilenceTimeoutMs, "10000"
    )
    speech_config.set_property(
        speechsdk.PropertyId.SpeechServiceConnection_EndSilenceTimeoutMs, "3000"
    )
    speech_config.set_property(
        speechsdk.PropertyId.Speech_SegmentationSilenceTimeoutMs, "1500"
    )

    audio_config = speechsdk.audio.AudioConfig(filename=str(wav_path))
    speech_recognizer = speechsdk.SpeechRecognizer(
        speech_config=speech_config,
        language="en-US",
        audio_config=audio_config,
    )

    pronunciation_config = speechsdk.PronunciationAssessmentConfig(
        reference_text=reference_text if reference_text else None,
        grading_system=speechsdk.PronunciationAssessmentGradingSystem.HundredMark,
        granularity=speechsdk.PronunciationAssessmentGranularity.Phoneme,
        enable_miscue=enable_miscue,
    )
    try:
        pronunciation_config.enable_prosody_assessment()
    except Exception:
        # Older SDK builds or non-supported locales gracefully skip prosody
        pass
    pronunciation_config.apply_to(speech_recognizer)

    done_event = threading.Event()
    segments: list[dict[str, Any]] = []
    cancel_error: dict[str, str | None] = {"message": None}

    def on_recognized(evt: speechsdk.SpeechRecognitionEventArgs) -> None:
        if evt.result.reason == speechsdk.ResultReason.RecognizedSpeech and evt.result.text:
            segments.append(_extract_segment_data(evt.result))

    def on_canceled(evt: speechsdk.SpeechRecognitionCanceledEventArgs) -> None:
        details = evt.cancellation_details
        if details.reason == speechsdk.CancellationReason.Error:
            raw = details.error_details or "Azure Speech recognition failed."
            cancel_error["message"] = redact_secrets(raw, settings)
        done_event.set()

    def on_session_stopped(evt: speechsdk.SessionEventArgs) -> None:
        done_event.set()

    speech_recognizer.recognized.connect(on_recognized)
    speech_recognizer.canceled.connect(on_canceled)
    speech_recognizer.session_stopped.connect(on_session_stopped)

    try:
        speech_recognizer.start_continuous_recognition_async().get()
        finished = done_event.wait(timeout=timeout_sec)
        speech_recognizer.stop_continuous_recognition_async().get()
        if not finished:
            raise SpeechServiceError(
                "Azure Speech recognition timed out. Please try a shorter recording.",
                status_code=504,
            )
    finally:
        # Release Windows file handles cleanly before temp WAV deletion
        speech_recognizer.recognized.disconnect_all()
        speech_recognizer.canceled.disconnect_all()
        speech_recognizer.session_stopped.disconnect_all()
        del pronunciation_config
        del speech_recognizer
        del audio_config
        del speech_config
        gc.collect()

    if cancel_error["message"] and not segments:
        msg = cancel_error["message"]
        if "401" in msg or "Unauthorized" in msg or "Authentication" in msg:
            raise SpeechServiceError(
                "Azure Speech authentication failed. Check SPEECH_KEY and SPEECH_REGION in .env.",
                status_code=502,
            )
        raise SpeechServiceError(
            f"Azure Speech error: {msg}",
            status_code=502,
        )

    if not segments:
        raise SpeechServiceError(
            "No speech was detected in your recording. Please check your microphone and speak clearly.",
            status_code=422,
        )

    transcript = " ".join(seg["text"] for seg in segments if seg["text"]).strip()
    all_words: list[dict[str, Any]] = []
    for seg in segments:
        all_words.extend(seg["words"])

    # Compute weighted scores across recognized segments
    total_weight = sum(max(len(seg["words"]), 1) for seg in segments)
    weighted_pron = (
        sum(seg["pronunciation_score"] * max(len(seg["words"]), 1) for seg in segments)
        / total_weight
    )
    weighted_flu = (
        sum(seg["fluency_score"] * max(len(seg["words"]), 1) for seg in segments)
        / total_weight
    )

    scored_words = [w for w in all_words if w.get("error_type") != "Omission"]
    if scored_words:
        overall_acc = sum(w["accuracy_score"] for w in scored_words) / len(scored_words)
    else:
        overall_acc = (
            sum(seg["accuracy_score"] * max(len(seg["words"]), 1) for seg in segments)
            / total_weight
        )

    low_score_words = [
        w for w in scored_words if w["accuracy_score"] < LOW_SCORE_THRESHOLD
    ]

    return {
        "transcript": transcript,
        "pronunciation_score": round(weighted_pron, 1),
        "accuracy_score": round(overall_acc, 1),
        "fluency_score": round(weighted_flu, 1),
        "words": scored_words,
        "low_score_words": low_score_words,
    }


def calculate_speaking_pace(
    word_count: int, duration_sec: float | None
) -> dict[str, Any]:
    """Calculate speaking speed in Words Per Minute (WPM) and pace rating."""
    if not duration_sec or duration_sec <= 0 or word_count <= 0:
        return {
            "wpm": None,
            "label": "Not enough speech",
            "status": "neutral",
            "tip": "Speak a full sentence to measure your speaking pace.",
        }

    wpm = round((word_count / float(duration_sec)) * 60.0)
    if wpm < 95:
        return {
            "wpm": wpm,
            "label": "Too Slow",
            "status": "slow",
            "tip": "Try connecting words smoothly with shorter pauses between phrases.",
        }
    if wpm < 115:
        return {
            "wpm": wpm,
            "label": "Slightly Slow",
            "status": "steady",
            "tip": "Clear and careful pace — pick up the rhythm slightly for natural flow.",
        }
    if wpm <= 155:
        return {
            "wpm": wpm,
            "label": "Ideal Pace",
            "status": "ideal",
            "tip": "Great conversational speed — easy to follow and natural sounding.",
        }
    if wpm <= 175:
        return {
            "wpm": wpm,
            "label": "Slightly Fast",
            "status": "fast",
            "tip": "Good energy — pause briefly on key words so every sound stays crisp.",
        }
    return {
        "wpm": wpm,
        "label": "Too Fast",
        "status": "too_fast",
        "tip": "Slow down a little and pause at commas and periods for clearer pronunciation.",
    }


def assess_free_speaking(wav_path: Path, settings: Settings) -> dict[str, Any]:
    """Assess free speaking recording (up to 30 seconds, unscripted)."""
    duration_sec = validate_wav_file(wav_path, max_duration_sec=35.0)
    result = _run_continuous_assessment(
        wav_path=wav_path,
        settings=settings,
        reference_text=None,
        enable_miscue=False,
        timeout_sec=60.0,
    )
    result["duration_sec"] = duration_sec
    word_count = len(result["words"]) or len(result["transcript"].split())
    result["pace"] = calculate_speaking_pace(word_count, duration_sec)
    return result


def assess_read_aloud(
    wav_path: Path, reference_text: str, settings: Settings
) -> dict[str, Any]:
    """Assess read-aloud recording (up to 2 minutes) against a pasted paragraph."""
    cleaned_ref = (reference_text or "").strip()
    if not cleaned_ref:
        raise SpeechServiceError(
            "Please paste a paragraph to read aloud before recording.",
            status_code=400,
        )
    if len(cleaned_ref) > 4000:
        raise SpeechServiceError(
            "Paragraph is too long (maximum 4,000 characters).",
            status_code=400,
        )

    duration_sec = validate_wav_file(wav_path, max_duration_sec=125.0)
    result = _run_continuous_assessment(
        wav_path=wav_path,
        settings=settings,
        reference_text=cleaned_ref,
        enable_miscue=True,
        timeout_sec=180.0,
    )

    diff = analyze_read_aloud(
        reference_text=cleaned_ref,
        recognized_words=result["words"],
        low_score_threshold=LOW_SCORE_THRESHOLD,
    )

    ref_total = max(diff["counts"]["reference_words"], 1)
    skipped_count = diff["counts"]["skipped"]
    completeness = max(0.0, min(100.0, ((ref_total - skipped_count) / ref_total) * 100.0))

    result["duration_sec"] = duration_sec
    result["completeness_score"] = round(completeness, 1)
    result["read_aloud_diff"] = diff
    word_count = len(result["words"]) or len(result["transcript"].split())
    result["pace"] = calculate_speaking_pace(word_count, duration_sec)
    return result


def synthesize_speech(
    text: str, settings: Settings, voice: str = DEFAULT_VOICE
) -> tuple[bytes, str]:
    """Synthesize English text with Azure Neural TTS and return audio bytes."""
    cleaned = (text or "").strip()
    if not cleaned:
        raise SpeechServiceError("Text for speech playback cannot be empty.", status_code=400)
    if len(cleaned) > 1500:
        raise SpeechServiceError(
            "Text for speech playback is too long (maximum 1,500 characters).",
            status_code=400,
        )
    if not settings.speech_key or not settings.speech_region:
        raise SpeechServiceError(
            "Azure Speech key or region is missing in .env (SPEECH_KEY / SPEECH_REGION).",
            status_code=503,
        )

    selected_voice = voice if voice in ALLOWED_VOICES else DEFAULT_VOICE

    speech_config = speechsdk.SpeechConfig(
        subscription=settings.speech_key,
        region=settings.speech_region,
    )
    speech_config.speech_synthesis_voice_name = selected_voice
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio24Khz96KBitRateMonoMp3
    )

    synthesizer = speechsdk.SpeechSynthesizer(
        speech_config=speech_config,
        audio_config=None,
    )
    try:
        result = synthesizer.speak_text_async(cleaned).get()
        if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            stream = speechsdk.AudioDataStream(result)
            audio_chunks = bytearray()
            chunk = bytes(4096)
            filled = stream.read_data(chunk)
            while filled > 0:
                audio_chunks.extend(chunk[:filled])
                filled = stream.read_data(chunk)
            return bytes(audio_chunks), "audio/mpeg"

        if result.reason == speechsdk.ResultReason.Canceled:
            details = result.cancellation_details
            raw = details.error_details or str(details.reason)
            safe_msg = redact_secrets(raw, settings)
            raise SpeechServiceError(
                f"Azure Text-to-Speech failed: {safe_msg}",
                status_code=502,
            )

        raise SpeechServiceError(
            "Azure Text-to-Speech did not complete.",
            status_code=502,
        )
    finally:
        del synthesizer
        del speech_config
        gc.collect()
