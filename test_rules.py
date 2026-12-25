"""Run: python -m unittest   (offline checks of the rules the findings depend on)"""
import unittest

import clauses, deals, features, keywords, texts, trend
from scraper import doc_type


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
        self.assertEqual(sum(q.endswith(keywords.CONTRACT_SIGNAL) for q in qs.values()), 30)
        self.assertEqual(qs["PARTY-0029"], '"CoreWeave" "in witness whereof"')

    def test_trend_counts_only_the_right_exhibits(self):
        def is_merger(form, ft):
            return trend.is_exhibit({"form": form, "file_type": ft}, "EX-2")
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
        original, features.full = features.full, lambda d: features.shingles(features.words(docs[d]))
        try:
            sk = {d: sorted(features.shingles(features.words(t)))[:features.SKETCH] for d, t in docs.items()}
            return features.copies(sk, rank=["old", "new"].index)
        finally:
            features.full = original

    def test_refiled_contract_points_to_the_earliest(self):
        text = " ".join(f"word{i}" for i in range(2000))
        self.assertEqual(self.run_copies(text, text + " page 2 of 2"), {"new": "old"})

    def test_amended_contract_is_not_a_copy(self):
        text = " ".join(f"word{i}" for i in range(2000))
        amended = " ".join(f"word{i}" if i > 200 else f"changed{i}" for i in range(2000))
        self.assertEqual(self.run_copies(text, amended), {})


class Clauses(unittest.TestCase):
    def test_promise_found(self):
        for s in ("The Company has not included any trade secrets or confidential information in any prompts or inputs "
                  "into any Generative AI Tools.",
                  "No employee has input any Company confidential information into any artificial intelligence tool."):
            self.assertTrue(clauses.no_secrets_promise(s)[0], s)

    def test_training_exception(self):
        promise = "The Company has not included any trade secrets in any prompts or inputs into any Generative AI Tools"
        self.assertTrue(clauses.no_secrets_promise(promise + ", except where such tools do not train on them.")[1])
        self.assertFalse(clauses.no_secrets_promise(promise + ". The Company does not train AI models.")[1])

    def test_other_ai_text_is_not_the_promise(self):
        for s in ("The Company uses AI Technologies in its products and has not received any claim about them.",
                  "The Company discloses confidential information to lenders under customary terms."):
            self.assertFalse(clauses.no_secrets_promise(s)[0], s)


class Ledger(unittest.TestCase):
    row = {"exact_quote": "not in excess of $2,300,000,000", "max_usd": "2300000000"}

    def test_wrong_quote_or_amount_is_caught(self):
        self.assertEqual(deals.problems(self.row, "amount not in  excess of $2,300,000,000."), [])
        self.assertEqual(len(deals.problems(self.row, "amount not in excess of $2,400,000,000.")), 1)
        self.assertEqual(len(deals.problems(self.row | {"max_usd": "2600000000"}, self.row["exact_quote"])), 1)

    def test_ledger_amounts_match_their_quotes(self):
        for r in deals.rows():
            self.assertEqual(deals.problems(r, r["exact_quote"]), [], r["url"])


if __name__ == "__main__":
    unittest.main()
