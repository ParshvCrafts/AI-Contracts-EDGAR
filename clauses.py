"""Which AI clauses does each acquisition agreement contain?   Usage: python clauses.py   (offline)

Reads the unique agreements from output/agreements.csv and applies four text rules to the passages around AI terms.
The clause definitions are in validation/CODEBOOK.md; validation/score.py measures how often each rule is wrong.
Output: output/clauses.csv, one row per agreement, with the sentence that triggered each rule as evidence.
"""
import csv, re
from concurrent.futures import ProcessPoolExecutor

import texts
from features import AI, AI_CAPS
from scraper import OUT

WINDOW = 350
COMPANY_NAME = re.compile(r"\bA\.?I\.?,? (?:Inc|Corp|LLC|L\.L\.C|Ltd|Limited|Holdings?|Acquisition|Group|Merger|Parent|Labs|Pte|PBC)\b", re.I)
TRANSLATION = re.compile(r"translation prepared by artificial intelligence", re.I)
PHRASES = {"has_ai_phrase": re.compile(r"\bartificial intelligence\b", re.I), "has_generative": re.compile(r"\bgenerative (?:ai|artificial intelligence)\b", re.I),
           "has_open_source": re.compile(r"\bopen[- ]source\b", re.I)}

# Building blocks. A rule is a test on one sentence: it must name an AI tool and contain the clause's own vocabulary.
TOOL = r"(?:\bA\.?I\.?\b|\bAI/ML\b|artificial intelligence|\bLLMs?\b|language models?|machine learning|\bGenAI\b|generative)"
SECRET = (r"(?:trade secrets?|know-how|confidential|proprietary|sensitive|source code|private information|personal(?:ly)? (?:data|information|identif\w+)|"
          r"(?:company|customer|business|user|owned|other)[- ](?:owned )?(?:data|information|intellectual property))")
NOT = r"(?:\b(?:not|no|never|neither|nor|none|without|prohibit\w*|prevent\w*|restrict\w*|refrain\w*|avoid)\b)"
SPLIT = re.compile(r"(?<=[a-z\d)”\"])\.\s+(?=(?:-? ?\d{1,3} ?-? )?[A-Z(“\"])|(?<=[a-z\d)”\"])\.\s+(?=(?:-? ?\d{1,3} ?-? |Section )?\(?\d)")
PUT = r"(?:input(?:t?ed|t?ing)?|submit(?:s|ted|ting)?|upload(?:ed|ing)?|enter(?:ed|ing)|includ(?:e|ed|es|ing)|disclos(?:e|ed|ing)|provid(?:e|ed|ing)|ma(?:d|k)e available|shar(?:e|ed|ing)|transmitt?(?:ed)?|expos(?:e|ed))"
MAKE = r"(?:creat(?:e|ed|ing|ion)|develop(?:ed|ing|ment)?|generat(?:e|ed|ing|ion)|author(?:ed|ing|ship)?|conce(?:ive|ived|ption)|writ(?:e|ten|ing)|invent(?:ed|ion)?|reduc(?:e|ed) to practice)"
WORK = r"(?:intellectual property|\bIP\b|software|source code|\bcode\b|content|\bworks?\b|\bmaterials\b|patents?|inventions?|deliverables)"


def rx(*patterns):
    return re.compile("|".join(patterns), re.I)


