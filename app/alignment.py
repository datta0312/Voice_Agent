"""Read-aloud word alignment engine.

Compares a reference paragraph against recognized words (with pronunciation scores)
and accurately classifies:
- skipped words (omissions)
- added words (insertions that are not immediate repetitions)
- repeated words (speaker repeated an adjacent word/phrase unnecessarily)
- misread words (substituted words OR words pronounced with accuracy < 60 / Mispronunciation)
"""

from __future__ import annotations

import difflib
import re
from typing import Any

WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")


def normalize_word(word: str) -> str:
    """Normalize a token for fair spoken comparison (lowercase, straight apostrophe)."""
    cleaned = word.replace("’", "'").strip().lower()
    cleaned = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", cleaned)
    return cleaned


def tokenize_reference(text: str) -> list[dict[str, str]]:
    """Extract display + normalized word tokens from reference paragraph."""
    tokens: list[dict[str, str]] = []
    for match in WORD_TOKEN_RE.finditer(text or ""):
        raw = match.group(0)
        norm = normalize_word(raw)
        if norm:
            tokens.append({"display": raw, "norm": norm})
    return tokens


def _align_replace_block(
    ref_slice: list[dict[str, str]], sp_slice: list[dict[str, Any]]
) -> list[tuple[dict[str, str] | None, dict[str, Any] | None]]:
    """Order-preserving similarity alignment inside a replace opcode.

    When reference slice and spoken slice have different lengths (e.g. 'brown fox' vs 'box'),
    matches phonetically/orthographically closer words ('fox' <-> 'box') so the truly skipped
    word ('brown') is reported as skipped instead of substituted.
    """
    m, n = len(ref_slice), len(sp_slice)
    if m == n:
        return list(zip(ref_slice, sp_slice))

    # DP maximizing sum of character similarity ratios (slight penalty for skips/inserts)
    dp = [[0.0] * (n + 1) for _ in range(m + 1)]
    back: list[list[str]] = [[""] * (n + 1) for _ in range(m + 1)]

    for i in range(1, m + 1):
        back[i][0] = "del"
    for j in range(1, n + 1):
        back[0][j] = "ins"

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            sim = difflib.SequenceMatcher(
                None, ref_slice[i - 1]["norm"], sp_slice[j - 1]["norm"]
            ).ratio()
            # Pairing gets a small bonus over skipping+inserting so true substitutions still pair
            pair_score = dp[i - 1][j - 1] + sim + 0.05
            del_score = dp[i - 1][j]
            ins_score = dp[i][j - 1]

            if pair_score >= del_score and pair_score >= ins_score:
                dp[i][j] = pair_score
                back[i][j] = "pair"
            elif del_score >= ins_score:
                dp[i][j] = del_score
                back[i][j] = "del"
            else:
                dp[i][j] = ins_score
                back[i][j] = "ins"

    aligned: list[tuple[dict[str, str] | None, dict[str, Any] | None]] = []
    i, j = m, n
    while i > 0 or j > 0:
        move = back[i][j]
        if move == "pair":
            aligned.append((ref_slice[i - 1], sp_slice[j - 1]))
            i -= 1
            j -= 1
        elif move == "del":
            aligned.append((ref_slice[i - 1], None))
            i -= 1
        else:
            aligned.append((None, sp_slice[j - 1]))
            j -= 1
    aligned.reverse()
    return aligned


