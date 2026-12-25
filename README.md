# AI Contracts on EDGAR

What do AI deals look like on paper? Companies talk about AI in press releases, but the contracts they file with the SEC show the real terms. This project searches 25 years of SEC filings, reads 3,943 contracts and measures how AI is changing them.

![Line chart: the share of SEC-filed merger agreements containing "artificial intelligence" rose from 0% in 2015 to 28% in 2026](docs/assets/merger-ai-trend.png)

## What I found

**1. AI is becoming a standard topic in merger agreements.** The phrase "artificial intelligence" appeared in 2% of merger agreements filed in 2023, 6% in 2024, 16% in 2025 and 28% in 2026 (203 of 731, through October). "Open source", an older tech phrase used for comparison, went from 29% to 36% over the same years, so a shift toward tech deals does not explain the jump.

Other business contracts have barely changed. Among about 8,600 material contracts (supply, service, loan and employment agreements and similar) filed in February, May and August 2026, fewer than 1% mention artificial intelligence. AI is something buyers ask about when they acquire a company, not yet something most contracts cover.

**2. Sellers now promise they kept secrets out of AI tools.** Among merger and acquisition agreements with real AI clauses (five or more AI mentions), 0 of 16 restricted putting confidential information into AI tools in 2023. In 2026, 69 of 185 (37%) did. The earliest one I found was filed in [January 2024](https://www.sec.gov/Archives/edgar/data/1169445/000119312524008957/d611562dex21.htm). Of the 91 agreements with this promise, 40 make an exception for tools that don't train on or keep the input.

![Bar chart: share of acquisition agreements with AI clauses that restrict putting secrets into AI tools, 0% in 2023, 4% in 2024, 21% in 2025, 37% in 2026](docs/assets/secrets-clause.png)

**3. AI servers are being bought with very large loans.** Ten filed credit agreements commit up to $32.6 billion to three companies that rent out AI computing power: CoreWeave, Nscale and IREN. Seven of the ten are from 2026.

![Bar chart: ten GPU loans by signing date, from $2.3 billion in July 2023 to $1.9 billion in August 2026, the largest $8.5 billion](docs/assets/gpu-loans.png)

**4. Customers and suppliers are financing each other.** The usual direction is that a customer pays a supplier after delivery. Several AI contracts work differently:

```mermaid
flowchart LR
    Amazon -- "$35.0B equity commitment" --> OpenAI
    OpenAI -- "$1.0B loan, 6% interest" --> Cerebras
    Cerebras -- "750 MW of computing by 2028" --> OpenAI
    G42 -- "$300M advance on a $1.4B purchase" --> Cerebras
    Microsoft -- "$1.9B upfront of a $9.7B contract" --> IREN
    NVIDIA -- "$1.5B prepaid for shares" --> SB[SB Energy]
```

NVIDIA also filed a template guaranty that caps its liability to a data center landlord at $105 billion, for sites totaling 4.25 GW. That is a ceiling on a possible obligation, not a payment.

Each deal is in [data/deals.csv](data/deals.csv) with an exact quote and a link to the filed contract. `python deals.py` fails if any quote or amount is not in its source document.

## How it works

```mermaid
flowchart LR
    K[keywords.py<br/>2,166 searches] --> S[scraper.py<br/>139,792 documents]
    S --> T[texts.py<br/>3,943 contract texts]
    T --> F[features.py<br/>3,058 after removing copies]
    F --> C[clauses.py<br/>AI clauses in mergers]
    T --> D[deals.py<br/>21 checked deals]
    E[trend.py<br/>all merger agreements and contracts, by month]
    C --> P[charts.py]
    D --> P
    E --> P
```

Three choices matter most:

- **Count everything, not a sample.** For the trend, `trend.py` lists every merger agreement the SEC's search returns for each month, then every one that also contains the phrase. Dividing the two gives an exact share, with no sampling error.
- **Remove re-filed copies.** Companies often file the same contract several times. 885 of the 3,943 contracts are near-identical copies (at least 95% shared text), and `features.py` links each one to its earliest filing. Findings 2 and 3 count each contract once.
- **Rules, not a language model.** Every number comes from a text pattern or a quote, so you can open the contract and check it.

More detail, checks and error rates: [docs/METHOD.md](docs/METHOD.md).

## Run it

Python 3.11. The charts, tests and deal amounts work from the files in this repo:

```bash
python -m venv .venv
.venv/Scripts/activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m unittest                # seconds, offline
python charts.py                  # redraws the three charts
```

Rebuilding from the SEC takes about 4 hours. The SEC asks automated tools for a contact email, which the code reads from `SEC_CONTACT` and sends only to sec.gov:

```bash
export SEC_CONTACT=you@example.com     # PowerShell: $env:SEC_CONTACT="you@example.com"
python scraper.py collect              # ~3 h, resumable
python scraper.py build                # documents.csv and an Excel workbook
python texts.py                        # ~15 min, resumable
python features.py && python clauses.py
python trend.py                        # ~15 min
python deals.py && python charts.py
```

## Data

| File | Rows | Content |
|---|---|---|
| [data/deals.csv](data/deals.csv) | 21 | AI infrastructure deals: parties, amount, caveat, exact quote, link |
| [output/merger_ai_clauses.csv](output/merger_ai_clauses.csv) | 346 | Merger and acquisition agreements with real AI clauses, and the matching passage |
| [output/features.csv](output/features.csv) | 3,943 | Every contract: AI mentions, redactions, largest dollar amount, copy links |
| [output/trend_merger.csv](output/trend_merger.csv) | 890 | Merger agreements per month and phrase, 2012 to 2026 |
| [output/trend_contract.csv](output/trend_contract.csv) | 180 | The same for other material contracts, three months a year, 2015 to 2026 |
| [output/queries.csv](output/queries.csv) | 2,166 | Every search and its hit count |

## Limits

- **Only public filings.** Private companies rarely file contracts, public ones file only the important ones, and prices are often blacked out.
- **Finding 1 counts filings.** It includes re-filed agreements, and one mention is enough. Counting only agreements with five or more AI mentions gives a smaller share with the same shape: about 1% in 2023 and 21% in 2026.
- **Finding 2 is a lower bound.** The rule misses unusual wording. In two spot checks (31 and 22 matches), one match was wrong.
- **Finding 3 counts commitments,** not money borrowed, and only loans this search found. A newer loan may replace an older one.
- This is research, not legal or investment advice.

## Background

I started this as part of a UC Berkeley Data Discovery research project on AI agreements and now develop it independently. I used AI coding assistants for parts of the code and for first-pass reading of contracts. The rules, tests and quoted sources are here so the results don't depend on trusting either.

[MIT License](LICENSE). SEC filings are public records.
