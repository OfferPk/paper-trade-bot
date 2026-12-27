"""Claude report #23 tajweez: momentum gate abs() jaanch.

ORCA short momentum -0.5333 pass hua tha; shak tha ke gate sirf
musbat momentum dekhta hai aur short block ho jata hai. Code
learning.momentum_band abs(float(mom)) istemal karta hai — yeh
test usi symmetry ko bandh deta hai taake kal ko koi abs() hataye
to test foran pakray. Sirf diagnostic test hai, koi qaida nahi badla.
"""
import unittest

from paper_trade_bot.learning import momentum_band


class MomentumBandAbsTest(unittest.TestCase):
    def test_short_momentum_pass_band(self):
        # ORCA wala asal case: -0.5333 darmiyani band mein aana chahiye,
        # "<0.30" block band mein nahi.
        self.assertEqual(momentum_band(-0.5333), "0.30-0.60")
        self.assertEqual(momentum_band(0.5333), "0.30-0.60")

    def test_symmetric_bands(self):
        for value in (0.20, 0.53, 0.75):
            self.assertEqual(momentum_band(value), momentum_band(-value))

    def test_weak_both_directions_block_band(self):
        self.assertEqual(momentum_band(0.20), "<0.30")
        self.assertEqual(momentum_band(-0.20), "<0.30")

    def test_none_is_na(self):
        self.assertEqual(momentum_band(None), "na")


if __name__ == "__main__":
    unittest.main()


class CrossExchangeReasonClassTest(unittest.TestCase):
    def test_three_classes(self):
        from paper_trade_bot.diagnostics import cross_exchange_reason_class
        self.assertEqual(
            cross_exchange_reason_class(
                "okx par instrument maujood nahi")["class"], "no_coverage")
        self.assertEqual(
            cross_exchange_reason_class(
                "binance HTTP 400 qeemat nahi mili")["class"], "api_error")
        self.assertEqual(
            cross_exchange_reason_class(
                "cross-exchange farq 71.579% hadd 0.5% se zyada")["class"],
            "price_mismatch")

    def test_entry_always_blocked(self):
        from paper_trade_bot.diagnostics import cross_exchange_reason_class
        for text in ("instrument maujood nahi", "HTTP 400",
                     "farq 71.579% hadd se zyada", ""):
            rec = cross_exchange_reason_class(text)
            self.assertTrue(rec["blocks_entry"])
            self.assertTrue(rec["diagnostic_only"])


class WideStopShortTagTest(unittest.TestCase):
    def test_tag_and_proof_exclusion(self):
        from paper_trade_bot.diagnostics import wide_stop_short_tag
        rec = wide_stop_short_tag("short", 0.8883)
        self.assertEqual(rec["tag"], "wide_stop_short")
        self.assertTrue(rec["counts_for_proof"])
        self.assertFalse(rec["blocks_entry"])
        # ORCA/STRN shart se pehle ke hain: saboot mein nahi.
        old = wide_stop_short_tag("short", 0.5188, registered=False)
        self.assertEqual(old["tag"], "wide_stop_short")
        self.assertFalse(old["counts_for_proof"])

    def test_narrow_or_long_no_tag(self):
        from paper_trade_bot.diagnostics import wide_stop_short_tag
        self.assertIsNone(wide_stop_short_tag("short", 0.30)["tag"])
        self.assertIsNone(wide_stop_short_tag("long", 0.90)["tag"])
