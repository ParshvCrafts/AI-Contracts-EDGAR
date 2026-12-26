# Method and checks

## 1. The set of agreements

**Collection.** `corpus.py` asks the SEC's full-text search, week by week from January 2020 to October 2026, for documents matching any of five general deal phrases (listed in the file). It keeps the EX-2 exhibits, the slot for acquisition agreements. No AI term is used. The phrases were chosen on a test week, where they matched every acquisition agreement that nine broader queries returned. Filings on forms for foreign companies (20-F, 40-F, 6-K, F-1, F-4) are left out because they number exhibits differently.

**From exhibits to agreements.** `agreements.py` reduces 13,677 exhibits to 5,779 agreements. Each exhibit is counted at the first step that removes it:

| Step | Removed |
|---|---|
| Could not be downloaded | 1 |
| Under 5,000 words (letters, side agreements) | 3,241 |
| Amendments, waivers, consents and similar | 281 |
| Not an acquisition agreement | 904 |
| Signed before 2020 | 158 |
| Copies: at least 95% shared text | 2,871 |
| Same signing date and at least 50% shared text: one deal filed by both sides | 307 |
| Title says "amended and restated" and at least 50% shared with an earlier agreement | 135 |

- **What counts.** The first instrument named in the opening decides. Mergers, business combinations, reorganizations, asset, stock, share and unit purchases, share exchanges and "acquisition agreements" count. Voting, support, registration rights, contingent value rights, tax, separation and employment agreements, plain contribution agreements and plans of conversion do not.
- **Shared text** is the number of distinct five-word sequences found in both documents, divided by the number found in either. The earliest filing is kept, and for restated deals the earliest signed version.
- **The 50% cutoff** is a judgment. Most unrelated agreements signed on the same day share under 30%, but one pair shares 45%, and one deal filed by both sides also shares only 45% and is counted twice.
- **Dates.** The signing date is the latest date in the first 2,000 characters that is not after the filing date, or else the first such date in the first 6,000. The filing date is used for the 67 agreements with neither.

**Coverage.** The separate contract searches in section 4 found 829 filed agreements that belong in this set. The corpus has 818 of them, or 98.7% (`validation/coverage.py`). None of the 11 missing ones contains "in witness whereof", a phrase two of the five queries require. All 829 matched an AI search, so this does not measure coverage of agreements that never mention AI.

## 2. The clause rules

[validation/CODEBOOK.md](../validation/CODEBOOK.md) defines four clauses in plain language. `clauses.py` looks for each one in passages within 350 characters of an AI term: "artificial intelligence", "AI", "machine learning", "language model" and a few more, listed in `features.py`. The published share of agreements that mention AI counts only the phrase "artificial intelligence". Definitions do not count, and neither do company names such as "Tempus AI, Inc."

**Labels.** 300 agreements signed since 2023 that mention AI were drawn at random (fixed seed) from 543. Labels were made from the passages near AI terms, not whole agreements. A language model labeled each one twice, in separate runs that saw only the codebook and the passages, not the rules or each other's answers. The two runs agreed on 1,195 of 1,200 answers, and a clause counts as present only when both said yes. That shows the codebook is applied consistently, not that every label is right, because both runs could share the same mistake. No person has checked the labels independently. The labels are in the repo so anyone can check or replace them.

**Test.** The rules were written on 100 of the 300 and frozen in a commit before being scored on the other 200. They have not changed since:

| Clause | Correct when flagged (precision) | Clauses found (recall) |
|---|---|---|
| Follows AI laws, licenses or policies | 95% (88 to 98) | 92% (84 to 96) |
| Keeps sensitive information out of AI tools | 92% (80 to 97) | 77% (65 to 86) |
| How AI was used to create IP | 92% (82 to 96) | 89% (79 to 94) |
| Rights to AI training data | 85% (74 to 92) | 90% (79 to 96) |

The sensitive-information rule mostly misses looser wording, such as a promise that AI was not used "in a manner that would affect the confidentiality" of trade secrets.

**Correction.** `validation/estimate.py` combines both sources: the rule's share over all agreements, plus the average difference between label and rule in the test sample, scaled to all agreements that mention AI. This is done separately for each clause and signing year. Intervals come from 2,000 bootstrap draws that resample both the agreements and the test sample. For 2023 there are only 13 test agreements, so read those figures as "close to zero".

