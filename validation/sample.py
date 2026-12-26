"""Draw the random sample that people or models label by codebook.   Usage: python -m validation.sample   (offline)

300 unique agreements signed in 2023 or later that mention AI, chosen at random with a fixed seed. The first 100 are for writing
the rules (dev); the other 200 are only for measuring them (test). The rule's own answers are not in the sheets.
Drawn once, from the corpus as of commit c9c44c8; do not redraw, because the labels belong to this sample.
Output: validation/sample.csv (item, split, doc_id) and cache/label/items-*.txt, 50 items each, with the AI passages.
"""
import csv, random

import texts
from clauses import ai_windows, flat
from scraper import CACHE, HERE, OUT

SEED, DEV, TEST, BATCH = 20261225, 100, 200, 50
SHEETS = CACHE / "label"

if __name__ == "__main__":
    with open(OUT / "clauses.csv", encoding="utf-8") as f:
        pool = sorted(r["doc_id"] for r in csv.DictReader(f) if r["signed"] >= "2023" and int(r["ai_terms"]))
    chosen = random.Random(SEED).sample(pool, DEV + TEST)
    items = [(f"A{i:03d}", "dev" if i <= DEV else "test", d) for i, d in enumerate(chosen, 1)]
    with open(HERE / "validation" / "sample.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("item", "split", "doc_id"), *items])
    SHEETS.mkdir(parents=True, exist_ok=True)
    for b in range(0, len(items), BATCH):
        with open(SHEETS / f"items-{b // BATCH + 1}.txt", "w", encoding="utf-8") as f:
            for item, _, d in items[b:b + BATCH]:
                parts = ai_windows(flat(texts.load(d)))[0]
                f.write(f"\n===== {item} =====\n" + "\n---\n".join(parts) + "\n")
    print(len(pool), "in the pool,", len(items), "sampled")
