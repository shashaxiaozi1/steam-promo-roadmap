"""Apply reviewed JST day decisions only to specific, recorded collection gaps."""

from datetime import date, timedelta
import json

AUDIT_FIELDS = [
    'date_jst', 'publisher', 'appid', 'game_name', 'tracked_edition', 'source_type',
    'basis', 'failed_package', 'list_price_usd', 'sale_price_usd', 'discount_percent',
    'is_on_sale_any', 'sample_count', 'sources',
]


def _decisions(path):
    days = {}
    if not path.exists():
        return days
    for plan in json.loads(path.read_text(encoding='utf-8')):
        start, end = (date.fromisoformat(plan[key]) for key in ('start_jst', 'end_jst'))
        initial, final, discount = (plan[key] for key in
                                    ('usd_list_cents', 'usd_final_cents', 'discount_percent'))
        if (end < start or not plan['evidence'].strip() or not plan['sources']
                or not all(type(x) is int for x in (initial, final, discount))
                or not 0 < final <= initial or not 0 <= discount <= 100
                or (discount == 0) != (final == initial)
                or abs(final * 100 - initial * (100 - discount)) > 100):
            raise ValueError(f"Invalid reviewed price or interval for {plan['appid']}")
        for offset in range((end - start).days + 1):
            key = (start + timedelta(days=offset)).isoformat(), plan['publisher'], str(plan['appid'])
            if key in days:
                raise ValueError(f'Duplicate reviewed gap: {key}')
            days[key] = plan
    return days


def resolve(output, raw_coverage):
    """A real sample wins. No decision creates eligibility or changes a denominator."""
    decisions = _decisions(output / 'history' / 'reviewed_gaps.json')
    games, audit, coverage = [], [], []
    for record in raw_coverage:
        missing = list(filter(None, record['missing_appids'].split(';')))
        remaining = []
        for aid in missing:
            key = record['date_jst'], record['publisher'], aid
            plan = decisions.get(key)
            if not plan:
                remaining.append(aid)
                continue
            common = dict(date_jst=key[0], publisher=key[1], appid=aid, game_name=plan['game_name'],
                          tracked_edition=plan['tracked_edition'], sample_count=0,
                          is_on_sale_any=int(plan['discount_percent'] > 0))
            price = f"{plan['usd_final_cents'] / 100:.2f}"
            # Keep the day-level decision separate from snapshot and interval evidence.
            games.append(dict(**common, reviewed_gap=True, package_id='', first_observed_utc='',
                              last_observed_utc='', max_discount_percent=plan['discount_percent'],
                              lowest_sale_price_usd=price))
            audit.append(dict(**common, source_type='historical_reconstruction', basis=plan['basis'],
                              failed_package=plan['failed_package'], discount_percent=plan['discount_percent'],
                              list_price_usd=f"{plan['usd_list_cents'] / 100:.2f}", sale_price_usd=price,
                              sources=' '.join(plan['sources'])))
        if len(remaining) < len(missing):
            record = dict(record, observed_games=record['expected_games'] - len(remaining),
                          missing_games=len(remaining), missing_appids=';'.join(remaining),
                          is_complete=int(not remaining), status='incomplete' if remaining else 'complete')
        coverage.append(record)
    return games, coverage, audit
