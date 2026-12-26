"""How often are the clause rules wrong?   Usage: python -m validation.score [dev|test]   (offline)

Compares each rule with the labels in validation/labels.csv (two passes; where they differ, the item counts as "no").
Precision: of the agreements a rule flags, how many truly have the clause. Recall: of those that have it, how many the rule finds.
"""
import csv, math, sys

import texts
from clauses import RULES, SPLIT, ai_windows, flat
from scraper import HERE


def wilson(k, n, z=1.96):
    """95% interval for a share, reliable for small counts."""
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return mid - half, mid + half


def kappa(pairs):
    n = len(pairs)
    a, b = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
    chance = a * b + (1 - a) * (1 - b)
    return (sum(x == y for x, y in pairs) / n - chance) / (1 - chance)


def load(split):
    with open(HERE / "validation" / "labels.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == split]
    for r in rows:
        sentences = [s for w in ai_windows(flat(texts.load(r["doc_id"])))[0] for s in SPLIT.split(w)]
        r["found"] = {k: next((s for s in sentences if rule(s)), "") for k, rule in RULES.items()}
    return rows


def score(rows, k):
    pairs = [(int(r[f"{k}_1"]), int(r[f"{k}_2"])) for r in rows]
    truth, found = [a and b for a, b in pairs], [bool(r["found"][k]) for r in rows]
    tp = sum(t and f for t, f in zip(truth, found))
    return {"clause": k, "yes": sum(truth), "flagged": sum(found), "correct": tp, "kappa": round(kappa(pairs), 3),
            **{f"precision{s}": round(v, 3) for s, v in zip(("", "_low", "_high"), (tp / max(1, sum(found)), *wilson(tp, sum(found))))},
            **{f"recall{s}": round(v, 3) for s, v in zip(("", "_low", "_high"), (tp / max(1, sum(truth)), *wilson(tp, sum(truth))))}}


if __name__ == "__main__":
    split = sys.argv[1] if len(sys.argv) > 1 else "test"
    rows = load(split)
    out = [score(rows, k) for k in RULES]
    for r in out:
        print(r)
    if split == "test":
        with open(HERE / "validation" / "scores.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
