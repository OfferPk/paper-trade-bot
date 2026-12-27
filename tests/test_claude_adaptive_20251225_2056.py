"""Claude adaptive 2026-12-25 20:56 diagnostic tests.

Ek outcome_state khata (health = registry), eligible_skip_log
registry mein log_only, har *_log bucket darj. Qaida koi nahi
badalta.
"""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (
    KNOWN_NON_RESOLVER_LOGS, RESOLVER_BUCKET_REGISTRY, outcome_state,
    resolver_health, resolver_registry_report)

NOW = datetime(2026, 12, 25, 16, 0, tzinfo=timezone.utc)


class OutcomeStateTest(unittest.TestCase):
    def test_terminal_statuses_resolved(self):
        for status in ("resolved", "closed", "expired_no_fill"):
            self.assertEqual(
                outcome_state({"status": status})["state"], "resolved")

    def test_filled_alone_not_resolved(self):
        self.assertEqual(
            outcome_state({"status": "filled"})["state"], "open")
        self.assertEqual(
            outcome_state({"status": "tracking",
                           "filled_at": "2026-12-25T10:00:00+00:00"}
                          )["state"], "open")

    def test_seq_resolved_and_gap(self):
        self.assertEqual(outcome_state(
            {"status": "tracking", "seq_status": "resolved"})["state"],
            "resolved")
        self.assertEqual(outcome_state(
            {"status": "tracking",
             "seq_status": "data_gap_retry"})["state"], "data_gap")


class OneLedgerTest(unittest.TestCase):
    def _challenge(self):
        return {
            "friction_pullback_log": [
                {"status": "closed"}, {"status": "expired_no_fill"},
                {"status": "tracking"}],
            "rejected_counterfactual_log": [
                {"status": "resolved"},
                {"status": "tracking", "seq_status": "resolved"},
                {"status": "tracking",
                 "seq_status": "data_gap_retry", "data_gap": True}],
            "capacity_blocked_log": [],
            "scout_volume_rejected_log": [],
            "eligible_skip_log": [{"symbol": "HOMEUSDT"}],
        }

    def test_health_equals_registry_resolved(self):
        challenge = self._challenge()
        health = resolver_health(challenge)
        registry = resolver_registry_report(
            challenge, NOW,
            {k: 1 for k in RESOLVER_BUCKET_REGISTRY})
        for key in health:
            self.assertEqual(health[key]["resolved"],
                             registry["buckets"][key]["resolved"], key)
        self.assertEqual(health["friction_pullback_log"]["resolved"], 2)
        self.assertFalse(
            health["friction_pullback_log"]["integrity_mismatch"])

    def test_eligible_skip_log_only_no_violation(self):
        registry = resolver_registry_report(
            self._challenge(), NOW,
            {k: 1 for k in RESOLVER_BUCKET_REGISTRY})
        bucket = registry["buckets"]["eligible_skip_log"]
        self.assertEqual(bucket["kind"], "log_only")
        self.assertFalse(bucket["resolvable"])
        self.assertEqual(bucket["due"], 0)
        self.assertEqual(
            [v for v in registry["violations"]
             if "eligible_skip" in v], [])

    def test_every_log_bucket_classified(self):
        challenge = self._challenge()
        challenge["signal_log"] = []
        registry = resolver_registry_report(
            challenge, NOW,
            {k: 1 for k in RESOLVER_BUCKET_REGISTRY})
        self.assertEqual(
            [v for v in registry["violations"]
             if "registry ke baghair" in v], [])
        for key in challenge:
            if key.endswith("_log"):
                self.assertTrue(
                    key in RESOLVER_BUCKET_REGISTRY
                    or key in KNOWN_NON_RESOLVER_LOGS, key)


if __name__ == "__main__":
    unittest.main()
