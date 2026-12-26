"""How many agreements does the corpus miss?   Usage: python -m validation.coverage   (offline, needs the text cache)

The contract searches in scraper.py were built separately, from AI terms. Every acquisition agreement they found
should also be in data/corpus.csv. Output: output/coverage.json. This tests agreements that match an AI search only.
"""
import json

import pandas as pd

import agreements, corpus, texts
from scraper import OUT


def eligible(row):
    head = agreements.opening(texts.load(row.doc_id) or "")
    kind, amendment = agreements.classify(head)
    signed = agreements.signed(head, row.filed)
    return row.words >= agreements.MIN_WORDS and kind != "other" and not amendment and (not signed or signed >= str(corpus.FIRST_YEAR))


if __name__ == "__main__":
    f = pd.read_csv(OUT / "features.csv")
    f = f[f.doc_type.str.startswith("Merger") & (f.filed >= str(corpus.FIRST_YEAR))]
    f = f[[eligible(r) for r in f.itertuples()]]
    missed = f[~f.doc_id.isin({r["doc_id"] for r in corpus.rows()})]
    signed_phrase = sum("in witness whereof" in " ".join(texts.load(d).lower().split()) for d in missed.doc_id)
    result = {"found_by_other_searches": len(f), "in_corpus": len(f) - len(missed), "missed": len(missed),
              "missed_containing_in_witness_whereof": signed_phrase, "missed_doc_ids": sorted(missed.doc_id)}
    (OUT / "coverage.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
