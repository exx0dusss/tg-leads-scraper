import unittest

from tg_leads_parser.filtering import filter_and_dedupe
from tg_leads_parser.models import Lead


def lead(username: str, participants: int = 1000, **overrides: object) -> Lead:
    data = {
        "source_query": "ai",
        "entity_id": abs(hash(username)) % 100000,
        "title": username,
        "username": username,
        "kind": "channel",
        "url": f"https://t.me/{username}",
        "participants": participants,
        "score": 50,
    }
    data.update(overrides)
    return Lead(**data)


class FilteringTest(unittest.TestCase):
    def test_dedupes_by_username(self) -> None:
        result = filter_and_dedupe([lead("same"), lead("SAME")])
        self.assertEqual(len(result), 1)

    def test_skips_unsafe_and_small_leads(self) -> None:
        result = filter_and_dedupe(
            [
                lead("good", participants=1000),
                lead("small", participants=10),
                lead("fake", fake=True),
            ],
            min_participants=100,
        )
        self.assertEqual([item.username for item in result], ["good"])

    def test_requires_contact_signal_when_enabled(self) -> None:
        result = filter_and_dedupe(
            [
                lead("plain", description="Daily posts about AI."),
                lead("ads", description="Contact admin for ads."),
            ],
            require_contact_signal=True,
        )
        self.assertEqual([item.username for item in result], ["ads"])

    def test_applies_max_leads_after_score_sort(self) -> None:
        result = filter_and_dedupe(
            [
                lead("low", score=10),
                lead("high", score=90),
            ],
            max_leads=1,
        )
        self.assertEqual([item.username for item in result], ["high"])


if __name__ == "__main__":
    unittest.main()
