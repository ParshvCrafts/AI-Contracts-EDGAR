"""Which law firms are named in agreements with the secrets clause?   Usage: python firms.py   (offline)

Tests the idea that the clause is one firm's template. Firms are read from the notice section ("with a copy to ..."), which
names both sides' counsel, so this shows who was involved in a deal, not who wrote the clause.
Output: output/firms.csv, one row per firm: agreements signed since 2024 that name it, and how many contain the clause.
"""
import csv, re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import texts
from clauses import flat
from scraper import OUT

SINCE = "2024"
COPY_TO = re.compile(r"with a (?:required )?copy|with copies|copy \(which", re.I)
FIRM = re.compile(r"\b((?:[A-Z][\w’'.-]+,? (?:& |and )?){1,6}LLP)\b")


def firms(doc_id):
    text = flat(texts.load(doc_id))
    found = {name for m in list(COPY_TO.finditer(text))[:6] for name in FIRM.findall(text[m.start(): m.start() + 500])}
    return {re.sub(r"^(?:to|attention|attn):? ", "", n, flags=re.I).replace(",", "").upper().replace(" AND ", " & ").strip() for n in found}


if __name__ == "__main__":
    with open(OUT / "clauses.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["signed"] >= SINCE]
    with ProcessPoolExecutor(8) as ex:
        named = list(ex.map(firms, [r["doc_id"] for r in rows], chunksize=20))
    full = sorted(set().union(*named), key=len)
    short = {n: next((f for f in full if n.endswith(" " + f)), n) for n in full}   # "JANE DOE COOLEY LLP" -> "COOLEY LLP"
    total, having = Counter(), Counter()
    for r, names in zip(rows, named):
        names = {short[n] for n in names}
        total.update(names)
        having.update(names if r["secrets"] else ())
    with open(OUT / "firms.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("firm", "agreements", "with_secrets_clause"), *((n, c, having[n]) for n, c in sorted(total.items(), key=lambda x: (-x[1], x[0])))])
    print(f"{sum(bool(r['secrets']) for r in rows)} agreements with the clause name {sum(v > 0 for v in having.values())} firms; most: {having.most_common(3)}")