HAS_TOOL, HAS_NOT = rx(TOOL), rx(NOT)
SECRETS = rx(
    rf"{SECRET}[^;]{{0,350}}?\b(?:in|into|as|to|through|via)\b[^;,]{{0,60}}\b(?:prompts?|inputs?)\b",             # secrets ... in any prompts or inputs
    rf"\b(?:prompts?|inputs?)\b[^;]{{0,120}}\b(?:contain|includ)\w*[^;]{{0,120}}{SECRET}",                        # inputs that contain secrets
    rf"\b(?:contain|includ)\w*[^;]{{0,60}}\b(?:prompts?|inputs?)\b[^;]{{0,120}}{SECRET}",
    rf"\b{PUT}\b[^;]{{0,40}}\bto\b[^;]{{0,60}}{TOOL}[^;]{{0,80}}{SECRET}",                                        # provided to any AI vendor any secrets
    rf"{SECRET}[^;]{{0,200}}?\bin connection with any\b[^;]{{0,50}}{TOOL}",
    rf"{TOOL}[^;]{{0,60}}\bprohibit\w*[^;]{{0,200}}{SECRET}",                                                     # AI vendor terms prohibit use of our secrets
    rf"\b{PUT}\b[^;]{{0,250}}?{SECRET}[^;]{{0,300}}?\b(?:in|into|to|with|by)\b[^;,]{{0,70}}?{TOOL}",              # submitted secrets ... to any AI tool
    rf"{SECRET}[^;]{{0,250}}?\b(?:been|be|is|are|was|were)\b[^;]{{0,40}}\b{PUT}\b[^;]{{0,120}}?\b(?:in|into|to|with)\b[^;]{{0,70}}?{TOOL}",
    rf"\bus(?:e|ed|ing)\b[^;]{{0,120}}?{SECRET}[^;]{{0,200}}?\b(?:with|in connection with|as (?:part of )?(?:an? )?(?:input|prompt))\b[^;]{{0,70}}?{TOOL}",
    rf"\b(?:permit|authoriz|allow)\w*\b[^;]{{0,200}}?(?:{SECRET}|\bdata\b)[^;]{{0,250}}?\b(?:train\w*|training data)\b[^;]{{0,80}}\b(?:other|third)\b",
    rf"\b(?:permit|authoriz|allow)\w*\b[^;]{{0,100}}\b(?:vendor|third party|other person|provider)\b[^;]{{0,120}}{SECRET}[^;]{{0,200}}\btrain",       # let others train on our data
    rf"{TOOL}[^;]{{0,250}}\b(?:result(?:ed|s)? in|caus(?:e|ed|es)|manner that)\b[^;]{{0,160}}\b(?:disclos\w+|loss|leak\w*)\b[^;]{{0,120}}{SECRET}")
CREATION = rx(
    rf"\b(?:us(?:e|ed|es|ing)|utiliz\w+|employ\w*|leverag\w+)\b[^;]{{0,120}}?{TOOL}[^;]{{0,320}}?\b(?:to|in|for)\b[^;]{{0,80}}?\b{MAKE}\b[^;]{{0,140}}?{WORK}",
    rf"{TOOL}[^;]{{0,120}}\bused\b[^;]{{0,60}}\b(?:to|in)\b[^;]{{0,40}}\b{MAKE}\b[^;]{{0,140}}?{WORK}",
    rf"{WORK}[^;]{{0,220}}?\b{MAKE}\b[^;]{{0,120}}?\b(?:by|with|using|through|from|use of)\b[^;]{{0,80}}?{TOOL}",
    rf"\b(?:contain|incorporat|embod|compris)\w*[^;]{{0,120}}\b(?:generated|created|output)\b[^;]{{0,60}}{TOOL}",
    rf"{TOOL}[^;]{{0,250}}\b(?:affect|impair|limit|loss|compromis|jeopardiz)\w*\b[^;]{{0,120}}\b(?:ownership|validity|enforceab|protect|registrab|patentab|propriety|ability to (?:use|own|commerciali))\w*")
TRAINING = rx(
    r"\btraining data\b[^;]{0,300}(?:\bright|licen[sc]|consent|permission|lawful|compl|violat|infring|scrap|collected|obtained|disclosure schedule|\blist)",
    r"(?:\bright|licen[sc]|consent|permission|lawful|compl|violat|infring|scrap|collected|obtained|disclosure schedule|\blist)[^;]{0,300}\btraining data\b",
    rf"(?:\brights?\b|licen[sc]|consent|permission|lawful|compl|violat|infring|collected|obtained|disclosure schedule|\blist)[^;]{{0,350}}\b(?:to|for|in|used in) (?:\w+[ ,]+){{0,4}}train(?:ing)?\b",
    rf"\btrain(?:ed|ing)?\b[^;]{{0,250}}(?:\brights?\b|licen[sc]|consent|permission|lawful|in compliance|violat|infring)",
    r"\bscrap(?:e|ed|ing)\b")
