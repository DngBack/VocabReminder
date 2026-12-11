import unittest

from vocab_reminder.matching import alternatives, is_close, normalize


class MatchingTest(unittest.TestCase):
    def test_normalize_ignores_accents_case_punctuation(self):
        self.assertEqual(normalize("  Đang CHẠY, nhanh! "), "dang chay nhanh")

    def test_accepts_without_accents_and_exact(self):
        self.assertTrue(is_close("chay", "chạy"))
        self.assertTrue(is_close("Quả Táo", "quả táo"))

    def test_any_listed_meaning_is_enough(self):
        self.assertTrue(is_close("vận hành", "chạy; vận hành (máy)"))
        self.assertTrue(is_close("may", "chạy; vận hành (máy)"))
        self.assertIn("van hanh", alternatives("chạy; vận hành (máy)"))

    def test_partial_and_keyword_overlap_passes(self):
        self.assertTrue(is_close("chạy", "chạy nhanh"))
        self.assertTrue(is_close("tinh thần", "tinh thần phấn chấn"))

    def test_small_typo_in_long_word_passes(self):
        self.assertTrue(is_close("tinh thân", "tinh thần"))
        self.assertTrue(is_close("phan chan", "phấn chấn"))
        self.assertTrue(is_close("hanh phuc", "hạnh phúc"))

    def test_wrong_answers_fail(self):
        self.assertFalse(is_close("con mèo", "con chó"))
        self.assertFalse(is_close("", "chạy"))
        self.assertFalse(is_close("   ", "chạy"))
        self.assertFalse(is_close("ăn", "chạy nhanh"))
        self.assertFalse(is_close("là", "con chó"))  # stopword alone is not an answer


if __name__ == "__main__":
    unittest.main()
