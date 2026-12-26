"""Run: python -m unittest   (offline checks of the rules the findings depend on)"""
import csv, unittest
from unittest import mock

import numpy as np

import agreements, clauses, deals, features, findings, keywords, sec, texts
from scraper import doc_type
from validation.estimate import estimate
from validation.score import kappa, wilson


class Search(unittest.TestCase):
    def test_doc_types(self):
        cases = [
            ("8-K", "EX-10.1", "Contract exhibit"),
            ("S-1", "EX-2.1", "Merger/acquisition exhibit"),
            ("6-K", "EX-2", "Other exhibit"),                  # foreign EX-2 = report section, not a merger
            ("10-K", "EX-21", "Other exhibit"),                # subsidiaries list, NOT EX-2.x
            ("10-K", "EX-4.1", "Other exhibit"),               # US EX-4 = securities instruments
            ("20-F", "EX-4.3", "Contract exhibit"),            # 20-F EX-4 = material contracts
            ("NPORT-P", "NPORT-P", "Fund/ownership filing"),
            ("8-K", "EX-99.1", "Press release/other exhibit"),
            ("10-K", "10-K", "Annual/quarterly report"),
            ("8-K/A", "8-K/A", "Current report (8-K)"),
        ]
        for form, ft, want in cases:
            self.assertEqual(doc_type({"form": form, "file_type": ft}), want, (form, ft))

    def test_queries_unique_and_stable(self):
        q = keywords.build_queries()
        self.assertEqual(len({t.lower() for _, _, t in q}), len(q))
        self.assertEqual(q[0], ("MSA-0001", "MSA", '"master services agreement" "artificial intelligence"'))

    def test_every_broad_query_is_narrowed(self):
        """A misspelled entry in NARROWED would silently leave that query over the API cap."""
        qs = {qid: q for qid, _, q in keywords.build_queries()}
        self.assertEqual(sum(q.endswith(keywords.CONTRACT_SIGNAL) for q in qs.values()), 33)
        self.assertEqual(qs["PARTY-0029"], '"CoreWeave" "in witness whereof"')

    def test_trend_counts_only_the_right_exhibits(self):
        def is_merger(form, ft):
            return sec.is_exhibit({"form": form, "file_type": ft}, "EX-2")
        self.assertTrue(is_merger("8-K", "EX-2.1") and is_merger("8-K", "EX-2"))
        self.assertFalse(is_merger("10-K", "EX-21.1") or is_merger("6-K", "EX-2.1") or is_merger("8-K", "EX-10.1"))


class Text(unittest.TestCase):
    def test_clean_keeps_clauses_apart_and_drops_code(self):
        raw = "<style>p{}</style><p>1.&nbsp;Fees</p><div>2. Term &amp; <b>Renewal</b></div>"
        self.assertEqual(texts.clean(raw), "1. Fees\n2. Term & Renewal")

    def test_old_windows_quotes_survive(self):
        self.assertEqual(texts.decode(b"\x93Agreement\x94"), "\u201cAgreement\u201d")

    def test_ai_terms_skip_lookalikes(self):
        def ai(s):
            return len(features.AI.findall(s)) + len(features.AI_CAPS.findall(s))
        self.assertEqual(ai("Seller uses AI and artificial intelligence."), 2)
        self.assertEqual(ai("He said the Aide paid A.I.G. in Dubai."), 0)

    def test_redactions(self):
        self.assertEqual(len(features.REDACTED.findall("pay [***] per [ * * * ] by [Redacted], see [1]")), 3)


class Copies(unittest.TestCase):
    def run_copies(self, a, b):
        docs = {"old": a, "new": b}
        features.full.cache_clear()
        with mock.patch.object(texts, "load", docs.get):
            sk = {d: sorted(features.shingles(features.words(t)))[:features.SKETCH] for d, t in docs.items()}
            return features.copies(sk, rank=["old", "new"].index)

    def test_refiled_contract_points_to_the_earliest(self):
        text = " ".join(f"word{i}" for i in range(2000))
        self.assertEqual(self.run_copies(text, text + " page 2 of 2"), {"new": "old"})

    def test_amended_contract_is_not_a_copy(self):
        text = " ".join(f"word{i}" for i in range(2000))
        amended = " ".join(f"word{i}" if i > 200 else f"changed{i}" for i in range(2000))
        self.assertEqual(self.run_copies(text, amended), {})


