# Method and checks

## 1. The set of agreements

**Collection.** `corpus.py` asks the SEC's full-text search, week by week from January 2020 to October 2026, for documents matching any of five general deal phrases (listed in the file). It keeps the EX-2 exhibits, the slot for acquisition agreements. No AI term is used. The phrases were chosen on a test week, where they matched every acquisition agreement that nine broader queries returned. Filings by foreign companies are left out because they number exhibits differently.

**From exhibits to agreements.** `agreements.py` reduces 13,677 exhibits to 5,984 agreements:

| Step | Removed |
|---|---|
| Under 5,000 words (letters, side agreements) | 3,241 |
| Not an acquisition agreement | 782 |
| Amendments | 289 |
| Signed before 2020 | 158 |
| Could not be downloaded | 1 |
| Copies: at least 95% of five-word sequences shared | 2,907 |
| Same signing date and at least 50% shared: one deal filed by both sides | 315 |

The 50% cutoff sits in a natural gap. Among agreements signed on the same day, unrelated ones share under 30% of their text. Each agreement is dated by its signing date, or by filing date when none is found (215 agreements).

**Coverage.** The separate contract searches in section 4 found 831 agreements that belong in this set. The corpus has 819 of them, or 98.6% (`validation/coverage.py`). None of the 12 missing ones contains "in witness whereof", a phrase two of the five queries require. All 831 matched an AI search, so this does not measure coverage of agreements that never mention AI.

## 2. The clause rules

[validation/CODEBOOK.md](../validation/CODEBOOK.md) defines four clauses in plain language. `clauses.py` looks for each one in sentences near an AI term. Definitions do not count, and neither do company names such as "Tempus AI, Inc."

**Labels.** 300 agreements signed since 2023 that mention AI were drawn at random (fixed seed) from 543. A language model labeled each one twice, in separate runs that saw only the codebook and the passages, not the rules or each other's answers. The two runs agreed on 1,195 of 1,200 answers. That shows the codebook is applied consistently, not that every label is right, because both runs could share the same mistake. The labels are in the repo so anyone can check or replace them.

**Test.** The rules were written on 100 of the 300 and committed before being scored once on the other 200:

| Clause | Correct when flagged (precision) | Clauses found (recall) |
|---|---|---|
| Follows AI laws, licenses or policies | 95% (88 to 98) | 92% (84 to 96) |
| Keeps sensitive information out of AI tools | 92% (80 to 97) | 77% (65 to 86) |
| How AI was used to create IP | 92% (82 to 96) | 89% (79 to 94) |
| Rights to AI training data | 85% (74 to 92) | 90% (79 to 96) |

The secrecy rule mostly misses looser wording, such as a promise that AI was not used "in a manner that would affect the confidentiality" of trade secrets.

**Correction.** `validation/estimate.py` combines both sources: the rule's share over all agreements, plus the average difference between label and rule in the test sample, scaled to all agreements that mention AI. Intervals come from 2,000 bootstrap draws. For 2023 there are only 13 test agreements, so read those figures as "close to zero".

## 3. What explains the rise

- **Deal mix.** Agreements were grouped by filer industry, deal type and length. With each group at its 2023 weight, the 2026 share mentioning AI is 28.2% instead of 31.2%.
- **Industry.** Tech means SIC codes 3570-3579, 3660-3679 and 7370-7379.
- **Law firms.** `firms.py` reads the firms named in each notice section. It shows who took part in a deal, not who wrote the clause. Spelling variants make the raw count of 81 slightly too high, so the README says "more than 70".

## 4. Computing deals

**Search.** `keywords.py` builds 2,310 queries that pair a contract term with an AI term, or name an AI company. They return 148,848 documents for 2001 to October 2026. Queries over the SEC's cap of 10,000 results also require "in witness whereof", a phrase found in most signed contracts.

**Selection.** `candidates.py` applies a fixed rule to the contracts filed since 2023. A contract is read if it uses computing terms often, or if it matched an AI company's name and mentions $100 million or more. All 209 were read with the help of a language model, mostly in excerpts, and a second, separate review tried to disprove every amount, category and relationship. `deals.py` then checks each quote and amount against the filing.

- **compute_debt:** loans and notes for GPU servers or other AI computing, counted at the amount committed at signing. Optional increases, tax facilities and general corporate debt are left out.
- **data_center_debt:** the same for data centers whose contract does not mention AI computing.
- **compute_sale:** a customer buys or rents AI computing. Most prices are blacked out.
- **partner_finance:** money or stock between two companies that a filed contract also shows to be customer and supplier.

One amount cannot be checked by script. CoreWeave's September 2025 amendment is filed as a redline in which the deleted and inserted digits run together. The $3.0 billion is confirmed by its minimum draw of $2.4 billion, which is 80%.

The purpose of IREN's $2.1 billion of notes comes from a companion contract for the same project. One contract in the ledger, OpenAI's purchase from Cerebras, falls outside the selection rule and is marked as such.

## 5. What didn't hold up

Earlier versions of this project reported these. Each failed a check and was replaced or dropped.

- **Counting filings instead of agreements.** A third of the filings were repeats of the same agreement.
- **Looking only at agreements with five or more AI mentions.** Many real AI clauses are in agreements that mention AI once or twice.
- **A hand-picked list of ten loans, $30.8 billion.** Reading every candidate added seven contracts.
- **NVIDIA's investments as customer financing.** No filed contract shows that the companies involved buy from NVIDIA.
- **A redaction gap** between computing contracts and others. A few companies caused most of it.

## 6. Known gaps

- An agreement signed again in amended and restated form under a new date counts twice.
- The clauses are counted whether or not they are limited by exceptions or by what the seller knows.
- The search API sometimes repeats a result across pages, so a few documents may be missing.
- Nothing here shows why the clauses spread.
