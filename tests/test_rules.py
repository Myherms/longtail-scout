"""Unit tests untuk aturan LongTail Scout. Jalankan: python3 -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from longtail_scout.config import Config
from longtail_scout.rules import Verdict, evaluate, score_of, vol_mcap


def make(**kw):
    base = dict(coin_id="x", symbol="x", name="X", price=0.1, market_cap=5_000_000,
                volume_24h=500_000, change_24h=3.0, change_7d=12.0, mint="Mint111",
                checks={"vol_mcap": 0.1})
    base.update(kw)
    return Verdict(**base)


class TestVolMcap(unittest.TestCase):
    def test_ratio(self):
        self.assertAlmostEqual(vol_mcap(500_000, 5_000_000), 0.1)

    def test_zero_market_cap_is_unknown(self):
        self.assertIsNone(vol_mcap(1000, 0))


class TestRules(unittest.TestCase):
    def setUp(self):
        self.cfg = Config()

    def test_clean_coin_passes(self):
        v = evaluate(make(), self.cfg)
        self.assertTrue(v.passed)
        self.assertEqual(v.flags, [])

    def test_market_cap_floor(self):
        v = evaluate(make(market_cap=400_000, checks={"vol_mcap": 1.2}), self.cfg)
        self.assertFalse(v.passed)
        self.assertTrue(any("di bawah lantai" in f for f in v.flags))

    def test_live_mint_authority_rejects(self):
        v = evaluate(make(checks={"vol_mcap": 0.1, "mint_authority": "ABC"}), self.cfg)
        self.assertFalse(v.passed)
        self.assertTrue(any("mint authority" in f for f in v.flags))

    def test_freeze_authority_rejects(self):
        v = evaluate(make(checks={"vol_mcap": 0.1, "freeze_authority": "ABC"}), self.cfg)
        self.assertFalse(v.passed)

    def test_missing_mint_rejects(self):
        v = evaluate(make(checks={"vol_mcap": 0.1, "exists": False}), self.cfg)
        self.assertFalse(v.passed)
        self.assertTrue(any("tidak ditemukan" in f for f in v.flags))

    def test_concentration_rejects(self):
        v = evaluate(make(checks={"vol_mcap": 0.1, "top10_share": 0.9}), self.cfg)
        self.assertFalse(v.passed)
        self.assertTrue(any("top 10" in f for f in v.flags))

    def test_thin_volume_ratio_rejects(self):
        v = evaluate(make(checks={"vol_mcap": 0.001}), self.cfg)
        self.assertFalse(v.passed)

    def test_unknown_holder_data_does_not_pass_silently(self):
        v = evaluate(make(checks={"vol_mcap": 0.1, "top10_share": None}), self.cfg)
        self.assertTrue(v.passed)          # tidak dihukum untuk data yang tidak tersedia
        self.assertIsNone(v.checks["top10_share"])


class TestScore(unittest.TestCase):
    def test_score_in_range(self):
        self.assertGreaterEqual(score_of(make()), 0.0)
        self.assertLessEqual(score_of(make()), 1.0)

    def test_deep_drawdown_is_penalised(self):
        low = score_of(make(change_7d=-70))
        good = score_of(make(change_7d=20))
        self.assertLess(low, good)

    def test_concentrated_holders_score_lower(self):
        spread = score_of(make(checks={"vol_mcap": 0.1, "top10_share": 0.2}))
        tight = score_of(make(checks={"vol_mcap": 0.1, "top10_share": 0.7}))
        self.assertGreater(spread, tight)


if __name__ == "__main__":
    unittest.main()
