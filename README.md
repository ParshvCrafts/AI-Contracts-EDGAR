# AI Contracts on EDGAR

What does AI look like in real contracts? This project reads every acquisition agreement it could find in SEC filings since 2020, 5,984 of them after removing duplicates, and measures which AI clauses they contain and how fast those clauses are spreading.

![Bar charts: the estimated share of acquisition agreements with each of four AI clauses rose from under 1% in 2023 to between 12% and 20% in 2026](docs/assets/ai-clauses.png)

## What I found

**1. Buyers now ask sellers specific questions about AI.** Four kinds of AI clause were almost absent in 2023. In 2026, about 1 in 5 acquisition agreements says the company follows AI laws, licenses or policies. About 1 in 7 says sensitive information was kept out of AI tools. A typical one, from [SoundHound's agreement to buy LivePerson](https://www.sec.gov/Archives/edgar/data/1840856/000121390026045987/ea028711701ex2-1.htm):

> The Company has not included and does not include any Personal Information in any AI Input, except in cases where such AI Input is not used to train, validate, test, or improve the Company AI Products or any third-party AI Technologies

| Clause | 2023 | 2024 | 2025 | 2026 | 95% interval, 2026 |
|---|---|---|---|---|---|
| Follows AI laws, licenses or policies | 0.6% | 5.4% | 10.5% | 19.6% | 16.2% to 23.1% |
| Keeps sensitive information out of AI tools | 0.1% | 1.6% | 6.9% | 13.6% | 10.6% to 16.7% |
| Says how AI was used to create intellectual property | 0.6% | 2.5% | 6.2% | 13.6% | 10.9% to 16.7% |
| Covers rights to AI training data | 0.1% | 3.4% | 4.6% | 11.8% | 9.0% to 14.7% |

The secrecy clause is not one law firm's template. The agreements that contain it name more than 70 firms, and no firm appears in more than 17 of the 139 found since 2024.

**2. AI wording started with tech companies and spread to everyone else.** In 2024, 34% of agreements filed by tech companies mentioned "artificial intelligence", against 7% for all others. By 2026 the others had reached 30%. Across all agreements the share went from 3.6% in 2023 to 31.2% in 2026.

![Line chart: tech filers jump from 7% in 2023 to 34% in 2024 and 39% in 2026; all other filers rise from 3% to 30%](docs/assets/ai-spread.png)

A change in the kinds of deals does not explain it. With the 2023 mix of industries, deal types and document lengths, the 2026 share would still be 28.2%. "Open source", an older tech phrase, stayed between 40% and 44% from 2023 to 2026.

**3. AI computing is being built with very large debts.** Seventeen filed contracts commit $38.3 billion in loans and notes to buy or build AI computing. CoreWeave accounts for $27.8 billion of it.

![Bar chart: twelve debt contracts of $1 billion or more, the largest $8.5 billion to CoreWeave in March 2026](docs/assets/compute-debt.png)

**4. Some AI suppliers and customers also finance each other.** In these cases the filings show both the money and the business relationship:

| From | To | What | Business relationship |
|---|---|---|---|
| Amazon | OpenAI | $35.0 billion equity commitment, conditional | Amazon supplies cloud services to OpenAI |
| Microsoft | IREN | $1.9 billion paid upfront | Microsoft rents computing from IREN |
| OpenAI | Cerebras | $1.0 billion loan, repayable in services | OpenAI buys computing from Cerebras |
| CoreWeave | OpenAI | $350 million of stock | OpenAI rents computing from CoreWeave |
| G42 | Cerebras | $300 million advance payment | G42 buys systems from Cerebras |

OpenAI is on both sides: it receives money from two suppliers and lends to a third, which also gave it a warrant to buy stock. These are individual cases, not a measure of how common the practice is.

## How it works

```mermaid
flowchart TD
    A[corpus.py<br/>13,677 filed deal exhibits] --> B[agreements.py<br/>5,984 unique agreements]
    B --> C[clauses.py<br/>four clause rules]
    C --> E[validation/<br/>error rates and corrected shares]
    S[scraper.py, keywords.py<br/>2,310 searches, 148,848 documents] --> T[texts.py, features.py<br/>contract texts]
    T --> K[candidates.py<br/>209 computing contracts to read]
    K --> D[deals.py<br/>56 checked deals]
    E --> F[findings.py<br/>every number on this page]
    D --> F
```

Four choices matter most:

- **AI terms are never used to choose agreements.** The corpus is built from general deal wording, so the share with AI clauses is a share of all agreements found.
- **One deal counts once.** The same agreement is often filed by both companies and attached again later. Of the full-length originals, 35% were repeats.
- **Every rule has a measured error rate.** The rules were written on 100 agreements, frozen, then scored once on 200 others. The secrecy rule is right 92% of the time it fires and finds 77% of the clauses. The shares above are corrected for these errors.
- **Deals were not picked by hand.** A fixed rule lists 209 computing contracts, and all of them were read. Every amount has an exact quote that `deals.py` checks against the filing.

Full method, error rates and what did not hold up: [docs/METHOD.md](docs/METHOD.md).

## Run it

Python 3.11. The numbers, charts and tests work from the files in this repo:

```bash
python -m venv .venv
.venv/Scripts/activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m unittest                # tests, including that this page matches the data
python -m validation.estimate     # corrected clause shares
python findings.py                # every number on this page
python charts.py                  # the three charts
```

Rebuilding from the SEC takes about 5 hours and 1 GB of disk. The SEC asks automated tools for a contact email, which the code reads from `SEC_CONTACT` and sends only to sec.gov:

```bash
export SEC_CONTACT=you@example.com     # PowerShell: $env:SEC_CONTACT="you@example.com"
python corpus.py list && python corpus.py fetch          # ~1 h: every acquisition agreement
python agreements.py && python clauses.py && python firms.py
python -m validation.score                               # error rates on the held-out agreements
python scraper.py collect && python scraper.py build     # ~3.5 h: the contract searches
python texts.py && python features.py && python candidates.py
python deals.py                                          # check every quote and amount
```

Downloads can be interrupted and resumed.

## Data

| File | Rows | Content |
|---|---|---|
| [output/clauses.csv](output/clauses.csv) | 5,984 | Every unique agreement: signing date, type, industry code, AI clauses with the matching sentence, link |
| [output/clause_estimates.csv](output/clause_estimates.csv) | 16 | Corrected share and interval per clause and year |
| [data/deals.csv](data/deals.csv) | 56 | AI computing deals: parties, amount, exact quotes, link |
| [data/deal_candidates.csv](data/deal_candidates.csv) | 209 | Every contract read for the ledger and whether it was included |
| [validation/labels.csv](validation/labels.csv) | 300 | Labels used to write and test the clause rules |
| [data/corpus.csv](data/corpus.csv) | 13,677 | Every filed exhibit before duplicates were removed |

## Limits

- **Only public filings.** Private deals are rarely filed, and prices are often blacked out.
- **A few agreements are missing.** The collection has 98.6% of the agreements that separate searches found.
- **2026 covers January to October.** Comparing only January to October of each year gives nearly the same result: 3.6% in 2023 and 31.2% in 2026 mention artificial intelligence.
- **"Tech" describes the company that filed,** which is sometimes the buyer rather than the company being sold. There are only 90 to 100 tech agreements a year, so the drop from 48% to 39% between 2025 and 2026 may be chance.
- **The clause shares are estimates.** They depend on the labels described in [docs/METHOD.md](docs/METHOD.md), and the intervals do not cover mistakes in the labels themselves.
- **The debt total counts commitments,** not money drawn, and only contracts these searches found. Four Nscale contracts worth $4.1 billion show no signatures in the filed copy. Another $2.0 billion went to data centers whose contracts do not mention AI computing, and is not included.
- This is research, not legal or investment advice.

## Background

This started as part of a UC Berkeley Data Discovery research project on AI agreements. I now develop it independently.

[MIT License](LICENSE). SEC filings are public records.
