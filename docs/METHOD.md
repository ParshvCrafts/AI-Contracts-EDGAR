# Method and checks

## 1. Search

`keywords.py` builds 2,166 queries in five families. Most pair a contract term with an AI term, such as `"master services agreement" "GPU capacity"`, and both must appear in the same document.

| Family | Built from | Queries |
|---|---|---|
| MSA | service, hosting and order terms × AI terms | 1,118 |
| LICENSE | license and distribution terms × AI terms | 494 |
| STACK | AI hardware and infrastructure terms × contract types | 280 |
| DEAL | merger and partnership terms × AI terms | 209 |
| PARTY | legal and brand names of AI companies | 65 |

The SEC's search API returns at most 10,000 hits per query. Thirty queries went over, so they also require `"in witness whereof"`, a phrase found near the signature block of most signed contracts. Ambiguous terms were dropped after checking their hits: "ASIC" is also Australia's securities regulator, and "TPU" is also a plastic.

The window is 2001-01-01 to 2026-10-31. The result is 139,792 documents. Of these, 3,962 are contract or merger exhibits, and 3,943 could be downloaded. The other 19 are old filings with no separate file.

## 2. Text and copies

`texts.py` converts each contract to plain text. `features.py` counts AI terms, redaction marks, megawatts and dollar amounts.

Two contracts are copies if at least 95% of their distinct five-word sequences match. To avoid comparing all 7.8 million pairs, each contract gets a small fingerprint (the 64 lowest hashes). Only pairs that share half their fingerprint are compared in full. This is a simple form of MinHash.

## 3. Trend

`trend.py` does not use the downloaded contracts. It asks the search API for every document that matches a base query and keeps the right exhibit type:

| Kind | Base query | Exhibit | Months |
|---|---|---|---|
| merger | "agreement and plan of merger" and "in witness whereof" | EX-2 | all, 2012 to Oct 2026 |
| contract | "in witness whereof" | EX-10 | Feb, May and Aug, 2015 to 2026 |

It then repeats the search with an AI phrase added. Filings by foreign companies are left out because they number exhibits differently.

**Check:** the number of merger agreements containing "artificial intelligence" matched a separate count in the downloaded texts in every year (203 and 203 in 2026).

| Share containing "artificial intelligence" | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|
| Merger agreements | 1.9% | 1.2% | 2.1% | 6.1% | 15.5% | 27.8% |
| Other material contracts | 0.2% | 0.1% | 0.2% | 0.2% | 0.5% | 0.9% |

## 4. Clause detection

`clauses.py` reads the 346 unique M&A agreements since 2023 with five or more AI mentions. These include stock and asset purchase agreements, so they are a wider set than the merger agreements in the trend. The rule looks within 350 characters of an AI term for a restriction on putting confidential material into prompts, inputs or AI tools.

**Checks:** the first version was too loose (about 14 of 20 matches right) and was rewritten. The current rule was spot-checked twice, on 31 and 22 matches, with one error. Missed clauses have not been measured. Rules for training data, bias and ownership were tried and removed because they were not accurate enough.

## 5. Deal ledger

`data/deals.csv` was built by reading contracts, not by a rule, so it is a selection and not a complete list. `deals.py` checks every quote and dollar amount against the filing. The type labels are my reading:

- **GPU loan:** financing for AI servers and related costs such as fees and reserves.
- **Compute supply:** a customer buys computing capacity or systems.
- **Customer financing:** a customer lends to or pays its supplier in advance.
- **Supplier financing:** a supplier invests in or backs a company in its market. The contract itself does not always show a customer relationship.

## 6. What didn't hold up

- **Redaction.** Computing contracts seemed to hide terms more often than others, but a few companies file most of them, and the gap shrank when each company counted once. It also depended on how "computing contract" was defined, so it is not reported as a finding.
- **Search quality.** In a sample of 40 results from the main search family, 40% were clear or possible AI agreements. A search hit is a lead, which is why the findings use the contract text.

## 7. Known gaps

- Searches do not include "service contract", "service agreement" or "cooperation agreement". In a check against 27 contracts already known to be relevant, 22 were found as contracts, 1 was found but ranked lower and 4 were missed.
- The API sometimes repeats a result across pages. This affected 223 of 625,991 hits (0.04%), so a few documents may be missing.