**After the test.** Review of the finished results led to three repairs of the agreement set: older date styles are read, related documents such as voting agreements are removed, and restated agreements count once. The set went from 5,984 to 5,779 agreements, the 2026 share mentioning AI from 31.2% to 32.4%, and no clause share moved by more than 0.7 points. Five of the 200 test agreements left the set and are skipped in the correction. The rest of the sample was drawn before 68 agreements were added.

## 3. What explains the rise

- **Deal mix.** Agreements were grouped by filer (tech or not), deal type (merger, asset, equity, SPAC) and length (up to 25,000, 45,000, 60,000 words, or longer). With each group at its 2023 weight, the 2026 share mentioning AI is 29.0% instead of 32.4%. Other length bands change this figure by a few points, not the conclusion.
- **Industry.** Tech means SIC codes 3570-3579, 3660-3679 and 7370-7379.
- **Law firms.** `firms.py` reads the firms named in each notice section. It shows who took part in a deal, not who wrote the clause. Spelling variants make the raw count of 81 slightly too high, so the README says "more than 70".

## 4. Computing deals

**Search.** `keywords.py` builds 2,310 queries that pair a contract term with an AI term, or name an AI company. They return 148,848 documents for 2001 to October 2026. Queries over the SEC's cap of 10,000 results also require "in witness whereof", a phrase found in most signed contracts.

**Selection.** `candidates.py` applies a fixed rule to the contracts filed since 2023. A contract is read if it uses computing terms often, or if it matched an AI company's name and mentions $100 million or more. All 209 were read with the help of a language model, mostly in excerpts, and a second, separate review tried to disprove every amount, category and relationship. `deals.py` then checks each quote and amount against the filing.

- **compute_debt:** loans and notes for GPU servers or other AI computing, counted at the amount committed at signing. Optional increases, tax facilities and general corporate debt are left out.
- **data_center_debt:** the same for data centers when the contract does not say the money is for AI computing. The $2.9 billion total leaves out a $125 million note that a later loan repaid.
- **compute_sale:** a customer buys or rents AI computing. Most prices are blacked out.
- **partner_finance:** money or stock between two companies that a filed contract also shows to be customer and supplier.

One amount cannot be checked by script. CoreWeave's September 2025 amendment is filed as a redline in which the deleted and inserted digits run together. The $3.0 billion is consistent with its stated minimum draw of $2.4 billion.

The purpose of IREN's $2.1 billion of notes comes from a companion contract for the same project. One contract in the ledger, OpenAI's purchase from Cerebras, falls outside the selection rule and is marked as such.

## 5. What didn't hold up

Earlier versions of this project reported these. Each failed a check and was replaced or dropped.

- **Counting filings instead of agreements.** A third of the full-length agreements were repeats.
- **Looking only at agreements with five or more AI mentions.** Many real AI clauses are in agreements that mention AI once or twice.
- **A hand-picked list of ten loans, $30.8 billion.** Reading every candidate added contracts the list had missed.
- **Two Core Scientific loans, $1.0 billion, as AI computing debt.** Their contracts mention only data centers, so they moved to that category.
- **NVIDIA's investments as customer financing.** No filed contract shows that the companies involved buy from NVIDIA.
- **A redaction gap** between computing contracts and others. A few companies caused most of it.

## 6. Known gaps

- A few related documents and repeated deals remain, because titles and shared text are imperfect signals.
- The clauses are counted whether or not they are limited by exceptions or by what the seller knows.
- The search API sometimes repeats a result across pages, so a few documents may be missing.
- Nothing here shows why the clauses spread.

## 7. Independent rebuild

A separate implementation was written from this document alone, without seeing the code, and applied to the earlier set of 5,984 agreements:

| 2026 share | Published then | Rebuilt |
|---|---|---|
| Mentions "artificial intelligence" | 31.2% | 31.6% |
| Follows AI laws, licenses or policies | 19.6% | 21.4% |
| Limits sensitive information going into AI tools | 13.6% | 14.2% |
| How AI was used to create IP | 13.6% | 14.7% |
| Rights to AI training data | 11.8% | 12.4% |

All four clause figures fall inside the published intervals. The rebuild used the same labels and downloaded texts, and it was done with a language model, so it tests the method and code, not the labels.
