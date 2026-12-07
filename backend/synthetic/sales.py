from datetime import timedelta
from decimal import Decimal

from .config import PROFILES, add_months
from .records import Records, money

SEASON = (76, 80, 95, 99, 104, 104, 99, 108, 95, 105, 139, 162)


def generate_sales(records: Records, config, terms, promotions):
    rng = records.rng
    stores, products = records.rows["store"], records.rows["product"]
    weights = [rng.randint(50, 160) for store in stores]
    population = PROFILES[config.profile][3] * config.months // 24
    target = PROFILES[config.profile][5] * min(config.months, 12) // 12
    latest = add_months(config.end, -min(config.months, 12))
    span = (config.end - config.start).days
    seen = set()
    specs = []
    expected_latest = Decimal(0)
    while len(specs) < population:
        offset = rng.randrange(span)
        day = config.start + timedelta(days=offset)
        season = SEASON[day.month - 1]
        holiday = 25 if (day.month, day.day) in {(11, 25), (11, 26), (12, 23), (12, 24)} else 0
        if rng.randrange(185) >= season + holiday:
            continue
        store_index = rng.randrange(len(stores))
        store = stores[store_index]
        hot_count = max(1, len(products) // 5)
        if rng.randrange(100) < 45:
            position = (hot_count * (day.month - 1) // 3 + rng.randrange(hot_count)) % len(products)
        else:
            position = rng.randrange(len(products))
        product = products[position]
        channel = "online" if rng.randrange(100) < 25 else "retail"
        key = (store["id"], product["id"], day, channel)
        if key in seen:
            continue
        seen.add(key)
        units = max(2, rng.randint(4, 40) * weights[store_index] * season // 10000)
        promotion = promotions.get(product["id"])
        if promotion and not promotion["start_date"] <= day < promotion["end_date"]:
            promotion = None
        discount = promotion["authorized_unit_discount"] if promotion else Decimal(0)
        return_share = rng.randint(5, 24) if rng.randrange(100) < 9 else 0
        delivery = money(rng.randint(85, 475)) / 100 if channel == "online" else Decimal(0)
        period = ((day.year - config.start.year) * 12 + day.month - config.start.month) // 12
        term = terms[product["id"]][period]
        specs.append((key, product, promotion, units, discount, term, return_share, delivery))
        if day >= latest:
            expected_latest += (product["list_price"] - discount) * units
        if return_share and latest <= day + timedelta(days=5) < config.end:
            expected_latest -= (product["list_price"] - discount) * units * return_share / 100
    multiplier = Decimal(target) / expected_latest
    results = []
    for key, product, promotion, units, discount, term, return_share, delivery in specs:
        units = max(1, int(Decimal(units) * multiplier + Decimal("0.5")))
        store, product_id, day, channel = key
        sale = records.add(
            "sale", store_id=store, product_id=product_id, sold_on=day, channel=channel,
            promotion_id=promotion["id"] if promotion else None, quantity=units,
            gross=money(product["list_price"] * units), discount=money(discount * units), stacked_discount=money(0),
            recognized_cogs=money(term["volume_price"] * units),
        )
        results.append((sale, return_share, delivery))
    return results, seen
