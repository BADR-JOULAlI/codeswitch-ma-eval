"""Baseline lexicale explicable. Elle ne lit que les mots de transcription."""

from __future__ import annotations

import re
import unicodedata

LANGUAGES = ("darija", "arabe_standard", "français", "autre")
PREDICTION_LABELS = (*LANGUAGES, "ambigu")
FRENCH_HINTS = {
    "bonjour", "bonsoir", "merci", "avec", "mais", "donc", "alors", "parce", "que",
    "pourquoi", "comment", "aujourd'hui", "demain", "travail", "école", "voiture",
    "ordinateur", "réunion", "projet", "besoin", "vraiment", "très", "est", "sont",
    "je", "tu", "il", "elle", "nous", "vous", "ils", "elles", "pas", "dans", "pour",
}
DARIJA_HINTS = {
    "واش", "بزاف", "دابا", "غادي", "ديال", "شنو", "فين", "علاش", "كيفاش", "عندي",
    "بغيت", "كنبغي", "ماشي", "مزيان", "خاوتي", "راه", "كاين", "كاينة", "حيت", "هادشي",
    "واخا", "تبارك", "الله", "سلام", "لاباس", "نهار", "بصح", "مغاديش",
}
MSA_HINTS = {
    "هذا", "هذه", "هؤلاء", "الذي", "التي", "الذين", "ذلك", "تلك", "سوف", "إنه",
    "انه", "انها", "ليس", "ليست", "يمكن", "حيث", "لذلك", "اللغة", "العربية", "الفصحى",
    "المعلومات", "المشروع", "المدرسة", "العمل", "اليوم", "غدا", "شكرا",
}
ARABIC_RE = re.compile(r"[\u0600-\u06ff]")
FRENCH_RE = re.compile(r"[àâçéèêëîïôûùüÿœæ]", re.IGNORECASE)
ARABIC_MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")


def normalize_word(text: str) -> str:
    value = unicodedata.normalize("NFC", text).replace("ـ", "").strip().lower()
    value = ARABIC_MARKS.sub("", value)
    value = re.sub(r"^[^\w\u0600-\u06ff]+|[^\w\u0600-\u06ff]+$", "", value)
    return re.sub("[أإآ]", "ا", value)


def predict_word(text: str) -> str:
    """Retourne une langue ou ``ambigu`` quand l’indice lexical est faible."""
    word = normalize_word(text)
    if not word:
        return "ambigu"
    if word in FRENCH_HINTS or FRENCH_RE.search(word):
        return "français"
    darija, msa = word in DARIJA_HINTS, word in MSA_HINTS
    if darija and not msa:
        return "darija"
    if msa and not darija:
        return "arabe_standard"
    # L’alphabet arabe seul ne distingue pas les deux variétés.
    if ARABIC_RE.search(word):
        return "ambigu"
    return "ambigu"


def group_words(words: list[dict], labels: list[str]) -> list[dict]:
    """Regroupe les mots consécutifs de même langue prédite en segments temporels."""
    groups: list[dict] = []
    for word, label in zip(words, labels):
        if groups and groups[-1]["language"] == label:
            groups[-1]["end"] = word["end"]
            groups[-1]["text"] += " " + word["text"]
            groups[-1]["word_count"] += 1
        else:
            groups.append({"start": word["start"], "end": word["end"], "language": label,
                           "text": word["text"], "word_count": 1})
    return groups
