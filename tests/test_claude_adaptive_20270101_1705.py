import importlib.util, pathlib, tempfile, unittest

spec = importlib.util.spec_from_file_location(
    "health_observer",
    pathlib.Path(__file__).parent.parent / "scripts" / "health_observer.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)


def row(slot, status="completed", code=0):
    return {"command": "cohort-scan", "event": "job_finish",
            "slot_start_pkt": slot, "status": status, "exit_code": code,
            "started_at_pkt": slot, "finished_at_pkt": slot}


class HealthObserverTests(unittest.TestCase):
    def test_ok_missed_error_unknown(self):
        recs = mod.observe([row("s1"), row("s2", "failed", 1),
                            row("s3", "skipped_duplicate")],
                           ["s1", "s2", "s3", "s4"])
        self.assertEqual([r["status"] for r in recs],
                         ["ok", "error", "unknown", "missed_scan"])
        self.assertTrue(all(r["per_coin_status"] == "unknown" for r in recs))

    def test_duplicate_slot_one_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = pathlib.Path(tmp) / "ledger.jsonl"
            recs = mod.observe([row("s1"), row("s1")], ["s1"])
            self.assertEqual(len(mod.append_new(str(ledger), recs)), 1)
            self.assertEqual(mod.append_new(str(ledger), recs), [])
            self.assertEqual(
                len(ledger.read_text().strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
