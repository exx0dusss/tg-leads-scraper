import unittest

from tg_leads_parser.models import Lead
from tg_leads_parser.scoring import has_contact_signal, score_lead


class ScoringTest(unittest.TestCase):
    def test_scores_public_ad_friendly_channel(self) -> None:
        lead = Lead(
            source_query="ai marketing",
            entity_id=1,
            title="AI Marketing Daily",
            username="aimarketing",
            kind="channel",
            url="https://t.me/aimarketing",
            participants=5000,
            description="Contact admin for ads and sponsorship.",
        )

        scored = score_lead(lead)

        self.assertGreaterEqual(scored.score, 70)
        self.assertIn("ad_contact_terms", scored.reason)

    def test_penalizes_unsafe_channel(self) -> None:
        lead = Lead(
            source_query="crypto",
            entity_id=2,
            title="Crypto fake giveaways",
            username="fakecrypto",
            kind="channel",
            url="https://t.me/fakecrypto",
            participants=100000,
            fake=True,
        )

        scored = score_lead(lead)

        self.assertEqual(scored.score, 0)
        self.assertIn("unsafe", scored.reason)

    def test_contact_signal_uses_word_boundaries(self) -> None:
        daily = Lead(
            source_query="ai",
            entity_id=3,
            title="AI Daily",
            username="aidaily",
            kind="channel",
            url="https://t.me/aidaily",
            description="Daily news digest.",
        )
        ads = Lead(
            source_query="ai",
            entity_id=4,
            title="AI Ads",
            username="aiads",
            kind="channel",
            url="https://t.me/aiads",
            description="Contact for ads.",
        )

        self.assertFalse(has_contact_signal(daily))
        self.assertTrue(has_contact_signal(ads))


if __name__ == "__main__":
    unittest.main()
