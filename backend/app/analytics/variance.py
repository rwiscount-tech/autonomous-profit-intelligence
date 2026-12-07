from decimal import Decimal

from .contracts import Category, ComparisonRequest, Contribution, Model, Signal
from .data import select_rows
from .finance import ZERO, money, relative_pct
from .margin import contribution

DIMENSIONS = {
    "enterprise": "'enterprise'::text",
    "product": "s.product_id::text",
    "category": "p.category_id::text",
    "store": "s.store_id::text",
    "region": "st.region",
    "promotion": "coalesce(s.promotion_id::text,'unpromoted')",
}

COLUMN_KEYS = ("units", "gross", "discount", "refunds", "cogs", "returned", "fulfillment")
SALE_FILTERS = """
    (cardinality(CAST(:vendors AS uuid[]))=0 OR p.vendor_id=ANY(:vendors))
    AND (cardinality(CAST(:products AS uuid[]))=0 OR s.product_id=ANY(:products))
    AND (cardinality(CAST(:stores AS uuid[]))=0 OR s.store_id=ANY(:stores))
"""


class Bridge(Model):
    previous: Decimal
    current: Decimal
    change: Decimal
    components: dict[str, Decimal]


class Comparison(Model):
    periods: ComparisonRequest
    previous_contribution: Contribution
    current_contribution: Contribution
    margin_bridge: Bridge
    procurement_bridge: Bridge | None
    groups: dict[str, dict[str, Contribution]]
    truncated_groups: bool
    variance_signals: tuple[Signal, ...]
    limitations: tuple[str, ...]


def cohort_rows(connection, parameters, dimension):
    key = DIMENSIONS[dimension]
    join = "JOIN enterprise.product p ON p.id=s.product_id JOIN enterprise.store st ON st.id=s.store_id"
    period = "VALUES ('previous', CAST(:previous_start AS date), CAST(:previous_end AS date)), ('current', CAST(:current_start AS date), CAST(:current_end AS date))"
    return select_rows(connection, f"""
        WITH periods(label,start_on,end_on) AS ({period}), aggregate AS (
            SELECT label, {key} AS key, sum(s.quantity) AS units, sum(s.gross) AS gross,
                   sum(s.discount) AS discount, 0 AS refunds, sum(s.recognized_cogs) AS cogs,
                   0 AS returned, sum(coalesce(f.cost,0)) AS fulfillment
            FROM periods JOIN enterprise.sale s ON s.sold_on>=start_on AND s.sold_on<end_on
            {join} LEFT JOIN enterprise.fulfillment f ON f.sale_id=s.id
            WHERE {SALE_FILTERS} GROUP BY label,{key}
            UNION ALL
            SELECT label, {key} AS key, 0,0,0,sum(r.amount),0,sum(r.recovered_cogs),0
            FROM periods JOIN enterprise.refund r ON r.returned_on>=start_on AND r.returned_on<end_on
            JOIN enterprise.sale s ON s.id=r.sale_id {join}
            WHERE {SALE_FILTERS} GROUP BY label,{key}
        )
        SELECT label,key,{','.join(f'sum({column}) AS {column}' for column in COLUMN_KEYS)}
        FROM aggregate GROUP BY label,key ORDER BY label,key
    """, parameters)


def price_rows(connection, parameters):
    return select_rows(connection, """
        WITH periods(label, start_on, end_on) AS (
          VALUES ('previous', CAST(:previous_start AS date), CAST(:previous_end AS date)),
                 ('current', CAST(:current_start AS date), CAST(:current_end AS date))
        ), documents AS MATERIALIZED (
          SELECT label, i.id AS invoice_id, l.id AS line_id, po.vendor_id, t.product_id, l.quantity,
                 l.quantity*l.unit_price AS billed, l.quantity*pl.unit_price AS authorized
          FROM periods JOIN enterprise.invoice i ON i.issued_on>=start_on AND i.issued_on<end_on
          JOIN enterprise.invoice_line l ON l.invoice_id=i.id
          JOIN enterprise.purchase_line pl ON pl.id=l.purchase_line_id
          JOIN enterprise.purchase_order po ON po.id=pl.purchase_order_id
          JOIN enterprise.term t ON t.id=pl.term_id
        ), selected AS (
          SELECT * FROM documents
          WHERE (cardinality(CAST(:vendors AS uuid[]))=0 OR vendor_id=ANY(:vendors))
            AND (cardinality(CAST(:products AS uuid[]))=0 OR product_id=ANY(:products))
        ), credits AS (
          SELECT s.label,s.invoice_id FROM selected s GROUP BY s.label,s.invoice_id
          HAVING count(*)=(SELECT count(*) FROM enterprise.invoice_line l WHERE l.invoice_id=s.invoice_id)
        )
        SELECT label,product_id::text AS key,sum(quantity) AS units,sum(billed) AS billed,
               sum(authorized) AS authorized,0 AS credits FROM selected GROUP BY label,product_id
        UNION ALL
        SELECT p.label,'credits',0,0,0,-coalesce(sum(a.amount),0)
        FROM periods p LEFT JOIN credits c ON c.label=p.label
        LEFT JOIN enterprise.adjustment a ON a.invoice_id=c.invoice_id AND a.posted_on<p.end_on
        GROUP BY p.label
    """, parameters)


def group_rows(rows):
    groups = {"previous": {}, "current": {}}
    for row in rows:
        groups[row["label"]][row["key"]] = row
    return groups["previous"], groups["current"]


