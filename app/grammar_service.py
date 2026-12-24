"""Grammar and naturalness coaching service with resilient key/provider fallback.

Provider order:
1. Anthropic Python SDK (`claude-haiku-5-5`) with `ANTHROPIC_API_KEY`
2. If it fails with an authentication, billing, rate limit, or server error,
   retry once with `ANTHROPIC_API_KEY_FALLBACK` (Anthropic, or Groq if key starts with `gsk_`)
3. If Anthropic keys are missing or failed, fall back to Groq (`GROQ_API_KEY`)
4. If all fail (or none are configured), return a clear message so the app still
   displays the transcript and pronunciation scores.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import anthropic
from groq import Groq

from app.config import Settings, redact_secrets

SYSTEM_PROMPT = """You are a warm, practical English speaking coach for non-native speakers.
Evaluate the user's SPOKEN English transcript.

Rules:
- Keep the speaker's exact meaning.
- Completely ignore punctuation and capitalization (it comes from speech-to-text).
- Use very simple, friendly English in your explanation.
- Return ONLY a valid JSON object with these exact 4 keys:
  {
    "is_correct": boolean,
    "corrected": "string - grammatically correct version keeping the same meaning",
    "reason": "string - short explanation in simple English (if already correct, say why it sounds good)",
    "more_natural": "string - how a native speaker would naturally say the same idea"
  }
