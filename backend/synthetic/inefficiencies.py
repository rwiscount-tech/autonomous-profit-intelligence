from datetime import timedelta
from decimal import Decimal

from .config import add_months
from .contracts import contractual_price, reference
from .expenses import service_invoice
from .manifest import case
from .procurement import credit, purchase, settle
from .promotions import schedule
from .records import money

EXPENSE_PATTERNS = (
    "duplicate_invoice", "duplicate_payment", "similar_reference", "recurring_expense",
    "overlapping_service",
)
PROCUREMENT_PATTERNS = (
    "unit_price", "price_change", "amendment", "volume_tier", "repeated_charge",
)
MARGIN_PATTERNS = (
    "promotion_discount", "discount_stacking", "fulfillment_cost", "product_margin", "promotion_margin",
)


def expense_case(records, config, index, genuine):
    subtype = EXPENSE_PATTERNS[index % len(EXPENSE_PATTERNS)]
    rng = records.rng
    start = add_months(config.start, rng.randrange(config.months - 1))
    end = add_months(start, 1)
    amount = money(rng.randint(260, 3700))
    vendor = rng.choice(records.rows["vendor"])
    store = rng.choice(records.rows["store"])
    category = rng.choice(records.rows["expense_category"])
    service = reference(records, "SV")
    ref = reference(records, "IN")
    first, first_cost = service_invoice(records, vendor, store, category, start, end, amount, service, ref)
    affected = {"invoice": [first], "expense": [first_cost], "payment": [], "allocation": []}
    exposure = amount if genuine else Decimal(0)
    impacts = {}
    first_paid = amount if genuine or subtype != "duplicate_payment" else money(amount / 2)
    first_payment, first_allocation = settle(records, first, start + timedelta(days=6), first_paid)
    affected["payment"].append(first_payment)
    affected["allocation"].append(first_allocation)
    if subtype == "duplicate_payment":
        second_payment, second_allocation = settle(
            records, first, start + timedelta(days=12), amount if genuine else amount - first_paid,
        )
        affected["payment"].append(second_payment)
        affected["allocation"].append(second_allocation)
        if genuine:
            impacts["realized_cash_overpayment"] = exposure
        reason = "Cash exceeded one payable" if genuine else "Two installments settle one payable"
    else:
        later = start
        second_end = end
        second_service = service
        if not genuine:
            if subtype in {"duplicate_invoice", "recurring_expense"}:
                later, second_end = end, add_months(end, 1)
            else:
                second_service = reference(records, "SV")
        elif subtype == "overlapping_service":
            later = start + timedelta(days=7)
        second_ref = ref + "A" if subtype == "similar_reference" else (
            ref if subtype == "duplicate_invoice" else reference(records, "IN")
        )
        second, second_cost = service_invoice(
            records, vendor, store, category, later, second_end, amount, second_service, second_ref,
        )
        affected["invoice"].append(second)
        affected["expense"].append(second_cost)
        if genuine:
            if subtype == "overlapping_service":
                exposure = money(amount * (end - later).days / (second_end - later).days)
            if subtype == "recurring_expense":
                applied = credit(records, second, later + timedelta(days=2), money(amount / 5))
                affected["adjustment"] = [applied]
                exposure -= -applied["amount"]
            impacts["unpaid_invoiced_exposure"] = exposure
        else:
            second_payment, second_allocation = settle(records, second, later + timedelta(days=8), amount)
            affected["payment"].append(second_payment)
            affected["allocation"].append(second_allocation)
        reason = ("Same authorized service scope billed for overlapping days" if genuine
                  else "Separate service scope or non-overlapping billing period")
        end = max(end, second_end)
    return case(
        "expense", subtype, genuine, affected, start, end, reason,
        ["Vendor, store, service reference and billing-period agreement",
         "Net invoice balance, credits and payment allocations"],
        impacts, ["Overlap uses billed days at uniform daily value", "Cash uses allocations as recorded"],
    )


