from datetime import timedelta

from .config import add_months
from .contracts import reference
from .procurement import bill, settle
from .records import Records, money

SERVICES = ("Waste collection", "Equipment rental", "Store maintenance", "Network service", "Security monitoring")


def service_invoice(records, vendor, store, category, start, end, amount, service, ref=None):
    invoice, _ = bill(
        records, vendor["id"], start, start, end, 1, amount,
        ref=ref, description=category["name"],
    )
    expense = records.add(
        "expense", expense_category_id=category["id"], vendor_id=vendor["id"], store_id=store["id"],
        invoice_id=invoice["id"], start_date=start, end_date=end, service_reference=service,
        amount=money(amount),
    )
    return invoice, expense


def generate_expenses(records: Records, config) -> None:
    for name in SERVICES:
        records.add("expense_category", name=name)
    rng = records.rng
    vendors, categories = records.rows["vendor"], records.rows["expense_category"]
    for store in records.rows["store"]:
        vendor, category = rng.choice(vendors), rng.choice(categories)
        amount = money(rng.randint(180, 1100))
        service = reference(records, "SV")
        for month in range(0, config.months, 3):
            start = add_months(config.start, month)
            end = add_months(config.start, min(config.months, month + 3))
            invoice, _ = service_invoice(records, vendor, store, category, start, end, amount, service)
            if rng.randrange(100) < 97:
                settle(records, invoice, start + timedelta(days=15), amount)