- Do not include markdown, code fences, or extra keys."""


@dataclass
class GrammarOutcome:
    feedback: dict[str, Any] | None
    provider: str | None
    error: str | None
    used_fallback: bool = False


def _parse_grammar_json(raw_text: str) -> dict[str, Any]:
    """Extract and validate the 4 required JSON fields from model output."""
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    # Attempt direct parse; if extra text surrounds JSON, slice first {...} block
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise ValueError("Model response did not contain valid JSON.")
        data = json.loads(match.group(0))

    if not isinstance(data, dict):
        raise ValueError("Model response JSON must be an object.")

    is_correct = data.get("is_correct")
    if isinstance(is_correct, str):
        is_correct = is_correct.strip().lower() in ("true", "yes", "1")
    else:
        is_correct = bool(is_correct)

    corrected = str(data.get("corrected", "")).strip()
    reason = str(data.get("reason", "")).strip()
    more_natural = str(data.get("more_natural", "")).strip()

    if not corrected or not reason or not more_natural:
        raise ValueError("Model JSON was missing one or more required fields.")

    return {
        "is_correct": is_correct,
        "corrected": corrected,
        "reason": reason,
        "more_natural": more_natural,
    }


def _is_retryable_anthropic_error(exc: Exception) -> tuple[bool, str]:
    """Classify Anthropic errors as auth, billing, rate limit, or server errors."""
    if isinstance(exc, anthropic.AuthenticationError):
        return True, "authentication error"
    if isinstance(exc, anthropic.PermissionDeniedError):
        return True, "billing or permission error"
    if isinstance(exc, anthropic.RateLimitError):
        return True, "rate limit error"
    if isinstance(exc, (anthropic.InternalServerError, anthropic.APIConnectionError, anthropic.APITimeoutError)):
        return True, "server or connection error"
    if isinstance(exc, anthropic.APIStatusError):
        status = getattr(exc, "status_code", 0) or 0
        msg_lower = str(exc).lower()
        if status in (401, 402, 403, 429) or status >= 500:
            return True, f"API status {status} error"
        if any(
            kw in msg_lower
            for kw in ("credit", "billing", "balance", "payment", "quota", "overloaded")
        ):
            return True, "billing or quota error"
    return False, "unexpected API error"


def _call_anthropic(api_key: str, model: str, transcript: str) -> dict[str, Any]:
    client = anthropic.Anthropic(api_key=api_key, max_retries=0, timeout=25.0)
    response = client.messages.create(
        model=model,
        max_tokens=512,
        temperature=0.2,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f'Spoken English transcript:\n"{transcript}"\n\nReturn the JSON object only.',
            }
        ],
    )
    text_parts = [
        block.text for block in response.content if getattr(block, "type", "") == "text"
    ]
    return _parse_grammar_json("\n".join(text_parts))


GROQ_BACKUP_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b")


def _call_groq(api_key: str, model: str, transcript: str) -> dict[str, Any]:
    client = Groq(api_key=api_key, max_retries=0, timeout=25.0)
    candidates = [model] + [m for m in GROQ_BACKUP_MODELS if m != model]
    last_exc: Exception | None = None
    for candidate in candidates:
        extra_kwargs: dict[str, Any] = {}
        if candidate.startswith("openai/gpt-oss"):
            extra_kwargs["reasoning_effort"] = "low"
        try:
            completion = client.chat.completions.create(
                model=candidate,
                temperature=0.2,
                max_completion_tokens=1500,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f'Spoken English transcript:\n"{transcript}"\n\nReturn the JSON object only.',
                    },
                ],
                **extra_kwargs,
            )
            content = completion.choices[0].message.content or ""
            return _parse_grammar_json(content)
        except Exception as exc:
            last_exc = exc
            status = getattr(exc, "status_code", None)
            if status in (400, 404) or type(exc).__name__ in ("NotFoundError", "BadRequestError"):
                continue
            raise
    if last_exc:
        raise last_exc
    raise RuntimeError("No Groq models available.")


def analyze_grammar(transcript: str, settings: Settings) -> GrammarOutcome:
    """Analyze spoken English grammar and naturalness with automatic fallback."""
    cleaned = (transcript or "").strip()
    if not cleaned:
        return GrammarOutcome(
            feedback=None,
            provider=None,
            error="No spoken words were detected to check grammar.",
        )

    errors: list[str] = []
    attempted_any = False

    primary_key = settings.anthropic_api_key
    fallback_key = settings.anthropic_api_key_fallback
    groq_key = settings.groq_api_key

    # Build ordered attempt list:
    # 1. Primary Anthropic key (if set)
    # 2. Fallback Anthropic key (only on retryable error if primary ran, or directly if primary blank)
    # 3. Groq fallback key (if Anthropic keys blank or failed)
    primary_failed_retryable = False

    if primary_key:
        attempted_any = True
        try:
            feedback = _call_anthropic(primary_key, settings.claude_model, cleaned)
            return GrammarOutcome(
                feedback=feedback,
                provider=f"Anthropic ({settings.claude_model})",
                error=None,
                used_fallback=False,
            )
        except Exception as exc:
            retryable, reason = _is_retryable_anthropic_error(exc)
            primary_failed_retryable = retryable
            errors.append(f"Primary Claude key failed ({reason})")
            if not retryable:
                # Still allow Groq fallback if configured, but note the non-retryable error
                pass

    should_try_fallback = bool(fallback_key) and (
        not primary_key or primary_failed_retryable
    )
    if should_try_fallback:
        attempted_any = True
        try:
            if fallback_key.startswith("gsk_"):
                feedback = _call_groq(fallback_key, settings.groq_model, cleaned)
                return GrammarOutcome(
                    feedback=feedback,
                    provider=f"Groq Fallback ({settings.groq_model})",
                    error=None,
                    used_fallback=True,
                )
            feedback = _call_anthropic(fallback_key, settings.claude_model, cleaned)
            return GrammarOutcome(
                feedback=feedback,
                provider=f"Anthropic Fallback ({settings.claude_model})",
                error=None,
                used_fallback=True,
            )
        except Exception as exc:
            _, reason = _is_retryable_anthropic_error(exc)
            errors.append(f"Fallback key failed ({reason})")

    if groq_key and groq_key != fallback_key:
        attempted_any = True
        try:
            feedback = _call_groq(groq_key, settings.groq_model, cleaned)
            return GrammarOutcome(
                feedback=feedback,
                provider=f"Groq ({settings.groq_model})",
                error=None,
                used_fallback=bool(primary_key or fallback_key),
            )
        except Exception as exc:
            safe_exc = redact_secrets(type(exc).__name__, settings)
            errors.append(f"Groq fallback failed ({safe_exc})")

    if not attempted_any:
        return GrammarOutcome(
            feedback=None,
            provider=None,
            error=(
                "Grammar feedback is unavailable because no AI API key is configured. "
                "Your transcript and pronunciation scores are still shown above."
            ),
        )

    summary = "; ".join(errors)
    return GrammarOutcome(
        feedback=None,
        provider=None,
        error=(
            f"Grammar feedback could not be generated ({redact_secrets(summary, settings)}). "
            "Your transcript and pronunciation scores are still shown above."
        ),
    )


STORY_SYSTEM_PROMPT = """You are an engaging English language coach who writes short read-aloud stories.
Write a vivid, natural English story for a learner to read out loud in 45 to 75 seconds.

Rules:
- Length: 6 to 8 clear sentences (around 105 to 145 words). Put each sentence on its own line (separated by \\n).
- Adapt vocabulary and sentence structure strictly to the requested difficulty:
  - Easy: everyday words, short clear sentences, simple tenses.
  - Medium: natural conversational storytelling, descriptive verbs, varied sentences.
  - Hard: richer vocabulary, complex phrasing, and natural pronunciation challenges (th, r/l, v/w, multi-syllable words).