def total(cohorts, key):
    return sum((value[key] for value in cohorts.values()), ZERO)


def summarize(cohorts):
    return contribution(*(total(cohorts, key) for key in COLUMN_KEYS))


def changes(previous, current, measure):
    comparable = sorted(key for key in previous.keys() & current.keys()
                        if previous[key]["units"] > 0 and current[key]["units"] > 0)
    past_units = sum((previous[key]["units"] for key in comparable), ZERO)
    now_units = sum((current[key]["units"] for key in comparable), ZERO)
    baseline = sum((measure(previous[key]) for key in comparable), ZERO)
    at_current_mix = sum((measure(previous[key]) * current[key]["units"] / previous[key]["units"]
                          for key in comparable), ZERO)
    base_average = baseline / past_units if past_units else ZERO
    return comparable, {
        "volume": (now_units - past_units) * base_average,
        "mix": at_current_mix - now_units * base_average,
        "new_or_unmatched": sum((measure(current[key]) for key in current.keys() - set(comparable)), ZERO),
        "discontinued_or_unmatched": -sum((measure(previous[key]) for key in previous.keys() - set(comparable)), ZERO),
    }


def attributed_rate_effect(previous, current, keys, field):
    return sum((current[key][field] - previous[key][field] * current[key]["units"] / previous[key]["units"]
                for key in keys), ZERO)


def bridge(previous_value, current_value, components):
    items = {key: money(value) for key, value in components.items()}
    return Bridge(previous=money(previous_value), current=money(current_value), change=money(current_value - previous_value),
                  components={**items, "residual": money(current_value - previous_value - sum(items.values(), ZERO))})


def margin_bridge(previous, current):
    def direct(row):
        return row["gross"] - row["discount"] - row["cogs"] - row["fulfillment"]

    comparable, components = changes(previous, current, direct)
    for name, field, sign in (
        ("selling_prices", "gross", 1), ("discounts", "discount", -1),
        ("gross_cogs", "cogs", -1), ("variable_fulfillment", "fulfillment", -1),
    ):
        components[name] = sign * attributed_rate_effect(previous, current, comparable, field)
    components["refunds"] = total(previous, "refunds") - total(current, "refunds")
    components["returned_inventory_recovery"] = total(current, "returned") - total(previous, "returned")
    return bridge(summarize(previous).contribution_profit, summarize(current).contribution_profit, components)


def procurement_bridge(previous, current):
    comparable, components = changes(previous, current, lambda row: row["billed"])
    authorized = attributed_rate_effect(previous, current, comparable, "authorized")
    components["authorized_rate_change"] = authorized
    components["unexplained_billed_rate_change"] = attributed_rate_effect(previous, current, comparable, "billed") - authorized
    components["credits"] = total(previous, "credits") - total(current, "credits")
    return bridge(total(previous, "billed") - total(previous, "credits"),
                  total(current, "billed") - total(current, "credits"), components)


def compare(connection, request):
    previous, current = request.previous, request.current
    parameters = {
        "previous_start": previous.start, "previous_end": previous.end,
        "current_start": current.start, "current_end": current.end,
        "vendors": list(request.entities.vendors), "products": list(request.entities.products),
        "stores": list(request.entities.stores),
    }
    old, new = group_rows(cohort_rows(connection, parameters, "product"))
    if request.dimension == "product":
        first, second = old, new
    else:
        first, second = group_rows(cohort_rows(connection, parameters, request.dimension))
    keys = sorted(first.keys() | second.keys(), key=lambda key: (
        -max(first.get(key, {}).get("gross", ZERO), second.get(key, {}).get("gross", ZERO)), key,
    ))
    groups = {key: {"previous": summarize({key: first[key]} if key in first else {}),
                    "current": summarize({key: second[key]} if key in second else {})}
              for key in keys[:request.group_limit]}
    procurement = None
    limits = ["Periods are user-selected. Choose comparable seasonal windows before interpreting variances.",
              "Procurement covers recorded merchandise invoices and booked order rates. It is not enterprise-wide spend.",
              "Invoice credits enter procurement when every invoice line is in scope, through each period's cutoff."]
    if request.entities.stores:
        limits.append("Purchase order lines have no store attribution. The procurement bridge is omitted for store-filtered requests.")
    else:
        procurement = procurement_bridge(*group_rows(price_rows(connection, parameters)))
    margin = margin_bridge(old, new)
    signals = []
    for item, category, metric in (
        (margin, Category.MARGIN, "contribution_profit"),
        (procurement, Category.PROCUREMENT, "net_invoiced_procurement"),
    ):
        if item is None:
            continue
        change = relative_pct(item.current, item.previous)
        if (change is not None and abs(change) >= request.variance_relative_pct
                and abs(item.change) >= request.variance_materiality):
            signals.append(Signal(
                category=category, detector="period_over_period", metric=metric,
                observed=item.current, expected=item.previous, absolute_variance=abs(item.change),
                relative_variance_pct=change, period=current, materiality_threshold=request.variance_materiality,
            ))
    return Comparison(periods=request, previous_contribution=summarize(old), current_contribution=summarize(new),
                      margin_bridge=margin, procurement_bridge=procurement, groups=groups,
                      truncated_groups=len(keys) > request.group_limit, variance_signals=tuple(signals),
                      limitations=tuple(limits))
