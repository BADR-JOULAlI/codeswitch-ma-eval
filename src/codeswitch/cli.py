"""Interface en ligne de commande du prototype."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from .boundaries import boundary_scores, boundaries
from .metrics import LANGUAGES, TARGET_LANGUAGES, classification_scores, error_rate
from .rules import PREDICTION_LABELS, group_words, predict_word


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Ligne {number}: JSON invalide: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"Ligne {number}: objet JSON attendu.")
            row["_line"] = number
            rows.append(row)
    return rows


def validate_rows(rows: list[dict]) -> list[str]:
    errors, ids, split_by_speaker = [], set(), defaultdict(set)
    for row in rows:
        line = row["_line"]
        rid, split = row.get("id"), row.get("split")
        if not isinstance(rid, str) or not rid:
            errors.append(f"Ligne {line}: id non vide requis.")
        elif rid in ids:
            errors.append(f"Ligne {line}: id dupliqué {rid!r}.")
        else:
            ids.add(rid)
        if split not in {"train", "validation", "test"}:
            errors.append(f"Ligne {line}: split doit être train, validation ou test.")
        speaker = row.get("speaker_id")
        if speaker and isinstance(split, str):
            split_by_speaker[speaker].add(split)
        for field in ("reference_transcript", "predicted_transcript"):
            if not isinstance(row.get(field), str):
                errors.append(f"Ligne {line}: {field} doit être une chaîne.")
        words = row.get("words")
        if not isinstance(words, list) or not words:
            errors.append(f"Ligne {line}: words doit être une liste non vide.")
            continue
        previous_end = -1.0
        for index, word in enumerate(words, 1):
            where = f"Ligne {line}, mot {index}"
            if not isinstance(word, dict):
                errors.append(f"{where}: objet attendu.")
                continue
            start, end = word.get("start"), word.get("end")
            if (not isinstance(start, (int, float)) or isinstance(start, bool) or
                    not isinstance(end, (int, float)) or isinstance(end, bool) or
                    start < 0 or end <= start):
                errors.append(f"{where}: start/end invalides (secondes, end > start requis).")
            elif start < previous_end:
                errors.append(f"{where}: les mots doivent être triés et sans chevauchement.")
            else:
                previous_end = end
            if not isinstance(word.get("text"), str) or not word["text"].strip():
                errors.append(f"{where}: text non vide requis.")
            if not isinstance(word.get("asr_text"), str):
                errors.append(f"{where}: asr_text doit être une chaîne (vide autorisée).")
            if word.get("reference_language") not in LANGUAGES:
                errors.append(f"{where}: reference_language invalide: {LANGUAGES}.")
            prediction = word.get("predicted_language")
            if prediction is not None and prediction not in PREDICTION_LABELS:
                errors.append(f"{where}: predicted_language doit être null ou l’une de {PREDICTION_LABELS}.")
    for speaker, splits in split_by_speaker.items():
        if len(splits) > 1:
            errors.append(f"Locuteur {speaker!r} présent dans plusieurs partitions: {sorted(splits)}.")
    return errors


def analyze(rows: list[dict], split: str, tolerance: float, use_annotated: bool) -> str:
    chosen = [row for row in rows if row["split"] == split]
    if not chosen:
        raise ValueError(f"Aucune ligne dans la partition {split!r}.")
    gold, pred, all_pairs = [], [], []
    strata = {"monolingues": [], "code-switchés": []}
    boundary_parts, mistakes, grouped = [], [], []
    for row in chosen:
        words = row["words"]
        gold_labels = [word["reference_language"] for word in words]
        if use_annotated:
            missing = [i for i, word in enumerate(words, 1) if word.get("predicted_language") is None]
            if missing:
                raise ValueError(f"{row['id']}: predicted_language manquant aux mots {missing}.")
            labels = [word["predicted_language"] for word in words]
        else:
            labels = [predict_word(word["text"]) for word in words]
        gold.extend(gold_labels)
        pred.extend(labels)
        # Apparier les frontières à l’intérieur de chaque enregistrement évite
        # qu’un timestamp d’un clip soit rapproché de celui d’un autre clip.
        boundary_parts.append(boundary_scores(boundaries(words, gold_labels),
                                              boundaries(words, labels), tolerance))
        grouped.append((row["id"], group_words(words, labels)))
        for word, label in zip(words, labels):
            if word["reference_language"] != label:
                mistakes.append((row["id"], word["start"], word["text"], word["reference_language"], label))
        pair = (row["reference_transcript"], row["predicted_transcript"])
        all_pairs.append(pair)
        languages = set(gold_labels) & TARGET_LANGUAGES
        strata["code-switchés" if len(languages) > 1 else "monolingues"].append(pair)

    scores = classification_scores(gold, pred)
    reference_count = sum(part["reference_count"] for part in boundary_parts)
    predicted_count = sum(part["predicted_count"] for part in boundary_parts)
    matched = sum(part["matched"] for part in boundary_parts)
    precision = matched / predicted_count if predicted_count else (1.0 if reference_count == 0 else 0.0)
    recall = matched / reference_count if reference_count else (1.0 if predicted_count == 0 else 0.0)
    bscore = {"reference_count": reference_count, "predicted_count": predicted_count,
              "matched": matched,
              "mean_abs_error_seconds": (
                  sum((part["mean_abs_error_seconds"] or 0.0) * part["matched"]
                      for part in boundary_parts) / matched if matched else None),
              "precision": precision, "recall": recall,
              "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0}
    report = [f"# Rapport — partition `{split}`", "",
              f"Enregistrements: {len(chosen)}; mots annotés: {len(gold)}.",
              f"Détecteur de langue: {'labels fournis' if use_annotated else 'baseline textuelle à règles'}.",
              "Aucun signal audio, modèle ASR ou modèle entraîné n’a été utilisé.", "",
              "## Détection de langue par mot", "",
              "La classe `ambigu` compte comme prédiction incorrecte pour une langue de référence; son taux est indiqué séparément.", "",
              "| Langue de référence | Précision | Rappel | F1 | Support |", "|---|---:|---:|---:|---:|"]
    for language in LANGUAGES:
        row = scores[language]
        report.append(f"| {language} | {row['precision']:.3f} | {row['recall']:.3f} | {row['f1']:.3f} | {row['support']} |")
    macro = scores["macro_presentes"]
    support = sum(scores[language]["support"] for language in LANGUAGES)
    report.append(f"| **Macro (langues présentes)** | {macro['precision']:.3f} | {macro['recall']:.3f} | {macro['f1']:.3f} | {support} |")
    report += ["", f"Part de prédictions ambiguës: {sum(label == 'ambigu' for label in pred) / len(pred):.3f}.",
               "", "## WER et CER", "",
               "Les groupes monolingue/code-switché sont des enregistrements classés d’après leurs langues de référence; les taux sont calculés sur leur transcription complète.", "",
               "| Groupe | WER | CER | Enregistrements |", "|---|---:|---:|---:|"]
    for name, pairs in [("Global", all_pairs), *strata.items()]:
        wer, cer = error_rate(pairs, "wer"), error_rate(pairs, "cer")
        report.append(f"| {name} | {_rate(wer)} | {_rate(cer)} | {len(pairs)} |")
    report += ["", "## Frontières temporelles", "",
               f"Tolérance d’appariement: {tolerance:.3f} s. Une frontière est le début d’un mot où l’étiquette change.", "",
               "| Mesure | Valeur |", "|---|---:|",
               f"| Frontières de référence | {bscore['reference_count']} |",
               f"| Frontières prédites | {bscore['predicted_count']} |",
               f"| Appariées dans la tolérance | {bscore['matched']} |",
               f"| Précision / rappel / F1 | {bscore['precision']:.3f} / {bscore['recall']:.3f} / {bscore['f1']:.3f} |",
               f"| Erreur absolue moyenne des appariées | {_seconds(bscore['mean_abs_error_seconds'])} |",
               "", "## Segments regroupés par langue prédite", ""]
    for rid, groups in grouped:
        description = "; ".join(f"{g['start']:.2f}–{g['end']:.2f}s {g['language']} ({g['word_count']} mot(s)): {g['text']}" for g in groups)
        report.append(f"- `{rid}` — {description}")
    report += ["", "## Erreurs de langue représentatives", ""]
    if mistakes:
        for rid, start, text, expected, got in mistakes[:25]:
            report.append(f"- `{rid}` à {start:.2f}s, «{text}»: référence `{expected}`, prédiction `{got}`.")
        if len(mistakes) > 25:
            report.append(f"- … {len(mistakes) - 25} autres erreurs.")
    else:
        report.append("Aucune erreur de langue dans cette partition.")
    report += ["", "## Limites et interprétation", "",
               "La baseline est lexicale et déterministe. Elle reconnaît quelques indices français, darija et arabe standard; les mots inconnus deviennent `ambigu`. L’alphabet arabe seul ne distingue pas de façon fiable la darija de l’arabe standard. Les mots partagés, variantes orthographiques et changements à l’intérieur d’un mot aggravent cette limite.",
               "WER/CER utilisent les transcriptions complètes fournies et la normalisation décrite dans README.md. La comparaison mono/code-switch est agrégée par enregistrement. Les frontières dépendent de l’alignement des mots et de la tolérance. Le jeu fictif ne permet aucune conclusion scientifique.", ""]
    return "\n".join(report)


def _rate(result: dict) -> str:
    return "—" if result["rate"] is None else f"{result['rate']:.3f} ({result['errors']}/{result['units']})"


def _seconds(value: float | None) -> str:
    return "—" if value is None else f"{value:.3f} s"


def main() -> int:
    parser = argparse.ArgumentParser(prog="codeswitch", description="Évalue des transcriptions annotées, sans analyse du signal audio.")
    sub = parser.add_subparsers(dest="command", required=True)
    validator = sub.add_parser("validate", help="Valider un fichier JSONL")
    validator.add_argument("data", type=Path)
    evaluator = sub.add_parser("evaluate", help="Évaluer et écrire un rapport Markdown")
    evaluator.add_argument("data", type=Path)
    evaluator.add_argument("--split", choices=("train", "validation", "test"), default="test")
    evaluator.add_argument("--tolerance", type=float, default=0.30, help="Tolérance de frontière en secondes")
    evaluator.add_argument("--predictions", choices=("rules", "annotated"), default="rules")
    evaluator.add_argument("--out", type=Path, default=Path("outputs/report.md"))
    args = parser.parse_args()
    try:
        rows = load_jsonl(args.data)
        errors = validate_rows(rows)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 2
        if args.command == "validate":
            print(f"JSONL valide : {len(rows)} enregistrement(s). Pas de vérification audio effectuée.")
            return 0
        if args.tolerance < 0:
            raise ValueError("La tolérance doit être positive ou nulle.")
        report = analyze(rows, args.split, args.tolerance, args.predictions == "annotated")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(f"Rapport écrit dans {args.out}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
