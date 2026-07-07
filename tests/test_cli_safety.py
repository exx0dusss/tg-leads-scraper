import argparse
from contextlib import redirect_stderr
import io
import unittest

from tg_leads_parser.cli import apply_keyword_cap, validate_safety


def args(**overrides: object) -> argparse.Namespace:
    data = {
        "limit_per_keyword": 20,
        "min_participants": 250,
        "delay": 3.0,
        "detail_delay": 1.0,
        "max_keywords": 25,
        "max_leads": 250,
        "max_about_lookups": 40,
        "include_restricted": False,
        "include_no_contact_signal": False,
        "positive_terms": None,
        "negative_terms": None,
        "advanced": False,
    }
    data.update(overrides)
    return argparse.Namespace(**data)


class CliSafetyTest(unittest.TestCase):
    def test_blocks_broad_search_without_advanced(self) -> None:
        with self.assertRaises(SystemExit):
            validate_safety(args(limit_per_keyword=100))

    def test_allows_broad_search_with_advanced(self) -> None:
        validate_safety(args(limit_per_keyword=100, advanced=True))

    def test_caps_keywords(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            capped = apply_keyword_cap(["a", "b", "c"], 2)
        self.assertEqual(capped, ["a", "b"])

    def test_blocks_single_character_custom_terms(self) -> None:
        with self.assertRaises(SystemExit):
            validate_safety(args(positive_terms="a,ads"))


if __name__ == "__main__":
    unittest.main()
