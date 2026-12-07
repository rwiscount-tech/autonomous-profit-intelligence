from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import Request
from pydantic import BaseModel
from sqlalchemy import Connection, select, text

from .api import api_v1
from .enterprise_schema_v1 import FACT_TABLES, dataset, enterprise


class PeriodMetrics(BaseModel):
    start_date: date
    end_date_exclusive: date
    gross_sales: Decimal
    discounts: Decimal
    refunds: Decimal
    net_sales: Decimal
    gross_cogs: Decimal
    returned_inventory_recovery: Decimal
    recognized_cogs: Decimal
    variable_fulfillment_costs: Decimal
    contribution_profit: Decimal
    contribution_margin_pct: Decimal | None
    operating_expenses: Decimal


class Overview(BaseModel):
    status: Literal["uninitialized", "generated"]
    enterprise_name: str | None = None
    currency: Literal["USD"] | None = None
    store_count: int | None = None
    vendor_count: int | None = None
    product_count: int | None = None
    fact_count: int | None = None
    fact_counts: dict[str, int] | None = None
    full_period: PeriodMetrics | None = None
    latest_complete_12_months: PeriodMetrics | None = None


PERIOD_SQL = """
WITH periods AS (
    SELECT 'full' AS period, CAST(:start AS date) AS begins, CAST(:end AS date) AS ends
    UNION ALL
    SELECT 'annual', CAST(CAST(:end AS date) - INTERVAL '12 months' AS date), CAST(:end AS date)
    WHERE CAST(:end AS date) - INTERVAL '12 months' >= CAST(:start AS date)
)
SELECT period, begins AS start_date, ends AS end_date_exclusive,
       sale.gross AS gross_sales, sale.discount AS discounts, sale.cogs AS gross_cogs,
       returns.refunds, returns.recovered AS returned_inventory_recovery,
       sale.fulfillment AS variable_fulfillment_costs, service.operating_expenses
FROM periods
CROSS JOIN LATERAL (
  SELECT COALESCE(SUM(s.gross), 0) AS gross, COALESCE(SUM(s.discount), 0) AS discount,
         COALESCE(SUM(s.recognized_cogs), 0) AS cogs, COALESCE(SUM(f.cost), 0) AS fulfillment
  FROM enterprise.sale s LEFT JOIN enterprise.fulfillment f ON f.sale_id = s.id
  WHERE s.sold_on >= begins AND s.sold_on < ends
) sale
CROSS JOIN LATERAL (
  SELECT COALESCE(SUM(amount), 0) AS refunds, COALESCE(SUM(recovered_cogs), 0) AS recovered
  FROM enterprise.refund WHERE returned_on >= begins AND returned_on < ends
) returns
CROSS JOIN LATERAL (
  SELECT COALESCE(SUM(i.total), 0) AS operating_expenses
  FROM enterprise.expense e JOIN enterprise.invoice i ON i.id = e.invoice_id
  WHERE e.start_date >= begins AND e.start_date < ends
) service
"""


def calculate_periods(connection: Connection, start: date, end: date) -> dict[str, PeriodMetrics]:
    result = {}
    for row in connection.execute(text(PERIOD_SQL), {"start": start, "end": end}).mappings():
        net = row["gross_sales"] - row["discounts"] - row["refunds"]
        cogs = row["gross_cogs"] - row["returned_inventory_recovery"]
        contribution = net - cogs - row["variable_fulfillment_costs"]
        result[row["period"]] = PeriodMetrics(
            **row, net_sales=net, recognized_cogs=cogs, contribution_profit=contribution,
            contribution_margin_pct=(contribution * 100 / net).quantize(Decimal("0.01")) if net else None,
        )
    return result


def overview(connection: Connection) -> Overview:
    if connection.scalar(text("SELECT to_regclass('enterprise.dataset')")) is None:
        return Overview(status="uninitialized")
    row = connection.execute(
        select(dataset.c.start_date, dataset.c.end_date, enterprise.c.name, enterprise.c.currency)
        .join(enterprise, dataset.c.enterprise_id == enterprise.c.id)
    ).mappings().one_or_none()
    if row is None:
        return Overview(status="uninitialized")
    return overview_for_enterprise(connection, row)


def overview_for_enterprise(connection: Connection, row) -> Overview:
    counts = connection.execute(text(" UNION ALL ".join(
        f"SELECT '{name}' AS name, count(*) AS count FROM enterprise.{name}"
        for name in ("store", "vendor", "product", *(table.name for table in FACT_TABLES))
    ))).all()
    counts = dict(counts)
    master = {f"{name}_count": counts.pop(name) for name in ("store", "vendor", "product")}
    periods = calculate_periods(connection, row["start_date"], row["end_date"])
    return Overview(
        status="generated", enterprise_name=row["name"], currency=row["currency"], **master,
        fact_count=sum(counts.values()), fact_counts=counts, full_period=periods["full"],
        latest_complete_12_months=periods.get("annual"),
    )


@api_v1.get("/enterprise/overview", response_model_exclude_none=True, tags=["Enterprise"])
def enterprise_overview(request: Request) -> Overview:
    with request.app.state.database.connect() as connection:
        connection = connection.execution_options(isolation_level="REPEATABLE READ")
        return overview(connection)
