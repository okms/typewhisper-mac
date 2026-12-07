import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "verify-norwegian.py"
SPEC = importlib.util.spec_from_file_location("verify_norwegian", SCRIPT)
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)


class NorwegianScoringTests(unittest.TestCase):
    def test_normalizes_case_punctuation_and_nb_diacritics(self):
        self.assertEqual(verify.normalize_text("IKKE, skjærgården!"), "ikke skjærgården")

    def test_word_error_rate_counts_substitution_insertion_and_deletion(self):
        self.assertAlmostEqual(verify.word_error_rate("vi går hjem", "vi går ikke hjem nå"), 2 / 3)

    def test_pooled_corpus_wer_weights_by_reference_words(self):
        metrics = verify.aggregate_wer_metrics([
            ("en to tre", "en to tre"),
            ("fire", "fem seks"),
        ])
        self.assertEqual(metrics["macro_utterance_wer"], 1.0)
        self.assertEqual(metrics["pooled_corpus_wer"], 0.5)
        self.assertEqual(metrics["total_edit_count"], 2)
        self.assertEqual(metrics["reference_word_count"], 4)

    def test_required_terms_are_checked_as_whole_words(self):
        missing = verify.missing_required_terms("Slack er godkjent", ["slack", "ikke"])
        self.assertEqual(missing, ["ikke"])

    def test_numbers_spelled_as_words_match_digits(self):
        self.assertEqual(verify.word_error_rate("Vi talte tre kabler", "Vi talte 3 kabler"), 0.0)
        self.assertGreater(verify.raw_word_error_rate("Vi talte tre kabler", "Vi talte 3 kabler"), 0.0)
        self.assertEqual(verify.missing_required_terms("Nora ventet sytten minutter", ["17"]), [])

    def test_workflow_checks_meaning_forbidden_terms_and_punctuation(self):
        case = {
            "reference": "Ikke send rapporten før Nora har godkjent den.",
            "required_terms": ["ikke", "før", "Nora"],
            "forbidden_terms": ["send rapporten nå"],
            "max_wer": 0.3,
            "punctuation": {"must_end_with_period": True},
        }
        self.assertTrue(verify.evaluate_text(case, "Ikke send rapporten før Nora har godkjent den.")["passed"])
        unsafe = verify.evaluate_text(case, "Send rapporten nå.")
        self.assertFalse(unsafe["passed"])
        self.assertEqual(unsafe["forbidden_terms_present"], ["send rapporten nå"])

    def test_workflow_accepts_one_variant_in_required_term_group(self):
        case = {
            "reference": "Eg kjem fyrst heim.",
            "required_terms": ["eg", "kjem"],
            "required_term_groups": [["fyrst", "først"]],
            "max_wer": 1.0,
        }
        self.assertTrue(verify.evaluate_text(case, "Eg kjem først heim.")["passed"])

    def test_fixture_corpus_has_required_stt_and_workflow_coverage(self):
        _, stt_cases = verify.load_cases(verify.FIXTURE_FILE)
        _, workflow_cases = verify.load_cases(verify.WORKFLOW_FILE)
        self.assertGreaterEqual(sum(case["category"].startswith("adversarial") for case in stt_cases), 4)
        self.assertGreaterEqual(sum(case["language"] == "nb" for case in stt_cases), 2)
        self.assertFalse(any(case["language"] == "nn" for case in stt_cases))
        self.assertTrue(any(case.get("minimum_duration_s", 0) > 15 for case in stt_cases))
        self.assertEqual(sum(case["workflow_kind"] == "bokmal" for case in workflow_cases), 4)
        self.assertEqual({case["language"] for case in workflow_cases if case["workflow_kind"] == "nynorsk"}, {"nb", "nn"})


if __name__ == "__main__":
    unittest.main()
