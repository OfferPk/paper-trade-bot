"""Portfolio report tests — Chief format, sirf report."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot import portfolio_report as report

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 10, 28, tzinfo=PKT)


def trade(symbol, pnl, hours_ago, outcome=None):
    return {
        "symbol": symbol,
        "outcome": outcome or ("win" if pnl > 0 else "lose"),
        "pnl": pnl, "gross_pnl": pnl + 0.1, "costs": 0.1,
        "exit_at": (NOW - timedelta(hours=hours_ago)).isoformat(),
    }


def portfolio(trades, started_days_ago=40, open_trade=None):
    return {
        "start_balance": 1000.0,
        "balance": 1000.0 + sum(
            t["pnl"] for t in trades
            if isinstance(t, dict) and isinstance(
                t.get("pnl"), (int, float))),
        "started_at_pkt": (
            NOW - timedelta(days=started_days_ago)).isoformat(),
        "closed_trades": trades,
        "open_trade": open_trade,
    }


class PortfolioReportTests(unittest.TestCase):
    def test_kul_win_lose_pct_expectancy_net(self):
        data = portfolio([trade("AAA", 3.0, 1), trade("BBB", -1.0, 2),
                          trade("CCC", -1.0, 3), trade("DDD", 1.0, 4)])
        r = report.build_report(data, now=NOW)
        k = r["kul"]
        self.assertEqual(k["kul_trade"], 4)
        self.assertEqual((k["win"], k["lose"]), (2, 2))
        self.assertEqual(k["win_pct"], 50.0)
        self.assertEqual(k["lose_pct"], 50.0)
        self.assertEqual(k["net_pnl"], 2.0)
        self.assertEqual(k["expectancy"], 0.5)
        self.assertEqual(k["profit_factor"], 2.0)
        self.assertEqual(k["capital_return_pct"], 0.2)
        self.assertTrue(r["paper_only"])

    def test_muddat_war_rolling_ginti(self):
        data = portfolio([
            trade("A", 1.0, 6),          # 12h mein
            trade("B", -2.0, 20),        # 24h mein, 12h nahi
            trade("C", 4.0, 24 * 5),     # 7d mein, 3d nahi
            trade("D", -1.0, 24 * 20),   # 30d mein, 15d nahi
            trade("E", 9.0, 24 * 40),    # 30d se bahar
        ])
        m = report.build_report(data, now=NOW)["muddat_war"]
        self.assertEqual(m["12_ghantay"]["net_pnl"], 1.0)
        self.assertEqual(m["24_ghantay"]["net_pnl"], -1.0)
        self.assertEqual(m["24_ghantay"]["faida_ya_nuqsan"], "nuqsan")
        self.assertEqual(m["3_din"]["band_trade"], 2)
        self.assertEqual(m["7_din"]["net_pnl"], 3.0)
        self.assertEqual(m["10_din"]["band_trade"], 3)
        self.assertEqual(m["15_din"]["band_trade"], 3)
        self.assertEqual(m["30_din"]["net_pnl"], 2.0)
        self.assertEqual(m["30_din"]["coverage"], "poori_muddat")

    def test_coverage_data_muddat_se_kam(self):
        data = portfolio([trade("A", 1.0, 1)], started_days_ago=2)
        m = report.build_report(data, now=NOW)["muddat_war"]
        self.assertEqual(m["24_ghantay"]["coverage"], "poori_muddat")
        self.assertEqual(m["30_din"]["coverage"],
                         "data_muddat_se_kam")
        self.assertEqual(m["30_din"]["portfolio_umar_din"], 2.0)

    def test_khuli_total_mein_pct_mein_nahi(self):
        data = portfolio([trade("A", 1.0, 1)],
                         open_trade={"symbol": "XRPUSDT",
                                     "direction": "short"})
        k = report.build_report(data, now=NOW)["kul"]
        self.assertEqual(k["kul_trade"], 2)
        self.assertEqual(k["band_trade"], 1)
        self.assertEqual(k["win_pct"], 100.0)
        self.assertEqual(k["khuli_trade"]["symbol"], "XRPUSDT")

    def test_kharab_record_andaza_nahi(self):
        data = portfolio([trade("A", 1.0, 1),
                          {"symbol": "B", "pnl": None},
                          {"symbol": "C", "pnl": 5.0},
                          "kharab"])
        r = report.build_report(data, now=NOW)
        self.assertEqual(r["kharab_record"], 3)
        self.assertEqual(r["kul"]["net_pnl"], 1.0)

    def test_snapshot_atomic_aur_report_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "portfolio.json"
            dest = Path(tmp) / "portfolio-report.json"
            src.write_text(json.dumps(
                portfolio([trade("A", 2.0, 1), trade("B", -1.0, 30)])),
                encoding="utf-8")
            r = report.write_snapshot(now=NOW, source=src, target=dest)
            saved = json.loads(dest.read_text(encoding="utf-8"))
            self.assertEqual(saved["kul"]["net_pnl"], 1.0)
            lines = report.report_lines(r)
            text = "\n".join(lines)
            self.assertIn("Win % overall 50.00", text)
            self.assertIn("Lose % overall 50.00", text)
            self.assertIn("Expectancy kharch ke baad +0.5000", text)
            for label in ("12 ghantay", "24 ghantay", "3 din",
                          "7 din", "10 din", "15 din", "30 din"):
                self.assertIn(label, text)


if __name__ == "__main__":
    unittest.main()
