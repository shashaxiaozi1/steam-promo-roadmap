import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import collector as c
import rebuild_reports
import reviewed_gaps
from capcom_history import publisher_history

DAY = "2026-12-12"


class ReviewedDaysTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.source = self.out / "history/reviewed_gaps.json"
        self.plan = dict(publisher="2K", appid=8870, game_name="BioShock Infinite",
                         tracked_edition="Legacy Edition", failed_package=26595, basis="price_history",
                         start_jst=DAY, end_jst=DAY, usd_list_cents=1999, usd_final_cents=700,
                         discount_percent=65, evidence="Review fixture", sources=["https://example.org/"])
        c.write_json(self.source, [self.plan])

    def status(self, appids):
        c.write_json(self.out / "collection_status/20261212T020000Z.json",
                     dict(date_jst=DAY, publisher="2K", expected_appids=appids, run_id="20261212T020000Z"))

    def test_only_fills_explicit_gap_and_is_idempotent(self):
        self.assertEqual(c.build_reports([], self.out), ([], []))
        self.status([8870])
        for _ in range(2):
            rebuilt = rebuild_reports.rebuild(self.out)
            self.assertEqual((rebuilt["game_days"], rebuilt["recovered_samples"]), (1, 0))
            self.assertEqual(c.read_snapshots(self.out), [])
            game, = c.read_csv(self.out / "powerbi/daily_games.csv")
            self.assertEqual((game["sample_count"], game["package_id"], game["first_observed_utc"],
                              game["last_observed_utc"]), ("0", "", "", ""))
            pub, = c.read_csv(self.out / "powerbi/daily_publishers.csv")
            self.assertEqual((pub["games_on_sale"], pub["sale_share"]), ("1", "1.000000"))
            self.assertEqual(len(c.read_csv(self.out / "powerbi/reconstructed_days.csv")), 1)

    def test_other_missing_games_and_retirements_are_respected(self):
        self.status([8870, 8880])
        games, pubs, cov = c.build_reports([], self.out, include_coverage=True)
        self.assertEqual((len(games), cov[0]["missing_appids"], pubs[0]["games_monitored"],
                          pubs[0]["sale_share"]), (1, "8880", 2, ""))
        state = dict(retired={"8870": dict(catalog_entry={"publisher": "2K"}, effective_date_jst=DAY)})
        self.assertEqual(c.build_reports([], self.out, current_state=state)[0], [])

    def test_recovered_source_sample_wins_without_polluting_price(self):
        self.status([8870])
        row = dict(date_jst=DAY, run_id="20261212T020000Z", publisher="2K", appid="8870",
                   game_name="BioShock Infinite", tracked_edition="Base", package_id="26595",
                   discount_percent="0", sale_price_usd="29.99", is_on_sale=0,
                   observed_at_utc=DAY + "T02:00:00+00:00")
        games, pubs = c.build_reports([row], self.out)
        self.assertEqual((len(games), games[0]["sample_count"], games[0]["lowest_sale_price_usd"],
                          pubs[0]["games_on_sale"]), (1, 1, "29.99", 0))
        self.assertFalse(c.read_csv(self.out / "powerbi/reconstructed_days.csv"))

    def test_approved_no_sale_day_closes_only_its_own_historical_gap(self):
        self.status([8870])
        c.write_json(self.source, [dict(self.plan, discount_percent=0, usd_final_cents=1999)])
        from collection_coverage import build_coverage
        raw = build_coverage([], self.out, c.REPORT_START_RUN_ID, {})
        games, _, _ = reviewed_gaps.resolve(self.out, raw)
        start = DAY + "T00:00:00+00:00"
        plans = {"8870": dict(game_name="Title", eligible_start_utc=start, first_source_event_utc=start)}
        def history():
            return publisher_history(games, [], self.out, {}, plans, {"8870": {"unknown_intervals": []}},
                                     raw, publisher="2K")
        pubs, cov, gaps = history()
        self.assertEqual((pubs[0]["games_on_sale"], cov[0]["is_complete"], gaps), (0, 1, []))
        games[0].pop("reviewed_gap")
        self.assertEqual(history()[0][0]["sale_share"], "")

    def test_duplicate_dates_and_inconsistent_review_rejected(self):
        for plans in ([self.plan] * 2, [dict(self.plan, discount_percent=50)],
                      [dict(self.plan, sources=[])], [dict(self.plan, end_jst="2026-12-11")]):
            c.write_json(self.source, plans)
            with self.assertRaises(ValueError):
                reviewed_gaps.resolve(self.out, [])

    def test_december_decisions_match_failed_packages_in_repository(self):
        from collections import Counter
        days = reviewed_gaps._decisions(ROOT / "data/history/reviewed_gaps.json")
        dec = {k: v for k, v in days.items() if "2026-12-05" <= k[0] <= "2026-12-26"}
        self.assertEqual(Counter(k[2] for k in dec), {"4084710": 22, "2916700": 17, "8870": 15})
        self.assertEqual(sum(v["discount_percent"] > 0 for v in dec.values()), 15)
        self.assertEqual(dec["2026-12-10", "KOEI TECMO", "2916700"]["basis"], "launch_day_inference")
        encountered = Counter()
        for path in (ROOT / "data/collection_status").glob("202612*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            for error in record["errors"]:
                key = record["date_jst"], record["publisher"], str(error["appid"])
                if key in dec:
                    self.assertIn(str(dec[key]["failed_package"]), error["error"])
                    encountered[key] += 1
        self.assertEqual(set(encountered), set(dec))
        self.assertEqual(sum(encountered.values()), 115)
