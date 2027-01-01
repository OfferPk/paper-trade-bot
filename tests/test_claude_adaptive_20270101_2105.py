import importlib.util, pathlib, unittest
spec = importlib.util.spec_from_file_location(
    "health_observer",
    pathlib.Path(__file__).parent.parent / "scripts" / "health_observer.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

class Observer2105Tests(unittest.TestCase):
    def test_cli_source_timer(self):
        log, ledger, slots, source = mod.parse_cli(
            ["log.jsonl", "ledger.jsonl", "--source", "timer", "s1"])
        self.assertEqual((log, ledger, slots, source),
                         ("log.jsonl", "ledger.jsonl", ["s1"], "timer"))
    def test_cli_bad_source_rejected(self):
        with self.assertRaises(ValueError):
            mod.parse_cli(["log", "ledger", "--source=auto", "s1"])
    def test_danger_last_scan_60m_recorded(self):
        d = mod.danger_status({"last_scan": {
            "at_pkt": "2027-01-01T21:01:15+05:00", "timeframe_minutes": 60}})
        self.assertEqual(d["danger_timeframe_minutes"], 60)
        self.assertEqual(d["health"], "incomplete")

if __name__ == "__main__":
    unittest.main()
