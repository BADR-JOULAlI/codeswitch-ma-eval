"""Métriques de classification de mots, ASR et frontières temporelles."""

from __future__ import annotations

import re
import unicodedata

LANGUAGES = ("darija", "arabe_standard", "français", "autre")
TARGET_LANGUAGES = set(LANGUAGES[:3])
ARABIC_MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("ـ", "")
    text = ARABIC_MARKS.sub("", text)
    text = re.sub("[أإآ]", "ا", text)
    return " ".join(text.lower().split())


def edit_distance(a: list[str], b: list[str]) -> int:
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def text_units(text: str, metric: str) -> list[str]:
    value = normalize_text(text)
    if metric == "wer":
        return value.split()
    return [char for char in value if not char.isspace()]


def error_rate(pairs: list[tuple[str, str]], metric: str) -> dict:
    errors = total = 0
    for reference, hypothesis in pairs:
        ref, hyp = text_units(reference, metric), text_units(hypothesis, metric)
        errors += edit_distance(ref, hyp)
        total += len(ref)
    return {"errors": errors, "units": total, "rate": errors / total if total else None}


def classification_scores(gold: list[str], predicted: list[str]) -> dict:
    result = {}
    for language in LANGUAGES:
        tp = sum(g == language and p == language for g, p in zip(gold, predicted))
        fp = sum(g != language and p == language for g, p in zip(gold, predicted))
        fn = sum(g == language and p != language for g, p in zip(gold, predicted))
        support = sum(g == language for g in gold)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        result[language] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
    present = [x for x in result.values() if x["support"]]
    result["macro_presentes"] = {key: sum(row[key] for row in present) / len(present) if present else 0.0
                                 for key in ("precision", "recall", "f1")}
    return result


