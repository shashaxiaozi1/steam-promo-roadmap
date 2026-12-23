# Steam US package review · 2026-12-23

The 36 rows in [audit.csv](audit.csv) identify the corrected AppID intervals. Each sub_<id>.csv is the original US SteamDB package export for the corresponding tracked purchase option. The audit records its SHA-256. All event timestamps are UTC. Interval ends are exclusive.

## Evidence and scope

For each previously inconsistent store observation, look up the latest package observation at or before its timestamp, inside the export's time range. Compare Initial price and Final price to the same US package's Steam list price and payable price, and verify the discount. A duplicate blank endpoint is not a free offer.

The original 347 differences all resolve at regular price. Of 36 intervals, 33 had a spurious discount, two had a one-cent price difference already classified as regular, and one had a permanent price reduction. For AppID 1490890 the list price fell from USD 59.99 to USD 39.99.

The existing AppID timestamps define the interval boundaries. The package and Steam samples establish the corrected prices. The recorded package change time is separate because the two charts can update at different times. This does not claim second-level agreement between feeds. No unrelated period is repriced. In particular, later sale starts logged by Steam remain intact when the package export registered a discount later.

## Rebuild and checks

The original AppID files, their checksums and store snapshots are unchanged. The affected publishers' reviewed_periods.json files record 35 source-price overrides and one new regular-price period. The corresponding review.csv manifests contain the revised historical counts. Run python3 capcom-price-tracker/rebuild_reports.py from the repository root to regenerate the reports.

Across all originally overlapping intervals for these 36 titles, all 1,030 comparable observations now agree on list price, final price, discount and sale status. The correction removes 271 discounted title-days in JST across the catalog (144 SEGA, 99 BANDAI NAMCO, 28 KOEI TECMO). A day with other verified discount evidence stays discounted. Unobserved periods remain unknown.