USE = r"(?:us(?:e|es|ed|age|ing)|develop\w*|deploy\w*|train\w*|provision|sale|implement\w*|operat\w*)"
GOOD = r"(?:compl(?:y|ies|ied|iance)|in accordance with|violat(?:e|ed|ion)|polic(?:y|ies)|procedures|governance|industry standards?|guidelines)"
COMPLIANCE = rx(
    rf"\b{USE}\b[^;]{{0,160}}?{TOOL}[^;]{{0,300}}?\b{GOOD}\b",
    rf"\b{GOOD}\b[^;]{{0,250}}?\b{USE}\b[^;]{{0,120}}?{TOOL}",
    rf"\b{GOOD}\b[^;]{{0,120}}?\bAI (?:laws?|requirements|commitments|polic(?:y|ies)|regulations?)\b",
    rf"{TOOL}[^;]{{0,120}}\b(?:compl(?:y|ies|ied)|(?:is|are|been) in (?:material )?compliance)\b")
ACTS = rx(r"\b(?:ha(?:s|ve|d)|is|are|was|were|will|shall|does|do|did|uses?|maintains?|compl(?:y|ies)|sets? forth|lists?)\b")
DEFINES = re.compile(r"[“\"] ?[^”\"]{2,60}[”\"]\s*(?:\([^)]*\)\s*)?(?:means?|shall mean|has the meaning|refers? to|includes?)\b")


def statement(s):
    return bool(HAS_TOOL.search(s) and ACTS.search(s) and not DEFINES.search(s))


def secrets(s):
    m = next((m for m in SECRETS.finditer(s) if HAS_NOT.search(s, 0, m.end())), None)
    return bool(statement(s) and m)


RULES = {
    "secrets": secrets,
    "ip_creation": lambda s: statement(s) and bool(CREATION.search(s)),
    "training_data": lambda s: statement(s) and bool(TRAINING.search(s)),
    "compliance": lambda s: statement(s) and bool(COMPLIANCE.search(s)),
}


def flat(text):
    return re.sub(r"\s+", " ", text)


def ai_windows(text):
    """Merged stretches of (flattened) text within WINDOW characters of an AI term. Company names such as "Tempus AI, Inc."
    and "translated by AI" notices do not count."""
    skip = [m.span() for p in (COMPANY_NAME, TRANSLATION) for m in p.finditer(text)]
    spans = sorted(m.span() for p in (AI, AI_CAPS) for m in p.finditer(text)
                   if not any(a <= m.start() < b for a, b in skip))
    count = sum(i == 0 or a >= spans[i - 1][1] for i, (a, _) in enumerate(spans))   # "AI tools" matches both patterns: one mention
    out = []
    for a, b in spans:
        a, b = max(0, a - WINDOW), b + WINDOW
        if out and a <= out[-1][1]:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([a, b])
    return [text[a:b] for a, b in out], count


def measure(row):
    text = flat(texts.load(row["doc_id"]))
    windows, terms = ai_windows(text)
    out = {k: row[k] for k in ("doc_id", "signed", "filed", "company", "sic", "kind", "words", "url")} | {"ai_terms": terms}
    out |= {k: int(bool(p.search(TRANSLATION.sub("", text)))) for k, p in PHRASES.items()}
    for name, rule in RULES.items():
        out[name] = next((s for w in windows for s in SPLIT.split(w) if rule(s)), "")
    return out


if __name__ == "__main__":
    with open(OUT / "agreements.csv", encoding="utf-8") as fh:
        todo = list(csv.DictReader(fh))
    with ProcessPoolExecutor(8) as ex:
        rows = list(ex.map(measure, todo, chunksize=20))
    with open(OUT / "clauses.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("year  agreements  AI phrase  " + "  ".join(RULES))
    for year in sorted({r["signed"][:4] for r in rows}):
        part = [r for r in rows if r["signed"][:4] == year]
        print(year, f"{len(part):10d}", f"{sum(r['has_ai_phrase'] for r in part) / len(part):9.1%}",
              *(f"{sum(bool(r[k]) for r in part) / len(part):10.1%}" for k in RULES))
