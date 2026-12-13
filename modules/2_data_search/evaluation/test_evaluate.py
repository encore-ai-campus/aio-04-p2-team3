import contextlib
import io
import unittest
from importlib import import_module
from unittest.mock import patch


evaluation = import_module("modules.2_data_search.evaluation.evaluate")
LAW = "근로기준법"
REFERENCE_DATE = "2026-12-10"


class EvaluationTests(unittest.TestCase):
    def evaluate_case(self, case, articles, limit=3):
        with patch.object(evaluation.search, "search_law_articles",
                          return_value={"status": "success", "data": {"articles": articles[:limit]}}):
            return evaluation.evaluate([case], REFERENCE_DATE, limit)[0]

    def test_only_verified_alternatives_count_at_their_original_rank(self):
        case = {"id": "any", "question": "예시", "expect_law": LAW,
                "expect_any": ["제26조", "제27조"]}
        articles = [
            {"law": LAW, "article": "제26조", "verified": "unverified"},
            {"law": LAW, "article": "제27조"},
            {"law": LAW, "article": "제27조", "verified": "verified"},
        ]
        missed = self.evaluate_case(case, articles, limit=2)
        hit = self.evaluate_case(case, articles)

        self.assertFalse(missed["ok"])
        self.assertIsNone(missed["rank"])
        self.assertFalse(evaluation.strict_top(hit))
        self.assertEqual(hit["rank"], 3)
        self.assertEqual(evaluation.rates([missed, hit])["hit_at_3"], 1)

    def test_compound_question_requires_each_law_and_article_to_be_verified(self):
        other_law = "최저임금법"
        case = {"id": "compound", "question": "예시", "expect_all": [
            {"law": LAW, "article": "제43조"}, {"law": other_law, "article": "제6조"},
        ]}
        articles = [
            {"law": LAW, "article": "제43조", "verified": "verified"},
            {"law": LAW, "article": "제6조", "verified": "verified"},
            {"law": other_law, "article": "제6조", "verified": "unverified"},
            {"law": other_law, "article": "제6조", "verified": "verified"},
        ]
        partial = self.evaluate_case(case, articles)
        complete = self.evaluate_case(case, articles, limit=4)

        self.assertFalse(partial["ok"])
        self.assertIsNone(partial["rank"])
        self.assertEqual(partial["missing_required"], ["최저임금법 제6조"])
        self.assertTrue(complete["ok"])
        self.assertEqual(complete["missing_required"], [])
        self.assertEqual(complete["rank"], 4)
        summary = evaluation.summarize([partial, complete])
        self.assertEqual((summary["required_cases"], summary["required_complete"]), (2, 1))
        self.assertEqual(summary["scored"], 0)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            evaluation.print_rows([partial])
        self.assertIn("누락된 필수 근거=최저임금법 제6조", output.getvalue())

    def test_validate_rejects_invalid_or_conflicting_requirements(self):
        base = {"id": "compound", "question": "예시"}
        first = {"law": LAW, "article": "제26조"}
        second = {"law": LAW, "article": "제27조"}
        self.assertEqual(evaluation.validate_cases([{**base, "expect_all": [first, second]}]), [])
        for invalid in ([], [first], [first, first], [first, {"article": "제27조"}]):
            with self.subTest(required=invalid):
                self.assertTrue(evaluation.validate_cases([{**base, "expect_all": invalid}]))
        self.assertTrue(evaluation.validate_cases([
            {**base, "expect_any": ["제26조"], "expect_all": [first, second]},
        ]))

    def test_new_compound_expectations_are_included_in_the_blind_signature(self):
        blind = evaluation.load_blind_cases()
        self.assertEqual(evaluation.verify_blind_lock(blind), [])
        updated = [{**blind[0], "expect_all": [
            {"law": LAW, "article": "제26조"}, {"law": LAW, "article": "제27조"},
        ]}, *blind[1:]]
        self.assertTrue(evaluation.verify_blind_lock(updated))

    def test_blind_threshold_requires_verified_hits_on_clean_questions(self):
        blind = evaluation.load_blind_cases()
        cases_by_question = {case["question"]: case for case in blind}
        contaminated = evaluation.blind_contaminated_ids(blind)
        clean_case = next(case for case in blind
                          if case.get("expect_any") and case["id"] not in contaminated)

        for spoiled in (set(), {clean_case["id"]}):
            with self.subTest(spoiled=spoiled):
                def search_fixture(question, *_args):
                    case = cases_by_question[question]
                    if case.get("expect_out_of_scope"):
                        return {"status": "empty", "data": {"out_of_scope": {"reason": "fixture"}}}
                    verified = "unverified" if case["id"] in contaminated | spoiled else "verified"
                    article = {"law": case["expect_law"], "article": case["expect_any"][0],
                               "verified": verified}
                    return {"status": "success", "data": {"articles": [article]}}

                with patch.object(evaluation.search, "search_law_articles", side_effect=search_fixture), \
                        contextlib.redirect_stdout(io.StringIO()):
                    code = evaluation.main(["--blind-only", "--reference-date", REFERENCE_DATE,
                                            "--fail-under-blind", "1.0"])
                self.assertEqual(code, 1 if spoiled else 0)


if __name__ == "__main__":
    unittest.main()