- Keep the content wholesome, engaging, and pleasant to read aloud (no bullet points, no markdown, no stage directions).
- Return ONLY a valid JSON object with these exact keys:
  {
    "title": "Short catchy story title (3-6 words)",
    "level": "Easy" | "Medium" | "Hard",
    "text": "The 6 to 8 line story separated by single newlines"
  }"""


class StoryGenerationError(Exception):
    """Raised when AI story generation cannot complete."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _parse_story_json(raw_text: str, difficulty_label: str) -> dict[str, str]:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise ValueError("Story response did not contain valid JSON.")
        data = json.loads(match.group(0))

    if not isinstance(data, dict):
        raise ValueError("Story response JSON must be an object.")

    title = str(data.get("title", "")).strip()
    body = str(data.get("text", "")).strip()
    if not title or not body:
        raise ValueError("Generated story was missing a title or text.")

    # Normalize excessive blank lines; if model returned a single block, put each sentence on its own line
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if len(lines) <= 2:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", " ".join(lines)) if s.strip()]
        if len(sentences) >= 4:
            lines = sentences
    clean_body = "\n".join(lines)

    return {
        "title": title,
        "level": difficulty_label,
        "text": clean_body,
    }


def _call_anthropic_story(
    api_key: str, model: str, topic: str, difficulty_label: str
) -> dict[str, str]:
    client = anthropic.Anthropic(api_key=api_key, max_retries=0, timeout=25.0)
    response = client.messages.create(
        model=model,
        max_tokens=700,
        temperature=0.75,
        system=STORY_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Topic: {topic}\n"
                    f"Difficulty: {difficulty_label}\n\n"
                    "Write a fresh 6 to 8 line read-aloud story and return JSON only."
                ),
            }
        ],
    )
    text_parts = [
        block.text for block in response.content if getattr(block, "type", "") == "text"
    ]
    return _parse_story_json("\n".join(text_parts), difficulty_label)


def _call_groq_story(
    api_key: str, model: str, topic: str, difficulty_label: str
) -> dict[str, str]:
    client = Groq(api_key=api_key, max_retries=0, timeout=30.0)
    candidates = [model] + [m for m in GROQ_BACKUP_MODELS if m != model]
    last_exc: Exception | None = None
    for candidate in candidates:
        extra_kwargs: dict[str, Any] = {}
        if candidate.startswith("openai/gpt-oss"):
            extra_kwargs["reasoning_effort"] = "low"
        try:
            completion = client.chat.completions.create(
                model=candidate,
                temperature=0.75,
                max_completion_tokens=2048,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": STORY_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": (
                            f"Topic: {topic}\n"
                            f"Difficulty: {difficulty_label}\n\n"
                            "Write a fresh 6 to 8 line read-aloud story and return JSON only."
                        ),
                    },
                ],
                **extra_kwargs,
            )
            content = completion.choices[0].message.content or ""
            return _parse_story_json(content, difficulty_label)
        except Exception as exc:
            last_exc = exc
            status = getattr(exc, "status_code", None)
            if status in (400, 404) or type(exc).__name__ in ("NotFoundError", "BadRequestError"):
                continue
            raise
    if last_exc:
        raise last_exc
    raise RuntimeError("No Groq models available.")


def generate_read_aloud_story(
    topic: str, difficulty: str, settings: Settings
) -> dict[str, str]:
    """Generate a fresh 6-8 line Read Aloud story using the configured AI fallback chain."""
    clean_topic = (topic or "").strip()
    if not clean_topic:
        raise StoryGenerationError("Please enter a topic for your story.", status_code=400)
    if len(clean_topic) > 120:
        raise StoryGenerationError("Topic is too long (maximum 120 characters).", status_code=400)

    diff_map = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}
    difficulty_label = diff_map.get((difficulty or "medium").strip().lower(), "Medium")

    primary_key = settings.anthropic_api_key
    fallback_key = settings.anthropic_api_key_fallback
    groq_key = settings.groq_api_key

    primary_failed_retryable = False
    errors: list[str] = []
    attempted_any = False

    if primary_key:
        attempted_any = True
        try:
            return _call_anthropic_story(
                primary_key, settings.claude_model, clean_topic, difficulty_label
            )
        except Exception as exc:
            retryable, reason = _is_retryable_anthropic_error(exc)
            primary_failed_retryable = retryable
            errors.append(reason)

    if fallback_key and (not primary_key or primary_failed_retryable):
        attempted_any = True
        try:
            if fallback_key.startswith("gsk_"):
                return _call_groq_story(
                    fallback_key, settings.groq_model, clean_topic, difficulty_label
                )
            return _call_anthropic_story(
                fallback_key, settings.claude_model, clean_topic, difficulty_label
            )
        except Exception as exc:
            _, reason = _is_retryable_anthropic_error(exc)
            errors.append(reason)

    if groq_key and groq_key != fallback_key:
        attempted_any = True
        try:
            return _call_groq_story(
                groq_key, settings.groq_model, clean_topic, difficulty_label
            )
        except Exception as exc:
            errors.append(redact_secrets(type(exc).__name__, settings))

    if not attempted_any:
        raise StoryGenerationError(
            "Story generator needs an AI key in .env to create custom stories.",
            status_code=503,
        )

    raise StoryGenerationError(
        f"Could not generate a new story right now ({redact_secrets('; '.join(errors), settings)}). Please try again.",
        status_code=502,
    )