def analyze_read_aloud(
    reference_text: str,
    recognized_words: list[dict[str, Any]],
    low_score_threshold: float = 60.0,
) -> dict[str, Any]:
    """Align spoken words to reference text and classify read-aloud errors.

    Args:
        reference_text: Original paragraph pasted by the learner.
        recognized_words: List of dicts from Azure Speech SDK:
            {"word": str, "accuracy_score": float, "error_type": str}
        low_score_threshold: Words below this score are flagged as misread/low-score.

    Returns:
        Dict with keys:
        - skipped: list of skipped word strings
        - added: list of added word strings
        - repeated: list of repeated word strings
        - misread: list of dicts {expected, spoken, accuracy_score, kind}
        - aligned_tokens: ordered list of display items for visual diff rendering
        - counts: summary counts
    """
    ref_tokens = tokenize_reference(reference_text)
    ref_norms = [t["norm"] for t in ref_tokens]

    # Filter out synthetic Azure omission markers if any were already included
    spoken_items: list[dict[str, Any]] = []
    for w in recognized_words:
        err = (w.get("error_type") or "None").strip()
        if err == "Omission":
            continue
        raw_word = str(w.get("word", "")).strip()
        norm = normalize_word(raw_word)
        if not norm:
            continue
        spoken_items.append(
            {
                "word": raw_word,
                "norm": norm,
                "accuracy_score": float(w.get("accuracy_score", 0.0)),
                "error_type": err,
            }
        )

    spoken_norms = [s["norm"] for s in spoken_items]

    matcher = difflib.SequenceMatcher(None, ref_norms, spoken_norms, autojunk=False)

    skipped: list[str] = []
    added: list[str] = []
    repeated: list[str] = []
    misread: list[dict[str, Any]] = []
    aligned_tokens: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                ref_tok = ref_tokens[i1 + offset]
                sp = spoken_items[j1 + offset]
                score = round(sp["accuracy_score"], 1)
                is_mispronounced = (
                    sp["error_type"] == "Mispronunciation"
                    or score < low_score_threshold
                )
                if is_mispronounced:
                    misread.append(
                        {
                            "expected": ref_tok["display"],
                            "spoken": sp["word"],
                            "accuracy_score": score,
                            "kind": "mispronounced",
                        }
                    )
                    aligned_tokens.append(
                        {
                            "status": "misread",
                            "expected": ref_tok["display"],
                            "spoken": sp["word"],
                            "accuracy_score": score,
                        }
                    )
                else:
                    aligned_tokens.append(
                        {
                            "status": "correct",
                            "expected": ref_tok["display"],
                            "spoken": sp["word"],
                            "accuracy_score": score,
                        }
                    )

        elif tag == "delete":
            for idx in range(i1, i2):
                ref_tok = ref_tokens[idx]
                skipped.append(ref_tok["display"])
                aligned_tokens.append(
                    {
                        "status": "skipped",
                        "expected": ref_tok["display"],
                        "spoken": None,
                        "accuracy_score": 0.0,
                    }
                )

        elif tag == "insert":
            prev_ref_norm = ref_norms[i1 - 1] if i1 > 0 else None
            next_ref_norm = ref_norms[i1] if i1 < len(ref_norms) else None
            # Also track recently spoken norms in this insertion span for immediate repeats
            prev_spoken_norm = spoken_norms[j1 - 1] if j1 > 0 else None
            for idx in range(j1, j2):
                sp = spoken_items[idx]
                score = round(sp["accuracy_score"], 1)
                is_repeat = (
                    sp["norm"] == prev_ref_norm
                    or sp["norm"] == next_ref_norm
                    or sp["norm"] == prev_spoken_norm
                    or (
                        idx + 1 < len(spoken_norms)
                        and sp["norm"] == spoken_norms[idx + 1]
                    )
                )
                prev_spoken_norm = sp["norm"]
                if is_repeat:
                    repeated.append(sp["word"])
                    aligned_tokens.append(
                        {
                            "status": "repeated",
                            "expected": None,
                            "spoken": sp["word"],
                            "accuracy_score": score,
                        }
                    )
                else:
                    added.append(sp["word"])
                    aligned_tokens.append(
                        {
                            "status": "added",
                            "expected": None,
                            "spoken": sp["word"],
                            "accuracy_score": score,
                        }
                    )

        elif tag == "replace":
            ref_slice = ref_tokens[i1:i2]
            sp_slice = spoken_items[j1:j2]
            pairs = _align_replace_block(ref_slice, sp_slice)
            prev_norm = ref_norms[i1 - 1] if i1 > 0 else None
            next_ref_norm = ref_norms[i2] if i2 < len(ref_norms) else None

            for ref_tok, sp in pairs:
                if ref_tok is not None and sp is not None:
                    score = round(sp["accuracy_score"], 1)
                    sim = difflib.SequenceMatcher(None, ref_tok["norm"], sp["norm"]).ratio()
                    if sp["norm"] == prev_norm and sim < 0.35:
                        # Speaker repeated the previous word while skipping ref_tok
                        repeated.append(sp["word"])
                        aligned_tokens.append(
                            {
                                "status": "repeated",
                                "expected": None,
                                "spoken": sp["word"],
                                "accuracy_score": score,
                            }
                        )
                        skipped.append(ref_tok["display"])
                        aligned_tokens.append(
                            {
                                "status": "skipped",
                                "expected": ref_tok["display"],
                                "spoken": None,
                                "accuracy_score": 0.0,
                            }
                        )
                    else:
                        misread.append(
                            {
                                "expected": ref_tok["display"],
                                "spoken": sp["word"],
                                "accuracy_score": score,
                                "kind": "substituted",
                            }
                        )
                        aligned_tokens.append(
                            {
                                "status": "misread",
                                "expected": ref_tok["display"],
                                "spoken": sp["word"],
                                "accuracy_score": score,
                            }
                        )
                    prev_norm = sp["norm"]
                elif ref_tok is not None:
                    skipped.append(ref_tok["display"])
                    aligned_tokens.append(
                        {
                            "status": "skipped",
                            "expected": ref_tok["display"],
                            "spoken": None,
                            "accuracy_score": 0.0,
                        }
                    )
                elif sp is not None:
                    score = round(sp["accuracy_score"], 1)
                    if sp["norm"] == prev_norm or sp["norm"] == next_ref_norm:
                        repeated.append(sp["word"])
                        aligned_tokens.append(
                            {
                                "status": "repeated",
                                "expected": None,
                                "spoken": sp["word"],
                                "accuracy_score": score,
                            }
                        )
                    else:
                        added.append(sp["word"])
                        aligned_tokens.append(
                            {
                                "status": "added",
                                "expected": None,
                                "spoken": sp["word"],
                                "accuracy_score": score,
                            }
                        )
                    prev_norm = sp["norm"]

    return {
        "skipped": skipped,
        "added": added,
        "repeated": repeated,
        "misread": misread,
        "aligned_tokens": aligned_tokens,
        "counts": {
            "reference_words": len(ref_tokens),
            "spoken_words": len(spoken_items),
            "skipped": len(skipped),
            "added": len(added),
            "repeated": len(repeated),
            "misread": len(misread),
        },
    }
