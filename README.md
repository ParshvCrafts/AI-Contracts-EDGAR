# AI Contracts on EDGAR

What does AI look like in real contracts? This project collects the acquisition agreements that U.S. companies filed with the SEC since 2020, 5,779 of them after removing repeats, and measures which AI clauses they contain and how fast those clauses are spreading.

<img src="docs/assets/ai-growth.png" width="560" alt="Bar chart: the share of acquisition agreements that mention artificial intelligence rose from under 1% in 2020 to 4% in 2023 and 32% in 2026">

## What I found

**1. Buyers now ask sellers for specific promises about AI.** Four kinds of AI clause were almost absent in 2023. In 2026, about 1 in 5 acquisition agreements says the company follows AI laws, licenses or policies. About 1 in 7 has a promise or policy about keeping sensitive information out of AI tools, usually with exceptions. This one is from [the agreement to buy KalVista Pharmaceuticals](https://www.sec.gov/Archives/edgar/data/1348911/000114036126017656/ef20071670_ex2-1.htm):

> Since January 1, 2023, no Acquired Corporation has included or includes any Trade Secret, Personal Data, material confidential or proprietary information of any Acquired Corporation, or of any third party to which any Acquired Corporation is under an obligation of confidentiality, in any prompts or inputs into any Artificial Intelligence Tools, except in cases where such Artificial Intelligence Tools do not use such prompts or inputs to train such Artificial Intelligence Tools [...]

<img src="docs/assets/ai-clauses.png" width="560" alt="Bar chart, 2026 shares: follows AI laws and policies 20%, how AI was used to create IP 14%, limits secrets in AI tools 14%, rights to AI training data 12%. All were under 1% in 2023">

| Clause | 2023 | 2024 | 2025 | 2026 | 95% interval, 2026 |
|---|---|---|---|---|---|
| Follows AI laws, licenses or policies | 0.7% | 5.7% | 10.9% | 20.2% | 16.5% to 23.9% |
| Says how AI was used to create intellectual property | 0.7% | 2.6% | 6.5% | 14.3% | 11.2% to 17.5% |
| Limits sensitive information going into AI tools | 0.1% | 1.6% | 6.8% | 14.1% | 10.9% to 17.7% |
| Covers rights to AI training data | 0.1% | 3.5% | 4.8% | 12.1% | 9.2% to 15.2% |

The sensitive-information clause is not tied to one law firm. The 138 agreements found with it since 2024 name more than 70 firms, and no firm appears in more than 17 of them. The wording is often shared, though: 77 of the 138 use a form of the phrase "prompts or inputs".

**2. AI wording took off in tech deals first, then spread.** In 2024, 34% of agreements filed by tech companies mentioned "artificial intelligence", against 7% for all others. By 2026 the others had reached 31%. Across all agreements the share went from 4.0% in 2023 to 32.4% in 2026.

<img src="docs/assets/ai-spread.png" width="560" alt="Line chart, 2023 to 2026: tech companies 7%, 34%, 49%, 40%; everyone else 4%, 7%, 17%, 31%">

A change in the kinds of deals does not explain it. With the 2023 mix of tech and other filers, deal types and document lengths, the 2026 share would still be 29.0%. "Open source", an older tech phrase, stayed between 40% and 44% from 2023 to 2026.

**3. AI computing is being built with very large debts.** Fifteen filed contracts set out $37.3 billion in loans and notes to buy or build AI computing. CoreWeave accounts for $27.8 billion of it. Four Nscale contracts, worth $4.1 billion, were filed without signatures.

<img src="docs/assets/compute-debt.png" width="560" alt="Bar chart of AI computing debt: CoreWeave $27.8 billion, Nscale $5.5 billion, IREN $3.6 billion, SharonAI $0.4 billion">

**4. Some AI companies put money or stock into their own customers and suppliers.** In these cases the filings show both the financing and the business relationship:

| From | To | What | Business relationship |
|---|---|---|---|
| Amazon | OpenAI | $35.0 billion equity commitment, conditional | Amazon supplies cloud services to OpenAI |
| Microsoft | IREN | $1.9 billion of agreed upfront payments, due batch by batch | Microsoft rents computing from IREN |
| OpenAI | Cerebras | $1.0 billion loan, repayable in cash or services | OpenAI buys computing from Cerebras |
| CoreWeave | OpenAI | $350 million of stock | OpenAI rents computing from CoreWeave |
| G42 | Cerebras | $300 million advance payment | G42 buys systems from Cerebras |

OpenAI is on both sides. One supplier has conditionally agreed to invest in it and another agreed to give it stock, while OpenAI lends to a third, Cerebras. Cerebras also granted it a warrant to buy stock. These are individual cases, not a measure of how common the practice is.

## How it works

```mermaid
flowchart TD
    A[corpus.py<br/>13,677 filed deal exhibits] --> B[agreements.py<br/>5,779 unique agreements]
    B --> C[clauses.py<br/>four clause rules]
    C --> E[validation/<br/>error rates and corrected shares]
    S[scraper.py, keywords.py<br/>2,310 searches, 148,848 documents] --> T[texts.py, features.py<br/>contract texts]
    T --> K[candidates.py<br/>209 computing contracts to read]
    K --> D[deals.py<br/>56 checked deals]
    E --> F[findings.py<br/>the main numbers on this page]
    D --> F
```

Four choices matter most:

- **AI terms are never used to choose agreements.** The corpus is built from general deal wording, so searching for AI cannot inflate the shares.
- **One deal counts once.** The same agreement is often filed by both companies, attached again later, or restated. Of the full-length agreements, 36% were repeats.
- **Every rule has a measured error rate.** The rules were written on 100 agreements, frozen, then scored on 200 others. The sensitive-information rule is right 92% of the time it fires and finds 77% of the clauses. The shares above are corrected for these errors.
- **Deals were not picked by hand.** A fixed rule lists 209 computing contracts, and each one was reviewed. The 56 deals that qualified carry exact quotes, which `deals.py` checks against the filings.

Full method, error rates and what did not hold up: [docs/METHOD.md](docs/METHOD.md).

## Run it

Python 3.11. The numbers, charts and tests work from the files in this repo:

```bash
python -m venv .venv
.venv/Scripts/activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m unittest                # tests, including that the main numbers here match the data
python -m validation.estimate     # corrected clause shares
python findings.py                # the main numbers on this page
python charts.py                  # the four charts
```

Rebuilding from the SEC takes about 5 hours and 1 GB of disk. The SEC asks automated tools for a contact email, which the code reads from `SEC_CONTACT` and sends only to sec.gov:

```bash
export SEC_CONTACT=you@example.com     # PowerShell: $env:SEC_CONTACT="you@example.com"
python corpus.py list            # find the acquisition agreements
python corpus.py fetch           # download them
python agreements.py             # remove repeats and related documents
python clauses.py                # apply the clause rules
python firms.py
python -m validation.score       # error rates on the held-out agreements
python scraper.py collect        # the contract searches, the longest step
python scraper.py build
python texts.py
python features.py
python candidates.py             # contracts to read for the deal ledger
python deals.py                  # check every quote and amount
python -m validation.coverage    # agreements the collection missed
```

Then run the four commands above again. Downloads can be interrupted and resumed.

## Data

| File | Rows | Content |
|---|---|---|
| [output/clauses.csv](output/clauses.csv) | 5,779 | Every unique agreement: signing date, type, industry code, AI clauses with the matching sentence, link |
| [output/clause_estimates.csv](output/clause_estimates.csv) | 16 | Corrected share and interval per clause and year |
| [data/deals.csv](data/deals.csv) | 56 | AI computing deals: parties, amount, exact quotes, link |
| [data/deal_candidates.csv](data/deal_candidates.csv) | 209 | Every contract read for the ledger and whether it was included |
| [validation/labels.csv](validation/labels.csv) | 300 | Labels used to write and test the clause rules |
| [data/corpus.csv](data/corpus.csv) | 13,677 | Every filed exhibit before duplicates were removed |

## Limits

- **Only public filings.** Private deals are rarely filed, and prices are often blacked out. Filings on forms for foreign companies, including F-4 merger filings, are left out.
- **A few agreements are missing.** The collection has 98.7% of the agreements that separate AI searches found. Coverage of agreements that never mention AI was not measured.
- **2026 covers January to October.** Comparing only January to October of each year gives nearly the same result: 3.8% in 2023 and 32.4% in 2026 mention artificial intelligence.
- **"Tech" describes the company that filed,** which is sometimes the buyer rather than the company being sold. There were fewer than 100 tech agreements a year from 2023, so the drop from 49% to 40% between 2025 and 2026 may be chance.
- **The clause shares are estimates.** They depend on the labels described in [docs/METHOD.md](docs/METHOD.md), which no legal expert has checked, and the intervals do not cover mistakes in the labels.
- **The debt total counts commitments,** not money drawn, and only contracts these searches found. Another $2.9 billion of data center loans is not included, because those contracts do not say the money is for AI computing.
- This is research, not legal or investment advice.

## Background

This started as part of a UC Berkeley Data Discovery research project on AI agreements. I finished it independently.

[MIT License](LICENSE). SEC filings are public records.
