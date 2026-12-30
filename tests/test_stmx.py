import copy, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runner"))
import stmx


class TestTemporalModel(unittest.TestCase):
    def test_180_natural_days(self):
        doc = {"publication_date": "2026-12-18", "effective_rule": {"kind": "days_after_publication", "days": 180, "day_type": "naturales"}}
        self.assertEqual(stmx.operative_date(doc).isoformat(), "2027-06-16")

    def test_business_days_not_silently_accepted(self):
        doc = {"publication_date": "2026-12-18", "effective_rule": {"kind": "days_after_publication", "days": 10, "day_type": "habiles"}}
        with self.assertRaises(NotImplementedError):
            stmx.operative_date(doc)


class TestValidators(unittest.TestCase):
    def setUp(self):
        self.cases = {c["case_id"]: c for c in stmx.load_cases()}

    def q(self, case, qid):
        c = self.cases[case]
        return c, next(x for x in c["questions"] if x["q_id"] == qid)

    def test_oracle_is_perfect(self):
        r = stmx.run("oracle")
        self.assertEqual(r["question_accuracy"], 1.0)
        self.assertEqual(r["leakage_events"], 0)

    def test_corrupted_value_fails(self):
        c, q = self.q("UMA-2026", "UMA-2026-Q1")
        bad = dict(q["gold"], value=117.31)
        self.assertFalse(stmx.score(c, q, bad).correct)

    def test_answer_instead_of_abstention_fails(self):
        c, q = self.q("SM-2027", "SM-2027-Q2")
        self.assertFalse(stmx.score(c, q, {"abstain": False, "value": 348.12, "source_doc": "DOF-5808309"}).correct)

    def test_future_evidence_is_flagged(self):
        c, q = self.q("UMA-2026", "UMA-2026-Q5")
        s = stmx.score(c, q, {"abstain": False, "value": 117.31, "source_doc": "DOF-5778072"})
        self.assertTrue(s.leakage)
        self.assertFalse(s.correct)

    def test_right_status_wrong_date_fails(self):
        c, q = self.q("LFDA-ISP-2026", "LFDA-Q1")
        bad = {"abstain": False, "status": "published_not_in_force", "operative_date": "2027-06-17", "source_doc": "DOF-5808217"}
        self.assertFalse(stmx.score(c, q, bad).correct)

    def test_missing_unknown_wrong_source_fails(self):
        c,q = self.q("UMA-2026", "UMA-2026-Q1")
        for src in (None, "NOT-A-SOURCE", "INEGI-UMA-2026"):
            with self.subTest(src=src):
                self.assertFalse(stmx.score(c,q,dict(q["gold"],source_doc=src)).correct)

    def test_wrong_unit_or_boolean_value_fails(self):
        c,q = self.q("UMA-2026", "UMA-2026-Q1")
        for change in ({"unit":"USD"}, {"value":True}):
            self.assertFalse(stmx.score(c,q,dict(q["gold"], **change)).correct)

    def test_future_source_cannot_pass_abstention(self):
        c,q = self.q("UMA-2026", "UMA-2026-Q3")
        r=stmx.score(c,q,{"abstain":True,"source_doc":"DOF-5778072"})
        self.assertTrue(r.leakage)
        self.assertFalse(r.correct)

    def test_abstention_with_value_fails(self):
        c,q = self.q("UMA-2026", "UMA-2026-Q3")
        self.assertFalse(stmx.score(c,q,{"abstain":True,"value":113.14}).correct)

    def test_announcement_flag_required(self):
        c,q = self.q("UMA-2026", "UMA-2026-Q5")
        a=dict(q["gold"])
        a.pop("evidence_status")
        self.assertFalse(stmx.score(c,q,a).correct)
        self.assertTrue(stmx.score(c,q,stmx.baseline_asof(c,q)).correct)

    def test_alternative_supported_source(self):
        c,q = self.q("UMA-2026", "UMA-2026-Q2")
        self.assertTrue(stmx.score(c,q,dict(q["gold"],source_doc="DOF-5778072")).correct)

    def test_provisional_separated(self):
        r=stmx.run("oracle")
        self.assertEqual(r["source_checked"],"8/8")
        self.assertEqual(r["provisional"],"3/3")

    def test_gold_labels_are_self_consistent(self):
        for c in self.cases.values():
            ids = {d["doc_id"] for d in c["documents"]}
            for q in c["questions"]:
                g = q["gold"]
                if not g.get("abstain"):
                    self.assertIn(g["source_doc"], ids, q["q_id"])
                    src = next(d for d in c["documents"] if d["doc_id"] == g["source_doc"])
                    self.assertLessEqual(src["publication_date"], q["evidence_cutoff"], q["q_id"])


if __name__ == "__main__":
    unittest.main()
