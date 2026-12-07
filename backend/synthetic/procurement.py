from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from .contracts import contractual_price, reference
from .records import Records, money


def settle(records: Records, invoice, paid_on, amount):
    payment = records.add("payment", vendor_id=invoice["vendor_id"], paid_on=paid_on, amount=money(amount))
    allocation = records.add("allocation", payment_id=payment["id"], invoice_id=invoice["id"],
                             amount=payment["amount"])
    return payment, allocation


def bill(records: Records, vendor_id, day, start, end, quantity, price,
         purchase_line=None, ref=None, description="Merchandise supply"):
    invoice = records.add(
        "invoice", vendor_id=vendor_id, issued_on=day, start_date=start, end_date=end,
        reference=ref or reference(records, "IN"), description=description, total=money(quantity * price),
    )
    line = records.add(
        "invoice_line", invoice_id=invoice["id"], purchase_line_id=purchase_line,
        quantity=quantity, unit_price=money(price),
    )
    return invoice, line


def credit(records: Records, invoice, day, amount):
    adjustment = records.add("adjustment", invoice_id=invoice["id"], posted_on=day,
                             amount=-money(amount), reason="Supplier credit")
    invoice["total"] += adjustment["amount"]
    return adjustment


def purchase(records: Records, product, term, day, quantity,
             invoice_price: Decimal | None = None, authorized=None):
    vendor_id = product["vendor_id"]
    order = records.add("purchase_order", vendor_id=vendor_id, ordered_on=day,
                        reference=reference(records, "PO"))
    expected = authorized["unit_price"] if authorized else contractual_price(term, quantity)
    line = records.add(
        "purchase_line", purchase_order_id=order["id"], term_id=term["id"],
        exception_id=authorized["id"] if authorized else None, quantity=quantity, unit_price=expected,
    )
    invoice, invoice_line = bill(
        records, vendor_id, day + timedelta(days=1), day, day + timedelta(days=1), quantity,
        invoice_price if invoice_price is not None else expected, line["id"],
    )
    return order, line, invoice, invoice_line


def generate_procurement(records: Records, config, terms) -> None:
    totals = defaultdict(int)
    for sale in records.rows["sale"]:
        day = sale["sold_on"]
        period = ((day.year - config.start.year) * 12 + day.month - config.start.month) // 12
        totals[(sale["product_id"], period)] += sale["quantity"]
    rng = records.rng
    for product in records.rows["product"]:
        for index, term in enumerate(terms[product["id"]]):
            day = term["start_date"]
            quantity = max(200, totals[(product["id"], index)] * 109 // 100)
            _, _, invoice, _ = purchase(records, product, term, day, quantity)
            if rng.randrange(100) < 6:
                credit(records, invoice, day + timedelta(days=3), invoice["total"] * 2 / 100)
            if rng.randrange(100) < 95:
                settle(records, invoice, day + timedelta(days=12), invoice["total"])