class Agreements(unittest.TestCase):
    def test_kind_and_amendments(self):
        for head, want in (("AGREEMENT AND PLAN OF MERGER by and among", ("merger", False)), ("BUSINESS COMBINATION AGREEMENT", ("spac", False)),
                           ("ASSET PURCHASE AGREEMENT between", ("asset", False)), ("MEMBERSHIP INTEREST PURCHASE AGREEMENT", ("equity", False)),
                           ("AMENDMENT NO. 2 TO AGREEMENT AND PLAN OF MERGER", ("merger", True)), ("BYLAWS OF THE COMPANY", ("other", False)),
                           ("VOTING AND SUPPORT AGREEMENT. Concurrently the parties enter into an Agreement and Plan of Merger", ("other", False)),
                           ("AGREEMENT AND PLAN OF MERGER by and among A and B. Exhibit A: Form of Voting Agreement", ("merger", False)),
                           ("ACQUISITION AGREEMENT between", ("equity", False))):
            self.assertEqual(agreements.classify(head), want, head)

    def test_signing_date(self):
        head = "PURCHASE AGREEMENT among the Trust U/T/A dated December 18, 2020 and Buyer, dated as of January 22, 2025"
        self.assertEqual(agreements.signed(head, "2025-01-23"), "2025-01-22")          # the trust's date is not the agreement's
        self.assertEqual(agreements.signed("Dated as of May 1, 2026", "2025-01-23"), "")  # a date after filing is a typo or a deadline
        for text in ("made as of the 22 nd day of January, 2025", "Dated 22 January 2025", "as of this 22nd day of January 2025"):
            self.assertEqual(agreements.signed(text, "2025-01-23"), "2025-01-22", text)

    def test_both_sides_filing_one_deal(self):
        body = [f"word{i}" for i in range(3000)]
        docs = {"buyer": " ".join(body), "seller": " ".join(body + [f"schedule{i}" for i in range(1500)]),
                "other": " ".join(body[:600] + [f"different{i}" for i in range(2400)])}
        rows = [{"doc_id": d, "signed": "2026-01-05", "filed": f"2026-01-0{i}", "_sketch": sorted(features.shingles(t.split()))[:features.SKETCH]}
                for i, (d, t) in enumerate(docs.items(), 6)]
        features.full.cache_clear()
        with mock.patch.object(texts, "load", docs.get):
            self.assertEqual(agreements.same_deal(rows), {"seller": "buyer"})
            days = {"buyer": "2025-11-01", "seller": "2026-01-05", "other": "2026-02-01"}
            later = [r | {"signed": days[r["doc_id"]], "restated": r["doc_id"] != "buyer"} for r in rows]
            self.assertEqual(agreements.restatements(later), {"seller": "buyer"})           # a restated deal counts once, at its first signing
            self.assertEqual(agreements.restatements([r | {"restated": False} for r in later]), {})


class Clauses(unittest.TestCase):
    CASES = {
        "secrets": (
            "The Company has not included any trade secrets or confidential information in any prompts or inputs into any Generative AI Tools",
            "No Personal Information has been submitted or made available to any third-party AI Technology"),
        "ip_creation": ("None of the Owned Intellectual Property was created by or with the use of a generative artificial intelligence tool",
                        "The Company has not used Generative AI Tools to develop any Owned Intellectual Property"),
        "training_data": ("The Company has all rights and licenses required to use the Training Data used to train the Company AI Products",),
        "compliance": ("The Company uses all AI Technologies in compliance with applicable license terms and Laws",)}
    NEITHER = (
        "The Company has taken reasonable measures to protect its trade secrets and confidential information",
        "“AI Tools” means any artificial intelligence tool, including one that complies with law or is trained on confidential inputs",
        "The Company has provided Parent with copies of all artificial intelligence vendor agreements")

    def test_each_rule_finds_its_clause(self):
        for name, sentences in self.CASES.items():
            for s in sentences:
                self.assertTrue(clauses.RULES[name](s), f"{name}: {s}")

    def test_other_text_is_not_flagged(self):
        for s in self.NEITHER:
            self.assertEqual([n for n, rule in clauses.RULES.items() if rule(s)], [], s)

    def test_company_names_are_not_ai_terms(self):
        self.assertEqual(clauses.ai_windows("Tempus AI, Inc. and C3 AI Holdings agree to merge.")[1], 0)
        self.assertEqual(clauses.ai_windows("Tempus AI, Inc. uses AI tools.")[1], 1)


