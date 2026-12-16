"""Opt-in retrieval for Portuguese single-field records in controlled projects."""
import math
import re
import unicodedata


def normalize(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", text.casefold())))


def field_name(text):
    key, sep, value = text.partition(":")
    if not sep or not value.strip() or len(text.strip().splitlines()) != 1:
        return ""
    return normalize(key)


def select(query, texts, rank, *, threshold, limit, semantic=False):
    """Return {candidate index: relevance}. Never truncate a conflict group."""
    groups = {}
    for i, text in enumerate(texts):
        name = field_name(text)
        if name:
            groups.setdefault(name, []).append(i)
    if not groups:
        return {}
    parts = re.split(r"\s+e\s+|[;?]+\s*(?=\w)", query.strip().rstrip("?"), flags=re.I)
    if len(parts) > min(limit, 5):
        return {}
    selected = {}
    for part in parts:
        key = re.sub(r"^(?:(?:qual|quais|é|são|quem|o|a|os|as) )+", "", normalize(part))
        if not key:
            return {}
        if key in groups:
            winner, score = key, 1.0
        elif semantic:
            # A request for a different property of a known field is unsafe.
            if any(f" {name} " in f" {key} " for name in groups):
                return {}
            scores = list(rank(part, list(groups)))
            if len(scores) != len(groups) or any(
                    not math.isfinite(s) or not -1 <= s <= 1 for s in scores):
                return {}
            ordered = sorted(zip(scores, groups), reverse=True)
            score, winner = ordered[0]
            if score < threshold or (len(ordered) > 1 and score - ordered[1][0] < .10):
                return {}
        else:
            return {}
        for i in groups[winner]:
            selected[i] = max(selected.get(i, -1), float(score))
        if len(selected) > limit:
            return {}
    return selected
