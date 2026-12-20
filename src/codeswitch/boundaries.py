"""Mesure d’alignement des frontières temporelles entre mots."""

from __future__ import annotations


def boundaries(words: list[dict], labels: list[str]) -> list[float]:
    """Renvoie le début de chaque mot où la langue change."""
    return [float(words[index]["start"]) for index in range(1, len(words))
            if labels[index] != labels[index - 1]]


def boundary_scores(reference: list[float], predicted: list[float], tolerance: float) -> dict:
    """Appariement glouton au plus proche; chaque frontière sert au plus une fois."""
    candidates = sorted((abs(pred - ref), ref_index, pred_index)
                        for ref_index, ref in enumerate(reference)
                        for pred_index, pred in enumerate(predicted)
                        if abs(pred - ref) <= tolerance)
    used_reference, used_predicted, deltas = set(), set(), []
    for delta, ref_index, pred_index in candidates:
        if ref_index not in used_reference and pred_index not in used_predicted:
            used_reference.add(ref_index)
            used_predicted.add(pred_index)
            deltas.append(delta)
    precision = len(deltas) / len(predicted) if predicted else (1.0 if not reference else 0.0)
    recall = len(deltas) / len(reference) if reference else (1.0 if not predicted else 0.0)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"reference_count": len(reference), "predicted_count": len(predicted),
            "matched": len(deltas),
            "mean_abs_error_seconds": sum(deltas) / len(deltas) if deltas else None,
            "precision": precision, "recall": recall, "f1": f1,
            "tolerance_seconds": tolerance}
