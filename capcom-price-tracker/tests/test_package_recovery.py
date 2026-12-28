"""Exercise both daily paths with offline US storefront and package fixtures."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parents[1]))
import collector as c
from availability import app_url
from package_recovery import select, verify

RUN = "20261228T020000Z"
TIME = "2026-12-28T02:00:00+00:00"


def fixture():
    item = dict(publisher="UBISOFT", appid="4084710", game_name="Rayman Legends Retold",
                package_id="1603344", tracked_edition="Base", tracking_note="Preserve me")
    bad = dict(package_id=1603344, http_status=200, observed_at_utc=TIME, body={"1603344": {"success": False}})
    title = item["game_name"] + " - Standard Edition"
    price = dict(currency="USD", initial=3999, final=3999, discount_percent=0)
    sub = dict(packageid=1431921, option_text=title + " - $39.99",
               is_free_license=False, price_in_cents_with_discount=3999)
    deluxe = dict(sub, packageid=1603324, option_text=item["game_name"] + " - Deluxe Edition - $49.99",
                  price_in_cents_with_discount=4999)
    app = dict(steam_appid=4084710, type="game", is_free=False, name=item["game_name"],
               publishers=["Ubisoft"], packages=[1431921, 1603324], release_date={"coming_soon": False},
               package_groups=[{"subs": [sub, deluxe]}], price_overview=price.copy())
    pkg = dict(name=title, apps=[{"id": 4084710}], price=price)
    return item, bad, app, pkg


def store(app):
    return dict(http_status=200, observed_at_utc=TIME, body={"4084710": dict(success=True, data=app)})


def package(pkg):
    return dict(package_id=1431921, http_status=200, observed_at_utc=TIME,
                body={"1431921": dict(success=True, data=pkg)})


class ReplacementTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.path = self.out / "catalog.csv"
        self.item, self.bad, self.app, self.pkg = fixture()
        self.pack = package(self.pkg)
        self.request = Mock(return_value=store(self.app))
        self.fetch = Mock(side_effect={1603344: self.bad, 1431921: self.pack}.__getitem__)
        c.atomic_csv(self.path, list(self.item), [self.item])

    def collect(self, audit=False):
        return c.collect(c.load_catalog(self.path), self.out, self.fetch, RUN,
                         catalog_path=self.path, edition_request=self.request,
                         availability_request=self.request if audit else None)

    def test_same_run_sample_preserves_original_response_and_updates_next_run(self):
        result = self.collect()
        self.assertEqual((result["status"], result["rows"], result["collection_errors"]), ("complete", 1, []))
        self.request.assert_called_once_with(app_url(4084710))
        saved = c.load_catalog(self.path)[0]
        self.assertEqual((saved["package_id"], saved["appid"]), ("1431921", "4084710"))
        self.assertIn("Preserve me", saved["tracking_note"])
        status = c.read_state(self.out / f"collection_status/{RUN}.json")
        self.assertEqual(status["package_checks"][0]["old_package_id"], 1603344)
        self.assertEqual(status["package_checks"][0]["new_package_id"], 1431921)
        logs = [json.loads(x) for x in Path(result["raw"]).read_text().splitlines()]
        self.assertEqual(logs[0]["body"], self.bad["body"])
        self.assertEqual([x["recovery"] for x in logs[1:]], ["store", "package"])
        self.fetch.reset_mock()
        c.collect([saved], self.out, self.fetch, "20261228T040000Z",
                  catalog_path=self.path, edition_request=self.request)
        self.fetch.assert_called_once_with(1431921)
        self.assertEqual(self.request.call_count, 1)
        self.assertEqual([x["package_id"] for x in c.read_snapshots(self.out)], ["1431921"] * 2)

    def test_morning_uses_existing_audit_once_and_clears_pending(self):
        path = c.lifecycle_path(self.out, "UBISOFT")
        c.write_json(path, {"pending": {"4084710": {"dates": ["2026-12-27"]}}})
        result = self.collect(audit=True)
        self.request.assert_called_once_with(app_url(4084710))
        self.assertEqual(result["package_checks"][0]["status"], "replaced")
        self.assertEqual(c.read_state(path)["pending"], {})

    def test_legacy_requires_sole_offer_and_explicit_store_rename(self):
        title = self.item["game_name"] + ": Legacy Edition"
        self.app.update(name=title, packages=[1431921])
        self.app["package_groups"][0]["subs"] = [dict(packageid=1431921, is_free_license=False,
            price_in_cents_with_discount=700, option_text=title + ' - <span>$19.99</span> $7.00')]
        self.app["price_overview"].update(initial=1999, final=700, discount_percent=65)
        self.pkg.update(name=title, price=self.app["price_overview"].copy())
        self.assertEqual(self.collect()["status"], "complete")
        self.assertEqual(c.load_catalog(self.path)[0]["tracked_edition"], "Legacy Edition")
        self.assertEqual(c.read_snapshots(self.out)[0]["discount_percent"], "65")

    def test_verified_early_purchase_bonus(self):
        title = self.item["game_name"] + " with Early Purchase Bonus"
        self.app["package_groups"][0]["subs"][0]["option_text"] = title
        self.app["dlc"] = [888]
        self.pkg.update(name=title, apps=[{"id": 4084710}, {"id": 888}])
        self.assertEqual(self.collect()["status"], "complete")

    def test_ambiguous_offer_preserves_catalog_and_blanks_rate(self):
        subs = self.app["package_groups"][0]["subs"]
        subs[1]["option_text"] = self.item["game_name"]
        result = self.collect()
        self.assertEqual(result["package_checks"][0]["reason"], "no_unique_matching_offer")
        self.assertEqual(c.load_catalog(self.path), [self.item])
        self.assertEqual(c.read_snapshots(self.out), [])
        self.assertEqual(c.read_csv(self.out / "powerbi/daily_publishers.csv")[0]["sale_share"], "")
        self.assertEqual(c.read_csv(self.out / "powerbi/collection_coverage.csv")[0]["missing_appids"], "4084710")

    def test_nonresponses_do_not_start_swaps(self):
        from package_recovery import checkable_failure
        for failure in [dict(self.bad, http_status=429), dict(self.bad, http_status=503),
                        dict(self.bad, error="timeout"), dict(self.bad, rate_limited=True),
                        dict(http_status=200, body={}), dict(http_status=200, body=[])]:
            self.assertFalse(checkable_failure(self.item, failure))
        self.bad.update(http_status=429, error="429", rate_limited=True)
        self.assertEqual(self.collect()["status"], "failed")
        self.request.assert_not_called()

    def test_price_removed_from_retired_offer(self):
        self.bad["body"]["1603344"] = {"success": True, "data": {"apps": [{"id": 4084710}]}}
        self.assertEqual(self.collect()["status"], "complete")

    def test_new_package_cannot_cross_jst_midnight(self):
        self.pack.update(observed_at_utc="2026-12-28T15:00:00Z")
        self.assertEqual(self.collect()["package_checks"][0]["reason"], "replacement_crossed_midnight_JST")
        self.assertEqual(c.load_catalog(self.path), [self.item])

    def test_invalid_or_still_listed_offers_never_selected(self):
        for changes in (dict(steam_appid=1), dict(type="dlc"), dict(publishers=["Other"]),
                        dict(is_free=True), dict(packages=[1603344, 1431921]),
                        dict(package_groups=[]), dict(name="Different Title"),
                        dict(name=self.item["game_name"] + " Legacy Edition")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                select(self.item, store(dict(self.app, **changes)), set(), {})
        with self.assertRaisesRegex(ValueError, "already_tracked"):
            select(self.item, store(self.app), {1431921}, {})
        for sub in (dict(is_free_license=True), dict(option_text="Rayman Legends Retold Upgrade"),
                    dict(option_text="Rayman Legends Retold Gold Edition")):
            self.app["package_groups"][0]["subs"][0].update(is_free_license=False)
            self.app["package_groups"][0]["subs"][0].update(sub)
            with self.assertRaises(ValueError):
                select(self.item, store(self.app), set(), {})

    def test_wrong_price_contents_or_edition_never_sampled(self):
        args = select(self.item, store(self.app), set(), {})
        for changes in (dict(name="Rayman Legends Retold Deluxe Edition"), dict(apps=[{"id": 1}]),
                        dict(apps=[{"id": 4084710}, {"id": 888}]), dict(price=dict(self.pkg["price"], final=5)),
                        dict(price=dict(self.pkg["price"], currency="EUR"))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verify(*args, package(dict(self.pkg, **changes)))
        self.app["price_overview"]["initial"] = 9999
        self.assertEqual(self.collect()["status"], "failed")
        self.assertEqual(c.load_catalog(self.path), [self.item])
