from datetime import timedelta

from .records import Records, money


def generate_returns_and_fulfillment(records: Records, config, specs) -> None:
    for sale, return_share, delivery_rate in specs:
        if delivery_rate:
            cost = money(sale["quantity"] * delivery_rate)
            records.add("fulfillment", sale_id=sale["id"], service_level="standard",
                        cost=cost, approved_cost=cost)
        if return_share and sale["sold_on"] + timedelta(days=5) < config.end:
            quantity = max(1, sale["quantity"] * return_share // 100)
            records.add(
                "refund", sale_id=sale["id"], returned_on=sale["sold_on"] + timedelta(days=5),
                quantity=quantity,
                amount=money((sale["gross"] - sale["discount"]) * quantity / sale["quantity"]),
                recovered_cogs=money(sale["recognized_cogs"] * quantity / sale["quantity"]),
            )
