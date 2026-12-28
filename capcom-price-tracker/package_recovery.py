"""Verify a replacement for a broken, pinned Steam US purchase option."""

from availability import store_entry
from discovery import name_key, paid_options
from publisher_config import PUBLISHER_CONFIG


def checkable_failure(item, response):
    """Called after a price failed validation. A transport failure is not a delisting."""
    if response.get('error') or response.get('rate_limited'):
        return False
    entry = store_entry(response, int(item['package_id']))
    if entry.get('success') is False:
        return True
    data = entry.get('data')
    if entry.get('success') is not True or not isinstance(data, dict):
        return False
    price, apps = data.get('price'), data.get('apps')
    if price is None or (isinstance(price, dict) and price.get('initial') in (None, 0)):
        return True
    return (isinstance(apps, list) and all(isinstance(x, dict) for x in apps)
            and int(item['appid']) not in {x.get('id') for x in apps})


def _labels(item, app, options):
    title = name_key(item['game_name'])
    store_title = name_key(app['name'])
    edition = item['tracked_edition']
    key = name_key(edition)
    if key in {'base', 'standard', 'standardedition'} and store_title == title:
        labels = {title, title + 'standard', title + 'standardedition'}
        # Preorder and early-purchase bonuses may change at launch. Extra AppIDs
        # must also be related DLC (checked against the app's own metadata).
        labels |= {x + suffix for x in labels for suffix in
                   ('withprepurchasebonus', 'withearlypurchasebonus', 'prepurchase', 'preorder')}
        return labels, edition
    if (key == 'base' and store_title == title + 'legacyedition' and len(options) == 1
            and len(app['packages']) == 1):
        return {store_title}, 'Legacy Edition'
    # For an already curated edition, require exactly that edition, never
    # substitute the cheapest remaining pack or a different game's collection.
    label = key if key.startswith(title) else title + key
    if key not in {'base', 'standard', 'standardedition'} and store_title in {title, label}:
        return {label}, edition
    raise ValueError('title_or_edition_changed')


def select(item, app_response, reserved, decision):
    appid, old = int(item['appid']), int(item['package_id'])
    entry = store_entry(app_response, appid)
    if entry.get('success') is not True or app_response.get('error') or app_response.get('rate_limited'):
        raise ValueError('US_store_unavailable')
    app = entry['data']
    if (type(app.get('steam_appid')) is not int or app['steam_appid'] != appid
            or app.get('type') != 'game' or app.get('is_free') is not False
            or not isinstance(app.get('name'), str) or not app['name'].strip()):
        raise ValueError('paid_game_identity_not_verified')
    publishers = app.get('publishers')
    aliases = {name_key(x) for x in PUBLISHER_CONFIG[item['publisher']][0]}
    if not isinstance(publishers, list) or not any(name_key(p) in aliases for p in publishers):
        raise ValueError('publisher_not_verified')

    packages = app.get('packages')
    if not isinstance(packages, list) or not packages or not all(type(i) is int and i > 0 for i in packages):
        raise ValueError('no_verified_US_package_list')
    listed = {s['packageid'] for group in app['package_groups'] for s in group['subs']}
    if old in packages or old in listed:
        raise ValueError('old_package_still_offered')
    options = paid_options(app)
    labels, edition = _labels(item, app, options)
    matches = [pid for pid, (label, _) in options.items() if name_key(label) in labels]
    decision['matching_package_ids'] = sorted(matches)
    if len(matches) != 1 or matches[0] not in packages:
        raise ValueError('no_unique_matching_offer')
    pid = matches[0]
    if pid in reserved:
        raise ValueError('package_already_tracked')
    selected = dict(item, package_id=str(pid), tracked_edition=edition)
    return selected, app, options[pid], labels


def verify(selected, app, offer, labels, response):
    """Require agreement between the priced package, the store option and USD overview."""
    pid, aid = int(selected['package_id']), int(selected['appid'])
    entry = store_entry(response, pid)
    if (response.get('error') or response.get('rate_limited') or entry.get('success') is not True
            or response.get('package_id') != pid):
        raise ValueError('replacement_unavailable')
    pkg = entry['data']
    if name_key(pkg['name']) not in labels:
        raise ValueError('package_edition_mismatch')
    ids = {x['id'] for x in pkg['apps']}
    related = {i for i in (app.get('dlc') or []) if type(i) is int}
    if (any(type(i) is not int or i <= 0 for i in ids) or aid not in ids
            or not (ids - {aid}) <= related):
        raise ValueError('unrelated_or_unverified_apps')
    price, overview = pkg['price'], app['price_overview']
    if (price.get('currency') != 'USD' or price['initial'] <= 0 or price['final'] != offer[1]
            or any(type(overview.get(k)) is not int for k in ('initial', 'final', 'discount_percent'))
            or any(overview.get(k) != price[k] for k in ('currency', 'initial', 'final', 'discount_percent'))):
        raise ValueError('store_and_package_prices_differ')