def procurement_case(records, config, terms, index, genuine):
    subtype = PROCUREMENT_PATTERNS[index % len(PROCUREMENT_PATTERNS)]
    candidate_products = records.rows["product"]
    if subtype in {"amendment", "price_change"} and config.months > 12:
        candidate_products = [
            product for product in candidate_products
            if terms[product["id"]][-1]["unit_price"] > terms[product["id"]][-2]["unit_price"]
        ] or candidate_products
    product = records.rng.choice(candidate_products)
    history = terms[product["id"]]
    term = history[-1] if subtype in {"amendment", "price_change"} else records.rng.choice(history)
    day = term["start_date"] + timedelta(days=records.rng.randrange((term["end_date"] - term["start_date"]).days - 16))
    affected = {"term": [term], "purchase_order": [], "purchase_line": [], "invoice": [], "invoice_line": []}
    if term is history[-1] and len(history) > 1 and subtype in {"amendment", "price_change"}:
        affected["term"].insert(0, history[-2])
    paid_excess = unpaid_excess = Decimal(0)
    for item in range(2 if subtype == "repeated_charge" else 1):
        order_day = day + timedelta(days=item * 2)
        quantity = (term["volume_threshold"] if genuine else term["volume_threshold"] - 1) \
            if subtype == "volume_tier" else records.rng.randint(55, 270)
        expected = contractual_price(term, quantity)
        surcharge = money(term["unit_price"] * Decimal("0.08"))
        authorized = None
        if not genuine and subtype in {"unit_price", "repeated_charge"}:
            authorized = records.add(
                "authorized_exception", term_id=term["id"], start_date=order_day,
                end_date=order_day + timedelta(days=12), unit_price=expected + surcharge,
                approval_reference=reference(records, "AP"),
            )
            affected.setdefault("authorized_exception", []).append(authorized)
        price = term["unit_price"] if genuine and subtype == "volume_tier" else (
            expected + surcharge if genuine or authorized else expected
        )
        order, po_line, invoice, invoice_line = purchase(
            records, product, term, order_day, quantity, price, authorized,
        )
        affected["purchase_order"].append(order)
        affected["purchase_line"].append(po_line)
        affected["invoice"].append(invoice)
        affected["invoice_line"].append(invoice_line)
        excess = (price - po_line["unit_price"]) * quantity
        if genuine and subtype == "repeated_charge":
            applied = credit(records, invoice, order_day + timedelta(days=3), money(excess / 4))
            affected.setdefault("adjustment", []).append(applied)
            excess += applied["amount"]
        if not genuine or index % 2 == 1:
            payment, allocation = settle(records, invoice, order_day + timedelta(days=9), invoice["total"])
            affected.setdefault("payment", []).append(payment)
            affected.setdefault("allocation", []).append(allocation)
            paid_excess += excess
        else:
            unpaid_excess += excess
    impacts = {key: value for key, value in (
        ("realized_cash_overpayment", paid_excess), ("unpaid_invoiced_exposure", unpaid_excess)
    ) if value}
    return case(
        "procurement", subtype, genuine, affected, day, day + timedelta(days=14),
        "Billed unit rate exceeded effective authorized price or tier" if genuine
        else "Billed rate matches the effective term, tier or approved exception",
        ["Order date, product and vendor", "Effective contract and price tier or exception",
         "Invoice rate, credits and allocations"],
        impacts, ["Tier applies per order line", "Credits reduce invoiced excess before cash attribution"],
    )


def margin_case(records, config, terms, seen, index, genuine):
    subtype = MARGIN_PATTERNS[index % len(MARGIN_PATTERNS)]
    rng = records.rng
    start = config.start + timedelta(days=rng.randrange((config.end - config.start).days - 14))
    end = start + timedelta(days=12)
    product = rng.choice(records.rows["product"])
    store = rng.choice(records.rows["store"])
    fulfillment_case = subtype in {"fulfillment_cost", "product_margin"}
    standard = money(product["list_price"] * 18 / 100)
    applied = standard
    if subtype == "promotion_margin":
        applied = money(product["list_price"] * 82 / 100)
    elif not fulfillment_case:
        applied = money(product["list_price"] * 34 / 100)
    authorized = standard if genuine else applied
    stacking = subtype == "discount_stacking" and not genuine
    promo = None if fulfillment_case else schedule(records, product, start, end, authorized, stacking)
    affected = {"sale": [], "term": []}
    if promo:
        affected["promotion"] = [promo]
    impact = Decimal(0)
    for offset in (1, 3, 6):
        day = start + timedelta(days=offset)
        key = (store["id"], product["id"], day, "online")
        while key in seen:
            store = rng.choice(records.rows["store"])
            key = (store["id"], product["id"], day, "online")
        seen.add(key)
        period = ((day.year - config.start.year) * 12 + day.month - config.start.month) // 12
        term = terms[product["id"]][period]
        if term not in affected["term"]:
            affected["term"].append(term)
        quantity = rng.randint(28, 120)
        sale = records.add(
            "sale", store_id=store["id"], product_id=product["id"], sold_on=day, channel="online",
            promotion_id=promo["id"] if promo else None, quantity=quantity,
            gross=money(product["list_price"] * quantity),
            discount=money(quantity * applied) if promo else money(0),
            stacked_discount=money(quantity * (applied - standard)) if subtype == "discount_stacking" else money(0),
            recognized_cogs=money(quantity * term["volume_price"]),
        )
        charge = money(quantity * (9 if fulfillment_case else 3))
        approved = money(quantity * 3) if genuine and fulfillment_case else charge
        service_level = "expedited" if fulfillment_case and index % 2 == 0 else "standard"
        delivery = records.add("fulfillment", sale_id=sale["id"], service_level=service_level,
                               cost=charge, approved_cost=approved)
        affected["sale"].append(sale)
        affected.setdefault("fulfillment", []).append(delivery)
        impact += charge - approved if fulfillment_case else sale["discount"] - authorized * quantity
    return case(
        "margin", subtype, genuine, affected, start, end,
        ("Recognized contribution reduced by a charge above the approved fulfillment cost"
         if fulfillment_case and genuine else
         "Recognized discount exceeded the promotion authorization" if genuine else
         "Realized charge or discount was within recorded approval"),
        ["Booked sales units and amounts", "Promotion authorization or approved fulfillment amount",
         "Recognized cost and booked contribution bridge"],
        {"booked_contribution_policy_variance": impact} if genuine else {},
        ["Holds observed units fixed and measures the booked policy variance",
         "No incremental demand or causal lift estimate"],
    )