class Estimates(unittest.TestCase):
    def test_correction_adds_back_missed_clauses(self):
        """100 agreements, 40 mention AI, the rule flags 10; it missed 1 of 10 sampled ones, so 4 of the 40 are added back."""
        rule = np.array([1] * 10 + [0] * 90)
        mentions, errors = np.array([1] * 40 + [0] * 60), np.array([1] + [0] * 9)
        self.assertAlmostEqual(estimate(rule, mentions, errors), 0.14)

    def test_kappa_and_interval_match_textbook_values(self):
        self.assertAlmostEqual(kappa([(1, 1)] * 20 + [(1, 0)] * 5 + [(0, 1)] * 10 + [(0, 0)] * 15), 0.4)
        low, high = wilson(8, 10)
        self.assertAlmostEqual(low, 0.490, 3)
        self.assertAlmostEqual(high, 0.943, 3)


class Ledger(unittest.TestCase):
    row = {"doc_id": "x", "quote": "not in excess of $2,300,000,000", "amount_usd": "2300000000"}

    def test_wrong_quote_or_amount_is_caught(self):
        self.assertEqual(deals.problems(self.row, "amount not in  excess of $2,300,000,000."), [])
        self.assertEqual(len(deals.problems(self.row, "amount not in excess of $2,400,000,000.")), 1)
        self.assertEqual(len(deals.problems(self.row | {"amount_usd": "2600000000"}, self.row["quote"])), 1)
        self.assertEqual(len(deals.problems(self.row | {"purpose_quote": "to buy GPU servers"}, self.row["quote"])), 1)

    def test_ledger_amounts_match_their_quotes(self):
        for r in deals.rows():
            self.assertEqual(deals.problems(r | {"purpose_quote": ""}, r["quote"]), [], r["url"])

    def test_every_deal_was_a_candidate_or_says_otherwise(self):
        with open(deals.HERE / "data" / "deal_candidates.csv", encoding="utf-8") as f:
            read = {r["doc_id"] for r in csv.DictReader(f)}
        self.assertEqual([r["url"] for r in deals.rows() if r["found_by"] == "rule" and r["doc_id"] not in read], [])


class Readme(unittest.TestCase):
    def test_readme_matches_the_data(self):
        """The main numbers in the README must come from findings.py."""
        f = findings.compute()
        text = (deals.HERE / "README.md").read_text(encoding="utf-8")
        for name, label in (("compliance", "Follows AI laws"), ("secrets", "Limits sensitive"), ("ip_creation", "Says how AI"), ("training_data", "Covers rights")):
            line = next(x for x in text.splitlines() if x.startswith(f"| {label}"))
            years = f["clauses"][name]
            want = [f"{years[y][0]}%" for y in ("2023", "2024", "2025", "2026")] + [f"{years['2026'][1]}% to {years['2026'][2]}%"]
            self.assertEqual([c.strip() for c in line.strip("|").split("|")][1:], want)
        for want in (f"{f['agreements']:,} of them", f"from {f['ai_share']['2023']}% in 2023 to {f['ai_share']['2026']}% in 2026",
                     f"{f['ai_share_tech']['2024']:.0f}% of agreements filed by tech", f"against {f['ai_share_other']['2024']:.0f}% for all others",
                     f"others had reached {f['ai_share_other']['2026']:.0f}%", f"would still be {f['ai_share_2026_with_2023_mix']}%",
                     f"{f['ai_share_jan_oct']['2023']}% in 2023 and {f['ai_share_jan_oct']['2026']}% in 2026",
                     f"more than {f['firms']['most_by_one_firm']} of them",
                     f"{f['secrets_prompts_or_inputs']} of the {f['firms']['agreements_since_2024']} use a form of",
                     f"The {f['firms']['agreements_since_2024']} agreements found with it",
                     f"set out ${f['debt']['total_bn']} billion", f"accounts for ${f['debt']['by_borrower_bn']['CoreWeave']:.1f} billion",
                     f"worth ${f['debt']['unsigned_bn']} billion, were filed without", f"Another ${f['data_center_debt_bn']} billion",
                     f"{f['repeat_share']}% were repeats", f"has {f['coverage']}% of the agreements"):
            self.assertIn(want, text)
        self.assertEqual(f["debt"]["contracts"], 15)


if __name__ == "__main__":
    unittest.main()
