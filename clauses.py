"""Which merger and acquisition agreements make the seller promise it kept secrets out of AI tools?   Usage: python clauses.py   (offline)

Takes unique M&A agreements since 2023 with 5+ AI mentions and looks for the promise only in text close to an
AI term. Output: output/merger_ai_clauses.csv, one row per agreement, with the matching passage as evidence.
"""
import csv, re
from concurrent.futures import ProcessPoolExecutor

import texts
from features import AI, AI_CAPS
from scraper import OUT

MIN_MENTIONS, WINDOW = 5, 350
CONFIDENTIAL = r"(?:trade secrets?|confidential|proprietary (?:information|data|source)|sensitive|personal (?:data|information)|personally identif\w+)"
PUT = r"(?:input(?:t?ed|t?ing)?|submit(?:s|ted|ting)?|upload(?:ed|ing|s)?|enter(?:ed|ing)|disclos(?:ed|ing))"
TOOL = r"(?:\bAI\b|artificial intelligence|\bLLMs?\b|language models?|machine learning)"
NOT = re.compile(r"\b(?:not|no|never|neither|nor|none|without|prohibit\w*|prevent\w*|restrict\w*|polic(?:y|ies))\b", re.I)
SECRETS = re.compile(  # "... trade secrets ... in any prompts or inputs" | "input ... confidential ... into any AI tool"
    rf"{CONFIDENTIAL}[^;]{{0,320}}?\b(?:in|into|as|via|through)\b[^;,]{{0,45}}\b(?:prompts?|inputs?)\b|"
    rf"\b{PUT}\b[^;]{{0,220}}?{CONFIDENTIAL}[^;]{{0,300}}?\b(?:in|into|to|with)\b[^;]{{0,60}}?{TOOL}", re.I)
EXCEPTION = re.compile(  # "... except in cases where such tools do not use such information to train ..."
    r"\bexcept (?:in (?:cases|instances|circumstances) )?(?:where|to the extent)\b[^.;]{0,330}?\b(?:train|retain)", re.I)


def ai_windows(flat):
    """Merged stretches of text within WINDOW characters of an AI term."""
    spans = sorted(m.span() for p in (AI, AI_CAPS) for m in p.finditer(flat))
    out = []
    for a, b in spans:
        a, b = max(0, a - WINDOW), b + WINDOW
        if out and a <= out[-1][1]:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([a, b])
    return [flat[a:b] for a, b in out]


def no_secrets_promise(text):
    """(passage, has_training_exception) for the first restriction on putting secrets into AI tools, or ("", False)."""
    flat = re.sub(r"\s+", " ", text)
    for w in ai_windows(flat):
        for m in SECRETS.finditer(w):
            before = max(0, m.start() - 420)           # the "has not" often opens a long sentence
            if NOT.search(w[before: m.end()]) and "used in connection with" not in m.group(0):
                passage = w[before: m.end() + 60]
                end = flat.index(passage) + len(passage) - 60
                return passage, bool(EXCEPTION.search(flat[end: end + 450]))
    return "", False


def row(f):
    passage, exception = no_secrets_promise(texts.load(f["doc_id"]))
    return {k: f[k] for k in ("doc_id", "company", "filed", "url", "ai")} \
        | {"no_secrets_in_ai_tools": passage, "except_if_tool_does_not_train": exception}


if __name__ == "__main__":
    with open(OUT / "features.csv", encoding="utf-8") as fh:
        todo = [f for f in csv.DictReader(fh) if f["doc_type"].startswith("Merger") and not f["copy_of"]
                and int(f["ai"]) >= MIN_MENTIONS and f["filed"] >= "2023"]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(row, todo, chunksize=10))
    with open(OUT / "merger_ai_clauses.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for year in sorted({r["filed"][:4] for r in rows}):
        hits = [bool(r["no_secrets_in_ai_tools"]) for r in rows if r["filed"][:4] == year]
        print(f"{year}: {sum(hits)} of {len(hits)} ({sum(hits) / len(hits):.0%})")
    print(f"{sum(r['except_if_tool_does_not_train'] for r in rows)} allow tools that do not train on or keep the input")
