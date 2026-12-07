from sqlalchemy import Connection, func, select, text

from app.enterprise import calculate_periods
from app.enterprise_schema_v1 import FACT_TABLES, sale

from .config import Config, PROFILES, add_months
from .manifest import distribution
from .records import TABLES, fingerprint

CHECKS = {
    "invoice_totals": """
        SELECT i.id FROM enterprise.invoice i
        LEFT JOIN (SELECT invoice_id, sum(quantity * unit_price) total
                   FROM enterprise.invoice_line GROUP BY invoice_id) l ON l.invoice_id = i.id
        LEFT JOIN (SELECT invoice_id, sum(amount) total
                   FROM enterprise.adjustment GROUP BY invoice_id) a ON a.invoice_id = i.id
        WHERE l.total IS NULL OR i.total <> l.total + coalesce(a.total, 0)
    """,
    "allocations": """
        SELECT p.id FROM enterprise.payment p
        LEFT JOIN enterprise.allocation a ON a.payment_id = p.id
        LEFT JOIN enterprise.invoice i ON i.id = a.invoice_id
        GROUP BY p.id HAVING p.amount <> coalesce(sum(a.amount), 0)
        OR bool_or(p.vendor_id <> i.vendor_id OR p.paid_on < i.issued_on)
    """,
    "credits": """
        SELECT a.id FROM enterprise.adjustment a JOIN enterprise.invoice i ON i.id = a.invoice_id
        WHERE a.posted_on < i.issued_on
    """,
    "terms": """
        SELECT t.id FROM enterprise.term t
        JOIN enterprise.contract c ON c.id = t.contract_id
        JOIN enterprise.product p ON p.id = t.product_id
        WHERE t.start_date < c.start_date OR t.end_date > c.end_date OR p.vendor_id <> c.vendor_id
    """,
    "term_overlaps": """
        SELECT a.id FROM enterprise.term a JOIN enterprise.term b
          ON (a.product_id, a.contract_id) = (b.product_id, b.contract_id) AND a.id < b.id
         AND a.start_date < b.end_date AND b.start_date < a.end_date
    """,
    "exceptions": """
        SELECT x.id FROM enterprise.authorized_exception x JOIN enterprise.term t ON t.id = x.term_id
        WHERE x.start_date < t.start_date OR x.end_date > t.end_date
    """,
    "order_prices": """
        SELECT l.id FROM enterprise.purchase_line l
        JOIN enterprise.purchase_order o ON o.id = l.purchase_order_id
        JOIN enterprise.term t ON t.id = l.term_id
        JOIN enterprise.contract c ON c.id = t.contract_id
        LEFT JOIN enterprise.authorized_exception x ON x.id = l.exception_id
        WHERE o.ordered_on < t.start_date OR o.ordered_on >= t.end_date OR o.vendor_id <> c.vendor_id
           OR (x.id IS NOT NULL AND (x.term_id <> t.id OR o.ordered_on < x.start_date OR o.ordered_on >= x.end_date))
           OR l.unit_price <> coalesce(x.unit_price, CASE WHEN l.quantity >= t.volume_threshold
                                                        THEN t.volume_price ELSE t.unit_price END)
    """,
    "invoice_quantities": """
        SELECT l.id FROM enterprise.invoice_line l
        JOIN enterprise.invoice i ON i.id = l.invoice_id
        JOIN enterprise.purchase_line po ON po.id = l.purchase_line_id
        JOIN enterprise.purchase_order o ON o.id = po.purchase_order_id
        WHERE l.quantity <> po.quantity OR i.vendor_id <> o.vendor_id OR i.issued_on < o.ordered_on
        UNION ALL
        SELECT purchase_line_id FROM enterprise.invoice_line WHERE purchase_line_id IS NOT NULL
        GROUP BY purchase_line_id HAVING count(*) <> 1
    """,
    "expenses": """
        SELECT e.id FROM enterprise.expense e JOIN enterprise.invoice i ON i.id = e.invoice_id
        WHERE (e.vendor_id,e.start_date,e.end_date) <> (i.vendor_id,i.start_date,i.end_date)
           OR e.amount <> (SELECT sum(l.quantity*l.unit_price) FROM enterprise.invoice_line l WHERE l.invoice_id=i.id)
        UNION ALL
        SELECT invoice_id FROM enterprise.expense GROUP BY invoice_id HAVING count(*) <> 1
    """,
    "sales": """
        SELECT s.id FROM enterprise.sale s
        JOIN enterprise.product p ON p.id = s.product_id
        LEFT JOIN enterprise.promotion m ON m.id = s.promotion_id
        LEFT JOIN enterprise.fulfillment f ON f.sale_id = s.id
        LEFT JOIN enterprise.term t ON t.product_id = p.id AND s.sold_on >= t.start_date AND s.sold_on < t.end_date
        WHERE s.gross <> p.list_price*s.quantity OR t.id IS NULL
           OR s.recognized_cogs <> t.volume_price*s.quantity
           OR (m.id IS NULL AND s.discount <> 0)
           OR (m.id IS NOT NULL AND (m.product_id <> p.id OR s.sold_on < m.start_date OR s.sold_on >= m.end_date))
           OR (s.channel = 'online') <> (f.id IS NOT NULL)
           OR s.sold_on < :start OR s.sold_on >= :end
    """,
    "returns": """
        SELECT r.id FROM enterprise.refund r JOIN enterprise.sale s ON s.id = r.sale_id
        WHERE r.quantity > s.quantity OR r.returned_on < s.sold_on OR r.returned_on >= :end
           OR r.amount <> round((s.gross-s.discount)*r.quantity/s.quantity, 2)
           OR r.recovered_cogs <> round(s.recognized_cogs*r.quantity/s.quantity, 2)
    """,
}


