"""Turn each contract text into measurable facts.   Usage: python features.py   (offline, ~1-2 min)

Output: output/features.csv, one row per downloaded contract, with re-filed copies marked in `copy_of`.
Every column is a count or a pattern match on the text, so any value can be checked by opening the contract.
"""
import csv, re, zlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

import texts
from scraper import OUT

# Unambiguous AI vocabulary. "AI" is matched in capitals only; GPU needs a compute sense.
AI = re.compile(r"\bartificial intelligence\b|\bmachine learning\b|\bdeep learning\b|\bneural networks?\b|"
                r"\b(?:large )?language models?\b|\bfoundation models?\b|\bgenerative (?:ai|artificial)\b|"
                r"\bcomputer vision\b|\bnatural language processing\b|\bchatbots?\b|\bai[- ](?:models?|agents?|systems?|"
                r"platforms?|services?|solutions?|tools?|technolog(?:y|ies)|infrastructure|data ?centers?|cloud|compute|workloads?)\b",
                re.I)
AI_CAPS = re.compile(r"\bA\.?I\.?\b(?!\.?\s?[A-Z]\.)|\bLLMs?\b")
COMPUTE = re.compile(r"\bGPUs?\b(?! cart)|\bgraphics processing units?\b|\bNVIDIA\b|\b[HB][123]00\b|\bGB[23]00\b|"
                     r"\bTPUs?\b|\baccelerated computing\b|\bhigh[- ]performance comput(?:e|ing)\b|\bHPC\b", re.I)
REDACTED = re.compile(r"\[\s*(?:\*\s*){1,}\]|\*{3,}|\[\s*redacted\s*\]|\[\s*[\u25cf\u2022]\s*\]", re.I)
MW = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:MWs?|megawatts?)\b", re.I)
MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(thousand|million|billion)?", re.I)

SHINGLE, SKETCH, SAME = 5, 64, 0.95


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def shingles(ws):
    return {zlib.crc32(" ".join(ws[i:i + SHINGLE]).encode()) for i in range(max(0, len(ws) - SHINGLE + 1))}


def dollars(text):
    mult = {"thousand": 1e3, "million": 1e6, "billion": 1e9}
    vals = []
    for n, unit in MONEY.findall(text):
        try:
            vals.append(float(n.replace(",", "")) * mult.get(unit.lower(), 1))
        except ValueError:
            pass
    return max(vals, default=0)


def title(text):
    """First heading-like line that names an instrument, in the first 60 lines."""
    pat = re.compile(r"agreement|contract|order|lease|license|statement of work|warrant|note\b|amendment|addendum|"
                     r"plan of merger|guarant|terms|schedule|memorandum|letter|indenture|plan\b", re.I)
    for line in text.split("\n")[:60]:
        if 5 < len(line) < 160 and pat.search(line) and not re.match(r"(?i)\W*(exhibit|ex-|certain |portions|\[|confidential|table of|pursuant|this |the )", line):
            return line
    return ""


def measure(doc_id):
    t = texts.load(doc_id)
    if not t:
        return None
    ws = words(t)
    if len(ws) < 100:
        return None
    head = t[:6000]
    ai = len(AI.findall(t)) + len(AI_CAPS.findall(t))
    comp = len(COMPUTE.findall(t))
    k = len(ws) / 1000
    mw = [float(x.replace(",", "")) for x in MW.findall(t) if x.strip(",")]
    return {"doc_id": doc_id, "words": len(ws), "text_title": title(t), "ai": ai, "ai_per_1k": round(ai / k, 3),
            "ai_head": len(AI.findall(head)) + len(AI_CAPS.findall(head)), "compute": comp,
            "compute_per_1k": round(comp / k, 3), "compute_head": len(COMPUTE.findall(head)),
            "redactions": len(REDACTED.findall(t)), "max_mw": max(mw, default=0), "max_dollars": dollars(t),
            "_sketch": sorted(shingles(ws))[:SKETCH]}


@lru_cache(maxsize=400)                                # sorted uint32 arrays: ~200 KB per long agreement
def full(doc_id):
    s = shingles(words(texts.load(doc_id)))
    return np.sort(np.fromiter(s, dtype=np.uint32, count=len(s)))


def similarity(a, b):
    """Jaccard similarity of two documents: shared share of all distinct five-word sequences."""
    A, B = full(a), full(b)
    both = len(np.intersect1d(A, B, assume_unique=True))
    return both / (len(A) + len(B) - both)


def copies(sketches, rank):
    """{copy: kept}. Candidate pairs share half their sketch; the pair is confirmed on the full text."""
    post = defaultdict(list)
    for d, sk in sketches.items():
        for v in sk:
            post[v].append(d)
    shared = defaultdict(int)
    for ds in post.values():
        if len(ds) <= 300:
            for i, a in enumerate(ds):
                for b in ds[i + 1:]:
                    shared[a, b] += 1
    mates = defaultdict(set)
    for (a, b), n in shared.items():
        if n * 2 >= SKETCH:
            mates[a].add(b)
            mates[b].add(a)
    kept = {}
    for d in sorted(sketches, key=rank):               # earliest filing first: it becomes the kept copy
        for m in sorted((m for m in mates[d] if rank(m) < rank(d) and m not in kept), key=rank):
            if similarity(d, m) >= SAME:
                kept[d] = m
                break
    return kept


if __name__ == "__main__":
    meta = {r["doc_id"]: r for r in texts.contracts()}
    with ProcessPoolExecutor(6) as ex:
        feats = [f for f in ex.map(measure, sorted(meta), chunksize=40) if f]
    sketches = {f["doc_id"]: f.pop("_sketch") for f in feats}
    dup = copies(sketches, rank=lambda d: (meta[d]["filed"], d))
    cols = ["priority", "doc_type", "company", "form / exhibit", "filed", "url"]
    rows = [{**{c: meta[f["doc_id"]][c] for c in cols}, **f, "copy_of": dup.get(f["doc_id"], "")} for f in feats]
    rows.sort(key=lambda r: (r["filed"], r["doc_id"]))
    with open(OUT / "features.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} contracts measured, {len(dup)} re-filed copies, {len(rows) - len(dup)} unique")
