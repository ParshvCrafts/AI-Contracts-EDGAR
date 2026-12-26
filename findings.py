"""Compute the main numbers published in the README.   Usage: python findings.py   (offline, seconds)

Output: output/findings.json. test_rules.py checks that the README quotes these numbers, so text and data cannot drift apart.
"""
import json

import pandas as pd

from scraper import HERE, OUT

YEARS = [str(y) for y in range(2020, 2027)]
TECH_SIC = [(3570, 3579), (3660, 3679), (7370, 7379)]   # computers, communications and electronic parts, software and data services
LENGTHS = [0, 25_000, 45_000, 60_000, float("inf")]


def agreements():
    c = pd.read_csv(OUT / "clauses.csv", keep_default_na=False)
    c["year"] = c.signed.str[:4]
    sic = pd.to_numeric(c.sic, errors="coerce")
    c["tech"] = pd.concat([sic.between(a, b) for a, b in TECH_SIC], axis=1).any(axis=1)
    c["cell"] = c.tech.astype(str) + c.kind + pd.cut(c.words, LENGTHS).astype(str)
    return c


def share(x):
    return x.groupby("year").has_ai_phrase.mean().mul(100).round(1).to_dict()


def same_mix(c, year, base="2023"):
    """What the share in `year` would be if industry, deal type and length were distributed as in the base year."""
    weight = c[c.year == base].cell.value_counts()
    rate = c[c.year == year].groupby("cell").has_ai_phrase.mean()
    both = weight.index.intersection(rate.index)
    return round(100 * (rate[both] * weight[both]).sum() / weight[both].sum(), 1), round(100 * weight[both].sum() / weight.sum(), 1)


def compute():
    c = agreements()
    f = {"agreements": len(c), "per_year": c.year.value_counts().sort_index().to_dict(), "ai_share": share(c),
         "ai_share_jan_oct": share(c[c.signed.str[5:7] <= "10"]), "ai_share_tech": share(c[c.tech]), "ai_share_other": share(c[~c.tech]),
         "tech_per_year": c[c.tech].year.value_counts().sort_index().to_dict(),
         "open_source_share": c.groupby("year").has_open_source.mean().mul(100).round(1).to_dict()}
    f["ai_share_2026_with_2023_mix"], f["mix_covered"] = same_mix(c, "2026")
    est = pd.read_csv(OUT / "clause_estimates.csv", dtype={"year": str})
    f["clauses"] = {k: {r.year: [round(100 * v, 1) for v in (r.corrected_share, r.low, r.high)] for r in g.itertuples()} for k, g in est.groupby("clause")}
    f["first_secrets"] = c[c.secrets != ""].sort_values("signed")[["signed", "company", "url"]].head(3).to_dict("records")
    firms = pd.read_csv(OUT / "firms.csv")
    recent = c[(c.signed >= "2024") & (c.secrets != "")].secrets
    f["secrets_prompts_or_inputs"] = int(recent.str.contains(r"prompts? (?:or|and) inputs?|inputs? (?:or|and) prompts?", case=False).sum())
    f["firms"] = {"with_clause": int((firms.with_secrets_clause > 0).sum()), "agreements_since_2024": int(((c.signed >= "2024") & (c.secrets != "")).sum()),
                  "most_by_one_firm": int(firms.with_secrets_clause.max())}
    if (HERE / "data" / "deals.csv").exists():
        d = pd.read_csv(HERE / "data" / "deals.csv", dtype={"signed": str})
        if "category" in d:
            debt = d[(d.category == "compute_debt") & d.amount_usd.notna()]
            f["debt"] = {"contracts": len(debt), "total_bn": round(debt.amount_usd.sum() / 1e9, 1), "borrowers": debt.recipient.nunique(),
                         "by_borrower_bn": (debt.groupby("recipient").amount_usd.sum() / 1e9).round(2).sort_values(ascending=False).to_dict(),
                         "unsigned_bn": round(debt[debt.signed_copy == "no"].amount_usd.sum() / 1e9, 1),
                         "by_year_bn": (debt.groupby(debt.signed.str[:4]).amount_usd.sum() / 1e9).round(1).to_dict()}
            other = d[(d.category == "data_center_debt") & ~d.note.fillna("").str.startswith("Repaid")]    # one note was repaid by a later loan
            f["data_center_debt_bn"] = round(other.amount_usd.sum() / 1e9, 1)
    flow, cover = (json.loads((OUT / n).read_text()) for n in ("corpus_flow.json", "coverage.json"))
    repeats = flow["copies"] + flow["same_deal_other_filer"] + flow["restated"]
    f["repeat_share"] = round(100 * repeats / (repeats + flow["unique_agreements"]))
    f["coverage"] = round(100 * cover["in_corpus"] / cover["found_by_other_searches"], 1)
    return f


if __name__ == "__main__":
    f = compute()
    (OUT / "findings.json").write_text(json.dumps(f, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(f, indent=2, ensure_ascii=False))