def database_fingerprint(connection: Connection) -> str:
    def rows(table):
        statement = select(table).order_by(table.c.id).execution_options(yield_per=4000)
        with connection.execute(statement) as result:
            yield from result.mappings()
    return fingerprint(rows)


def validate_database(connection: Connection, metadata: dict, check_fingerprint=True):
    config = Config.model_validate(metadata["config"])
    if (metadata["start_date"], metadata["end_date"]) != (config.start, config.end):
        raise ValueError("Dataset metadata period differs from generation configuration")
    period = {"start": config.start, "end": config.end}
    for name, sql in CHECKS.items():
        failure = connection.execute(text(f"SELECT EXISTS ({sql})"), period).scalar_one()
        if failure:
            raise ValueError(f"Reconciliation failed: {name}")
    counts = {table.name: connection.scalar(select(func.count()).select_from(table)) for table in TABLES}
    facts = sum(counts[table.name] for table in FACT_TABLES)
    stores, vendors, products, sales, _, annual_target = PROFILES[config.profile]
    required = {"enterprise": 1, "store": stores, "vendor": vendors, "product": products}
    if counts["sale"] < sales * config.months // 24:
        raise ValueError("Sales facts fall below the configured background population")
    for name, count in required.items():
        if counts[name] != count:
            raise ValueError(f"Unexpected row count for {name}: {counts[name]}, expected {count}")
    if config.profile == "demo" and config.months == 24 and facts < 250000:
        raise ValueError(f"Fact count is below 250,000: {facts}")
    periods = calculate_periods(connection, config.start, config.end)
    if config.months >= 12 and abs(periods["annual"].net_sales - annual_target) > annual_target // 20:
        raise ValueError("Annual net sales exceeded 5% target tolerance")
    if check_fingerprint and database_fingerprint(connection) != metadata["fingerprint"]:
        raise ValueError("Persisted canonical business fingerprint does not match metadata")
    return {"counts": counts, "fact_count": facts,
            "periods": {name: period.model_dump(mode="json") for name, period in periods.items()}}


def validate_manifest(connection: Connection, manifest, metadata):
    from .evidence import validate_case

    config = Config.model_validate(manifest["config"])
    if (manifest["schema_version"], config.operational_config(), manifest["seed"], manifest["fingerprint"]) != (
        1, metadata["config"], config.seed, metadata["fingerprint"]
    ):
        raise ValueError("Manifest metadata differs from persisted dataset metadata")
    counts = distribution(manifest["cases"])
    expected = {f"{key}_{label}": count for key, count in config.case_counts.items()
                for label in ("genuine", "benign")}
    sales = PROFILES[config.profile][3] * config.months // 24 + config.case_counts["margin"] * 6
    if connection.scalar(select(func.count()).select_from(sale)) != sales:
        raise ValueError("Sales population and case cohort counts differ")
    ids = {case["case_id"] for case in manifest["cases"]}
    if len(ids) != len(manifest["cases"]) or counts != expected:
        raise ValueError("Manifest has duplicate case IDs or unexpected distribution")
    exposures = set()
    for case in manifest["cases"]:
        validate_case(connection, case, config, exposures)
    return counts
