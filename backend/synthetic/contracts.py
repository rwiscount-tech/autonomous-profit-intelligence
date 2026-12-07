from collections import defaultdict

from .config import Config, add_months
from .records import Records, money


def generate_contracts(records: Records, config: Config) -> dict:
    contracts = {}
    for vendor in records.rows["vendor"]:
        contracts[vendor["id"]] = records.add(
            "contract", vendor_id=vendor["id"], start_date=config.start,
            end_date=config.end, reference=reference(records, "AG"),
        )
    terms = defaultdict(list)
    for product in records.rows["product"]:
        price = product["unit_cost"]
        for month in range(0, config.months, 12):
            if month:
                price = money(price * records.rng.randint(99, 108) / 100)
            term = records.add(
                "term", contract_id=contracts[product["vendor_id"]]["id"], product_id=product["id"],
                start_date=add_months(config.start, month),
                end_date=add_months(config.start, min(month + 12, config.months)),
                unit_price=price, volume_threshold=200, volume_price=money(price * 96 / 100),
            )
            terms[product["id"]].append(term)
    return terms


def reference(records: Records, prefix: str) -> str:
    return f"{prefix}-{records.rng.randrange(36**10):010X}"


def contractual_price(term: dict, quantity: int):
    return term["volume_price"] if quantity >= term["volume_threshold"] else term["unit_price"]
