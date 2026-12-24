"""SQLite persistence for practice history and common mistake analytics."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from app.alignment import normalize_word


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    mode TEXT NOT NULL,
    reference_text TEXT,
    transcript TEXT NOT NULL,
    pronunciation_score REAL,
    accuracy_score REAL,
    fluency_score REAL,
    completeness_score REAL,
    words_json TEXT NOT NULL,
    low_score_words_json TEXT NOT NULL,
    grammar_json TEXT,
    grammar_provider TEXT,
    grammar_error TEXT,
    read_aloud_diff_json TEXT,
    duration_sec REAL,
    wpm REAL
);

CREATE INDEX IF NOT EXISTS idx_sessions_created_at ON sessions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_mode ON sessions(mode);
"""


class CoachDatabase:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)
            # Migrate existing databases smoothly if `wpm` column was not yet present
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "wpm" not in cols:
                conn.execute("ALTER TABLE sessions ADD COLUMN wpm REAL")

    def save_session(
        self,
        *,
        mode: str,
        transcript: str,
        pronunciation_score: float | None,
        accuracy_score: float | None,
        fluency_score: float | None,
        completeness_score: float | None = None,
        words: list[dict[str, Any]] | None = None,
        low_score_words: list[dict[str, Any]] | None = None,
        grammar: dict[str, Any] | None = None,
        grammar_provider: str | None = None,
        grammar_error: str | None = None,
        reference_text: str | None = None,
        read_aloud_diff: dict[str, Any] | None = None,
        duration_sec: float | None = None,
        wpm: float | None = None,
    ) -> int:
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO sessions (
                    created_at, mode, reference_text, transcript,
                    pronunciation_score, accuracy_score, fluency_score, completeness_score,
                    words_json, low_score_words_json,
                    grammar_json, grammar_provider, grammar_error,
                    read_aloud_diff_json, duration_sec, wpm
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    mode,
                    reference_text,
                    transcript,
                    pronunciation_score,
                    accuracy_score,
                    fluency_score,
                    completeness_score,
                    json.dumps(words or []),
                    json.dumps(low_score_words or []),
                    json.dumps(grammar) if grammar is not None else None,
                    grammar_provider,
                    grammar_error,
                    json.dumps(read_aloud_diff) if read_aloud_diff is not None else None,
                    duration_sec,
                    wpm,
                ),
            )
            return int(cursor.lastrowid)

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        keys = row.keys()
        wpm_val = row["wpm"] if "wpm" in keys else None
        if wpm_val is None and row["duration_sec"] and row["duration_sec"] > 0:
            words_list = json.loads(row["words_json"] or "[]")
            wc = len(words_list) or len((row["transcript"] or "").split())
            if wc > 0:
                wpm_val = round((wc / float(row["duration_sec"])) * 60.0)
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "mode": row["mode"],
            "reference_text": row["reference_text"],
            "transcript": row["transcript"],
            "pronunciation_score": row["pronunciation_score"],
            "accuracy_score": row["accuracy_score"],
            "fluency_score": row["fluency_score"],
            "completeness_score": row["completeness_score"],
            "words": json.loads(row["words_json"] or "[]"),
            "low_score_words": json.loads(row["low_score_words_json"] or "[]"),
            "grammar": json.loads(row["grammar_json"]) if row["grammar_json"] else None,
            "grammar_provider": row["grammar_provider"],
            "grammar_error": row["grammar_error"],
            "read_aloud_diff": (
                json.loads(row["read_aloud_diff_json"])
                if row["read_aloud_diff_json"]
                else None
            ),
            "duration_sec": row["duration_sec"],
            "wpm": wpm_val,
        }

    def list_sessions(self, limit: int = 50, mode: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM sessions"
        params: list[Any] = []
        if mode in ("free_speaking", "read_aloud"):
            query += " WHERE mode = ?"
            params.append(mode)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_session(self, session_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def delete_session(self, session_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    def clear_sessions(self) -> int:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM sessions")
            return cur.rowcount

    @staticmethod
    def _compute_streak_and_calendar(
        rows: list[sqlite3.Row], today: date | None = None
    ) -> dict[str, Any]:
        """Compute current daily streak, best streak, and last-7-days activity."""
        ref_today = today or datetime.now().date()
        day_counts: Counter[date] = Counter()

        for row in rows:
            raw_ts = row["created_at"]
            if not raw_ts:
                continue
            try:
                dt = datetime.fromisoformat(raw_ts)
                if dt.tzinfo is not None:
                    dt = dt.astimezone()
                day_counts[dt.date()] += 1
            except ValueError:
                continue

        practiced_days = sorted(day_counts.keys())
        practiced_today = ref_today in day_counts

        # Compute best streak across all history
        best_streak = 0
        run = 0
        prev_d: date | None = None
        for d in practiced_days:
            if prev_d is not None and (d - prev_d).days == 1:
                run += 1
            else:
                run = 1
            if run > best_streak:
                best_streak = run
            prev_d = d

        # Compute current streak (counting back from today, or yesterday if not yet practiced today)
        current_streak = 0
        if practiced_today:
            cursor = ref_today
            while cursor in day_counts:
                current_streak += 1
                cursor -= timedelta(days=1)
        elif (ref_today - timedelta(days=1)) in day_counts:
            cursor = ref_today - timedelta(days=1)
            while cursor in day_counts:
                current_streak += 1
                cursor -= timedelta(days=1)

        last_7_days = []
        for offset in range(6, -1, -1):
            d = ref_today - timedelta(days=offset)
            last_7_days.append(
                {
                    "date": d.isoformat(),
                    "day_label": d.strftime("%a"),
                    "is_today": d == ref_today,
                    "active": d in day_counts,
                    "sessions": day_counts.get(d, 0),
                }
            )

        return {
            "current_streak": current_streak,
            "best_streak": best_streak,
            "practiced_today": practiced_today,
            "total_active_days": len(practiced_days),
            "last_7_days": last_7_days,
        }

    def get_common_mistakes(self) -> dict[str, Any]:
        """Aggregate pronunciation weak words, grammar corrections, trends, and streaks."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM sessions ORDER BY id DESC").fetchall()

        total_sessions = len(rows)
        pron_scores: list[float] = []
        acc_scores: list[float] = []
        flu_scores: list[float] = []
        wpm_values: list[float] = []

        # Track mispronounced words (< 60)
        word_scores_map: dict[str, list[float]] = defaultdict(list)
        word_display: dict[str, str] = {}
        word_last_seen: dict[str, str] = {}

        # Track grammar issues
        grammar_issues: list[dict[str, Any]] = []
        reason_counter: Counter[str] = Counter()

        # Track read-aloud error counts
        skipped_counter: Counter[str] = Counter()
        added_counter: Counter[str] = Counter()
        repeated_counter: Counter[str] = Counter()
        misread_counter: Counter[str] = Counter()

        for row in rows:
            if row["pronunciation_score"] is not None:
                pron_scores.append(float(row["pronunciation_score"]))
            if row["accuracy_score"] is not None:
                acc_scores.append(float(row["accuracy_score"]))
            if row["fluency_score"] is not None:
                flu_scores.append(float(row["fluency_score"]))

            row_dict = self._row_to_dict(row)
            if row_dict["wpm"] is not None:
                wpm_values.append(float(row_dict["wpm"]))

            low_words = row_dict["low_score_words"]
            for w in low_words:
                raw = str(w.get("word", "")).strip()
                norm = normalize_word(raw)
                if not norm:
                    continue
                word_scores_map[norm].append(float(w.get("accuracy_score", 0.0)))
                word_display.setdefault(norm, raw)
                word_last_seen.setdefault(norm, row["created_at"])

            if row_dict["grammar"]:
                grammar = row_dict["grammar"]
                if grammar and grammar.get("is_correct") is False:
                    reason = str(grammar.get("reason", "")).strip()
                    if reason:
                        reason_counter[reason] += 1
                    grammar_issues.append(
                        {
                            "session_id": row["id"],
                            "created_at": row["created_at"],
                            "original": row["transcript"],
                            "corrected": grammar.get("corrected", ""),
                            "more_natural": grammar.get("more_natural", ""),
                            "reason": reason,
                        }
                    )

            if row_dict["read_aloud_diff"]:
                diff = row_dict["read_aloud_diff"]
                for w in diff.get("skipped", []):
                    norm = normalize_word(str(w))
                    if norm:
                        skipped_counter[norm] += 1
                for w in diff.get("added", []):
                    norm = normalize_word(str(w))
                    if norm:
                        added_counter[norm] += 1
                for w in diff.get("repeated", []):
                    norm = normalize_word(str(w))
                    if norm:
                        repeated_counter[norm] += 1
                for item in diff.get("misread", []):
                    exp = normalize_word(str(item.get("expected", "")))
                    if exp:
                        misread_counter[exp] += 1

        # Build chronological progress trend (last 30 sessions, oldest -> newest)
        trend_rows = list(reversed(rows[:30]))
        progress_trend: list[dict[str, Any]] = []
        for idx, row in enumerate(trend_rows, start=1):
            rd = self._row_to_dict(row)
            progress_trend.append(
                {
                    "index": idx,
                    "session_id": rd["id"],
                    "created_at": rd["created_at"],
                    "mode": rd["mode"],
                    "pronunciation": rd["pronunciation_score"],
                    "accuracy": rd["accuracy_score"],
                    "fluency": rd["fluency_score"],
                    "wpm": rd["wpm"],
                }
            )

        streak = self._compute_streak_and_calendar(rows)

        pronunciation_mistakes = [
            {
                "word": word_display[norm],
                "count": len(scores),
                "avg_score": round(sum(scores) / len(scores), 1),
                "lowest_score": round(min(scores), 1),
                "last_seen": word_last_seen[norm],
            }
            for norm, scores in word_scores_map.items()
        ]
        pronunciation_mistakes.sort(key=lambda x: (-x["count"], x["avg_score"]))

        def _top_counter(c: Counter[str], n: int = 10) -> list[dict[str, Any]]:
            return [{"word": w, "count": cnt} for w, cnt in c.most_common(n)]

        return {
            "summary": {
                "total_sessions": total_sessions,
                "avg_pronunciation": round(sum(pron_scores) / len(pron_scores), 1)
                if pron_scores
                else None,
                "avg_accuracy": round(sum(acc_scores) / len(acc_scores), 1)
                if acc_scores
                else None,
                "avg_fluency": round(sum(flu_scores) / len(flu_scores), 1)
                if flu_scores
                else None,
                "avg_wpm": round(sum(wpm_values) / len(wpm_values))
                if wpm_values
                else None,
                "grammar_mistakes_count": len(grammar_issues),
                "unique_weak_words": len(pronunciation_mistakes),
            },
            "streak": streak,
            "progress_trend": progress_trend,
            "mispronounced_words": pronunciation_mistakes[:20],
            "grammar_mistakes": grammar_issues[:15],
            "top_grammar_reasons": [
                {"reason": r, "count": cnt} for r, cnt in reason_counter.most_common(8)
            ],
            "read_aloud_patterns": {
                "skipped": _top_counter(skipped_counter),
                "added": _top_counter(added_counter),
                "repeated": _top_counter(repeated_counter),
                "misread": _top_counter(misread_counter),
            },
        }
