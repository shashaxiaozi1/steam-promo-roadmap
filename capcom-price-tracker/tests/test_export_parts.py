import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).parents[1]))
import collector as c
import rebuild_reports


class ExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.out = self.data / "powerbi"

    def files(self, stem):
        index = json.loads((self.out / (stem + "_files.json")).read_text())
        return [self.out / name for name in index["files"]]

    def test_existing_power_bi_urls_cover_every_game_day_once(self):
        games = []
        for pub in ("BANDAI NAMCO", "KOEI TECMO", "SQUARE ENIX", "SEGA", "CAPCOM", "KONAMI"):
            for date, count in (("2021-12-31", "0"), ("2022-01-01", "0"), ("2026-12-27", "1")):
                games.append(dict.fromkeys(c.GAME_FIELDS, "") |
                             dict(publisher=pub, date_jst=date, sample_count=count, appid="1"))
        c.write_daily_games(self.data, games)
        paths = self.files("daily_games")
        self.assertEqual([p.name for p in paths], ["daily_games.csv", "daily_games_koei_tecmo_history.csv",
                                                   "daily_games_square_enix_history.csv"])
        primary, koei, square = map(c.read_csv, paths)
        self.assertCountEqual(primary + koei + square, games)
        self.assertEqual([len(primary), len(koei), len(square)], [9, 4, 5])
        self.assertTrue(all(row["sample_count"] == "0" for row in koei + square))

    def test_byte_limit_includes_headers_crlf_and_multibyte_quoted_fields(self):
        rows = [{"id": str(i), "name": '東京,"Test"\r\n第二行'} for i in range(6)]
        buf = io.StringIO(newline="")
        writer = csv.DictWriter(buf, fieldnames=["id", "name"])
        writer.writeheader()
        writer.writerows(rows[:2])
        limit = len(buf.getvalue().encode("utf-8"))
        with patch.object(c, "CSV_PART_BYTES", limit):
            c.write_export(self.data, ["id", "name"], {"daily_games": rows})
            parts = self.files("daily_games")
            self.assertEqual(len(parts), 3)
            self.assertEqual(parts[-1].name, "daily_games.csv")
            self.assertEqual([p.stat().st_size for p in parts], [limit] * 3)
            self.assertEqual([row for p in parts for row in c.read_csv(p)], rows)
            self.assertEqual(c.read_csv(parts[-1]), rows[-2:])
            before = {p: p.read_bytes() for p in self.out.iterdir()}
            with self.assertRaises(c.CollectionError):
                c.write_export(self.data, ["id", "name"], {"daily_games": rows + [{"name": "界" * limit}]})
            self.assertEqual({p: p.read_bytes() for p in self.out.iterdir()}, before)
            c.write_export(self.data, ["id", "name"], {"daily_games": []})
            self.assertEqual(self.files("daily_games"), [parts[-1]])
            self.assertEqual(list(self.out.glob("*.csv")), [parts[-1]])
            self.assertEqual(c.read_csv(parts[-1]), [])

    def test_split_snapshots_survive_collection_rebuild_and_missing_part(self):
        catalog = [{"publisher": "SEGA", "appid": "1", "package_id": "10",
                    "game_name": "Test", "tracked_edition": "Base"}]
        with patch.object(c, "CSV_PART_BYTES", 300):
            for day in (25, 26, 27):
                def fetch(pid):
                    return dict(observed_at_utc=f"2026-12-{day}T00:00:00+00:00",
                                body={"10": dict(success=True, data=dict(
                                    apps=[dict(id=1)], price=dict(currency="USD", initial=1000,
                                                                final=1000, discount_percent=0)))})
                c.collect(catalog, self.data, fetch, f"202612{day}T000000Z")
            before = c.read_snapshots(self.data)
            self.assertEqual(len(before), 3)
            self.assertEqual(len(self.files("snapshots")), 3)
            self.assertEqual(rebuild_reports.rebuild(self.data)["recovered_samples"], 0)
            self.assertEqual(c.read_snapshots(self.data), before)
            self.assertEqual(sum(len(c.read_csv(p)) for p in self.files("daily_games")), 3)
            self.files("snapshots")[0].unlink()
            with self.assertRaises(c.CollectionError):
                c.read_snapshots(self.data)


class RateLimitTests(unittest.TestCase):
    def setUp(self):
        for target, name, value in ((c, "_next_request", 0), (c, "_rate_wait_left", 120),
                                    (c.time, "monotonic", lambda: 100)):
            self.enterContext(patch.object(target, name, value))
        self.sleep = self.enterContext(patch.object(c.time, "sleep"))
        self.open = self.enterContext(patch.object(c.urllib.request, "urlopen"))

    def test_retry_after_delays_retry_and_allows_recovery(self):
        response = io.BytesIO(b'{"10":{"success":true}}')
        response.status, response.headers = 200, {}
        self.open.side_effect = [HTTPError("url", 429, "Too many requests", {"Retry-After": "42"}, None),
                                 response]
        result = c.fetch_package(10)
        self.assertEqual(result["attempt"], 2)
        self.assertTrue(result["body"]["10"]["success"])
        self.sleep.assert_called_once_with(42)

    def test_persistent_limit_stops_requests_without_fabricating_prices(self):
        self.open.side_effect = HTTPError("url", 429, "Too many requests", {}, None)
        self.assertEqual(c.fetch_package(10)["http_status"], 429)
        skipped = c.fetch_package(11)
        self.assertEqual(skipped["attempt"], 0)
        self.assertEqual(self.open.call_count, 3)
        with self.assertRaisesRegex(c.CollectionError, "429"):
            c.parse_price({"package_id": 11}, skipped, "20261227T000000Z")


if __name__ == "__main__":
    unittest.main()
