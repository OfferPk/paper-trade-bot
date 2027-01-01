import importlib.util, pathlib, unittest
spec = importlib.util.spec_from_file_location(
    "health_observer",
    pathlib.Path(__file__).parent.parent / "scripts" / "health_observer.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def row(slot):
    return {"command": "cohort-scan", "event": "job_finish",
            "slot_start_pkt": slot, "status": "completed", "exit_code": 0,
            "started_at_pkt": slot, "finished_at_pkt": slot}

class Observer1905Tests(unittest.TestCase):
    def test_manual_not_counted_timer_counted(self):
        m = mod.observe([row("s1")], ["s1"], source="manual",
                        recorded_at="2027-01-01T19:10:00+05:00")[0]
        t = mod.observe([row("s1")], ["s1"], source="timer",
                        recorded_at="2027-01-01T19:10:00+05:00")[0]
        self.assertFalse(m["counts_toward_24h"]); self.assertTrue(t["counts_toward_24h"])
        self.assertEqual(m["recorded_at"], "2027-01-01T19:10:00+05:00")
        self.assertEqual(m["health"], "incomplete")

    def test_danger_separate_unknown_per_coin(self):
        d = mod.danger_status({"last_scan": {"at_pkt": "2027-01-01T19:01:12+05:00",
                                             "timeframe_minutes": 15}})
        self.assertEqual(d["danger_status"], "scan_recorded")
        self.assertEqual(d["per_coin_status"], "unknown")
        self.assertEqual(mod.danger_status({})["danger_status"], "unknown")

if __name__ == "__main__":
    unittest.main()
