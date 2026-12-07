from datetime import timedelta

from .records import Records, money
from .contracts import reference


def schedule(records: Records, product: dict, start, end, discount, stacking=False) -> dict:
    return records.add(
        "promotion", product_id=product["id"], start_date=start, end_date=end,
        authorized_unit_discount=money(discount), stacking_allowed=stacking,
        approval_reference=reference(records, "AP"),
    )


def generate_promotions(records: Records, config) -> dict:
    promotions = {}
    for product in records.rows["product"][::8]:
        start = config.start + timedelta(days=records.rng.randrange((config.end - config.start).days - 14))
        promotions[product["id"]] = schedule(
            records, product, start, start + timedelta(days=14), product["list_price"] * 15 / 100,
        )
    return promotions
