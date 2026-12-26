# AI Contracts on EDGAR

What do AI deals look like on paper? Companies talk about AI in press releases, but the contracts they file with the SEC show the real terms. This project searches 25 years of SEC filings, reads 3,943 contracts and measures how AI is changing them.

![Line chart: the share of SEC-filed merger agreements containing "artificial intelligence" rose from 0% in 2015 to 28% in 2026](docs/assets/merger-ai-trend.png)

## What I found

> **Revision in progress (December 2026).** A review found that the clause rule in finding 2 misses some clauses, so its percentages are too low, and that finding 1 counts repeat filings of the same agreement. Both are being re-measured on a complete, deduplicated set of agreements.

**1. AI is becoming a standard topic in merger agreements.** The phrase "artificial intelligence" appeared in 2% of merger agreements filed in 2023, 6% in 2024, 16% in 2025 and 28% in 2026 (203 of 731, through October). "Open source", an older tech phrase used for comparison, went from 29% to 36% over the same years, so a shift toward tech deals is unlikely to explain most of the jump.

Other business contracts started much lower and are still low. Among about 8,600 material contracts (supply, service, loan and employment agreements and similar) filed in February, May and August 2026, 0.9% mention artificial intelligence, up from 0.2% in 2023. Merger agreements are longer and cover more topics, which explains part of the gap. Even so, AI shows up when a company is bought far more than in its everyday contracts.

**2. A new clause restricts putting secrets into AI tools.** I looked at merger and acquisition agreements with at least five AI mentions. In 2023, 0 of 16 had a clause against putting confidential information into AI tools. In 2026, at least 69 of 185 (37%) did. Many use nearly the same words. It is often qualified: at least 40 of the 91 agreements allow tools that don't train on or keep the input.

![Bar chart: share of acquisition agreements with five or more AI mentions that restrict putting secrets into AI tools, 0% in 2023, 4% in 2024, 21% in 2025, 37% in 2026](docs/assets/secrets-clause.png)

**3. AI servers are being financed with very large loans.** Ten filed credit agreements commit $30.8 billion to three companies that rent out AI computing power: CoreWeave, Nscale and IREN. Seven of the ten are from 2026.

![Bar chart: ten GPU loans by signing date, from $2.3 billion in July 2023 to $1.9 billion in August 2026, the largest $8.5 billion](docs/assets/gpu-loans.png)

**4. Some AI customers and suppliers also finance their business partners.** Normally a customer pays its supplier after delivery. These selected contracts work differently:

```mermaid
flowchart LR
    Amazon -- "$35.0B conditional equity commitment" --> OpenAI
    OpenAI -- "$1.0B loan, repayable in services" --> Cerebras
    Cerebras -- "750 MW of computing by 2028" --> OpenAI
    G42 -- "$300M advance payment" --> Cerebras
    Microsoft -- "$1.9B upfront of a $9.7B contract" --> IREN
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

Python 3.11. The charts and tests work from the files in this repo:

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
| [output/merger_ai_clauses.csv](output/merger_ai_clauses.csv) | 346 | Merger and acquisition agreements with five or more AI mentions, and the matching passage |
| [output/features.csv](output/features.csv) | 3,943 | Every contract: AI mentions, redactions, largest dollar amount, copy links |
| [output/trend_merger.csv](output/trend_merger.csv) | 890 | Merger agreements per month and phrase, 2012 to 2026 |
| [output/trend_contract.csv](output/trend_contract.csv) | 180 | The same for other material contracts, three months a year, 2015 to 2026 |
| [output/queries.csv](output/queries.csv) | 2,166 | Every search and its hit count |

## Limits

- **Only public filings.** Private companies rarely file contracts, public ones file only the important ones, and prices are often blacked out.
- **Finding 1 counts filings, not deals.** It includes re-filed agreements, and one mention is enough. Counting only agreements with five or more AI mentions gives a smaller share with the same shape: about 1% in 2023 and 21% in 2026.
- **Finding 2 depends on a text rule.** In two spot checks (31 and 22 matches), one match was wrong. I have not measured how many clauses it misses. The 2023 group is small (16), and agreements with fewer AI mentions are left out; one of those, from [October 2023](https://www.sec.gov/Archives/edgar/data/1169445/000119312523257783/d570178dex21.htm), already had a similar clause.
- **Finding 3 counts commitments,** not money borrowed, and only loans this search found. The loans also cover fees and reserves. The filed copies of two Nscale loans ($3.05 billion) show no signatures.
- This is research, not legal or investment advice.

## Background

I started this as part of a UC Berkeley Data Discovery research project on AI agreements and now develop it independently. Every rule, test and quoted source is in this repo, so each result can be checked.

[MIT License](LICENSE). SEC filings are public records.
