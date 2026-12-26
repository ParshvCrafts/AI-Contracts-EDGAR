"""Share of all acquisition agreements with each AI clause, corrected for the rules' measured errors.
Usage: python -m validation.estimate   (offline)

The rules read every agreement but make mistakes; the labels are more accurate but cover a random sample. The difference
estimator combines them: the rule's count over all agreements, plus the average (label - rule) in the held-out test sample
scaled up to every agreement that mentions AI. Intervals resample the test sample and the agreements (2,000 bootstrap draws).
Agreements with no AI term count as having no AI clause. Labeled agreements that the
corpus no longer contains (repeats and related documents found after labeling) are skipped. Output: output/clause_estimates.csv
"""
import csv

import numpy as np

from clauses import RULES
from scraper import HERE, OUT

DRAWS, SEED = 2000, 20261225
YEARS = ("2023", "2024", "2025", "2026")


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def estimate(rule, mentions, errors):
    """rule: 0/1 per agreement; mentions: 0/1 per agreement; errors: label - rule per sampled agreement."""
    return rule.mean() + mentions.mean() * errors.mean()


if __name__ == "__main__":
    rng = np.random.default_rng(SEED)
    rows = {r["doc_id"]: r for r in read(OUT / "clauses.csv")}
    test = [r for r in read(HERE / "validation" / "labels.csv") if r["split"] == "test" and r["doc_id"] in rows]
    print(len(test), "test items are in the corpus")
    out = []
    for clause in RULES:
        for year in YEARS:
            part = [r for r in rows.values() if r["signed"][:4] == year]
            rule = np.array([bool(r[clause]) for r in part], float)
            mentions = np.array([int(r["ai_terms"]) > 0 for r in part], float)
            errors = np.array([int(t[f"{clause}_1"]) * int(t[f"{clause}_2"]) - bool(rows[t["doc_id"]][clause])
                               for t in test if rows[t["doc_id"]]["signed"][:4] == year], float)
            draws = []
            for _ in range(DRAWS):
                i, j = rng.integers(len(part), size=len(part)), rng.integers(len(errors), size=len(errors))
                draws.append(estimate(rule[i], mentions[i], errors[j]))
            low, high = np.percentile(draws, [2.5, 97.5])
            out.append({"clause": clause, "year": year, "agreements": len(part), "mention_ai": int(mentions.sum()), "test_items": len(errors),
                        "rule_count": int(rule.sum()), "rule_share": round(rule.mean(), 4),
                        "corrected_share": round(estimate(rule, mentions, errors), 4), "low": round(max(low, 0), 4), "high": round(high, 4)})
    with open(OUT / "clause_estimates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for r in out:
        print(f"{r['clause']:14} {r['year']}  rule {r['rule_share']:6.1%}  corrected {r['corrected_share']:6.1%} "
              f"({r['low']:.1%} to {r['high']:.1%}), {r['test_items']} test items")
