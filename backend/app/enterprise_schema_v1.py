"""Phase 2 SQLAlchemy table definitions frozen for Alembic revision 0002."""

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, Date, ForeignKey, Index,
    Integer, MetaData, Numeric, String, Table, UniqueConstraint, Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData(schema="enterprise")


def table(name, *columns):
    return Table(name, metadata, Column("id", Uuid, primary_key=True), *columns)


def ref(name, target, nullable=False):
    return Column(name, Uuid, ForeignKey(f"enterprise.{target}.id"), nullable=nullable)


def string(name):
    return Column(name, String(150), nullable=False)


def money(name):
    return Column(name, Numeric(18, 2), nullable=False)


def date(name):
    return Column(name, Date, nullable=False)


def dates():
    return date("start_date"), date("end_date"), CheckConstraint("end_date > start_date")


def quantity():
    return Column("quantity", Integer, nullable=False), CheckConstraint("quantity > 0")


enterprise = table("enterprise", string("name"), string("currency"),
                   CheckConstraint("currency = 'USD'"))
dataset = Table(
    "dataset", metadata,
    Column("id", Integer, primary_key=True), CheckConstraint("id = 1"),
    ref("enterprise_id", "enterprise", False), *dates(),
    Column("config", JSONB, nullable=False),
    Column("fingerprint", String(64), nullable=False, unique=True),
)
store = table("store", ref("enterprise_id", "enterprise"), string("name"), string("region"))
vendor = table("vendor", ref("enterprise_id", "enterprise"), string("name"))
category = table("category", Column("name", String(150), nullable=False, unique=True))
product = table("product", ref("category_id", "category"), ref("vendor_id", "vendor"),
                string("name"), money("list_price"), money("unit_cost"),
                CheckConstraint("list_price >= unit_cost AND unit_cost > 0"))
contract = table("contract", ref("vendor_id", "vendor"), *dates(), string("reference"))
term = table(
    "term", ref("contract_id", "contract"), ref("product_id", "product"), *dates(),
    money("unit_price"), Column("volume_threshold", Integer, nullable=False),
    money("volume_price"),
    CheckConstraint("unit_price >= volume_price AND volume_price > 0 AND volume_threshold > 0"),
    UniqueConstraint("contract_id", "product_id", "start_date"),
)
exception = table(
    "authorized_exception", ref("term_id", "term"), *dates(), money("unit_price"),
    string("approval_reference"), CheckConstraint("unit_price > 0"),
)
purchase_order = table("purchase_order", ref("vendor_id", "vendor"), date("ordered_on"),
                       string("reference"))
purchase_line = table(
    "purchase_line", ref("purchase_order_id", "purchase_order"), ref("term_id", "term"),
    ref("exception_id", "authorized_exception", True), *quantity(), money("unit_price"),
    CheckConstraint("unit_price > 0"),
)
invoice = table(
    "invoice", ref("vendor_id", "vendor"), date("issued_on"), *dates(),
    string("reference"), string("description"), money("total"),
    CheckConstraint("total >= 0"),
)
invoice_line = table(
    "invoice_line", ref("invoice_id", "invoice"), ref("purchase_line_id", "purchase_line", True),
    *quantity(), money("unit_price"), CheckConstraint("unit_price > 0"),
)
adjustment = table(
    "adjustment", ref("invoice_id", "invoice"), date("posted_on"), money("amount"),
    string("reason"), CheckConstraint("amount < 0"),
)
payment = table("payment", ref("vendor_id", "vendor"), date("paid_on"), money("amount"),
                CheckConstraint("amount > 0"))
allocation = table("allocation", ref("payment_id", "payment"), ref("invoice_id", "invoice"),
                   money("amount"), CheckConstraint("amount > 0"),
                   UniqueConstraint("payment_id", "invoice_id"))
expense_category = table("expense_category", Column("name", String(150), nullable=False, unique=True))
expense = table(
    "expense", ref("expense_category_id", "expense_category"), ref("vendor_id", "vendor"),
    ref("store_id", "store"), ref("invoice_id", "invoice"), *dates(),
    string("service_reference"), money("amount"), CheckConstraint("amount > 0"),
)
promotion = table(
    "promotion", ref("product_id", "product"), *dates(), money("authorized_unit_discount"),
    Column("stacking_allowed", Boolean, nullable=False), string("approval_reference"),
    CheckConstraint("authorized_unit_discount > 0"),
)
sale = table(
    "sale", ref("store_id", "store"), ref("product_id", "product"),
    ref("promotion_id", "promotion", True), date("sold_on"), string("channel"),
    *quantity(), money("gross"), money("discount"), money("stacked_discount"), money("recognized_cogs"),
    CheckConstraint("channel IN ('retail','online')"),
    CheckConstraint("gross >= discount AND discount >= 0 AND recognized_cogs >= 0"),
    CheckConstraint("stacked_discount >= 0 AND stacked_discount <= discount"),
    UniqueConstraint("store_id", "product_id", "sold_on", "channel"),
)
fulfillment = table(
    "fulfillment", Column("sale_id", Uuid, ForeignKey("enterprise.sale.id"), unique=True, nullable=False),
    string("service_level"), money("cost"), money("approved_cost"),
    CheckConstraint("cost >= 0 AND approved_cost >= 0"),
)
refund = table(
    "refund", Column("sale_id", Uuid, ForeignKey("enterprise.sale.id"), unique=True, nullable=False),
    date("returned_on"), *quantity(), money("amount"), money("recovered_cogs"),
    CheckConstraint("amount >= 0 AND recovered_cogs >= 0"),
)

Index("ix_sale_sold_on", sale.c.sold_on)
Index("ix_refund_returned_on", refund.c.returned_on)
Index("ix_invoice_line_invoice", invoice_line.c.invoice_id)
Index("ix_adjustment_invoice", adjustment.c.invoice_id)
Index("ix_allocation_invoice", allocation.c.invoice_id)
Index("ix_expense_period", expense.c.start_date)
Index("ix_invoice_reference", invoice.c.vendor_id, invoice.c.reference)
Index("ix_term_product", term.c.product_id, term.c.start_date)

FACT_TABLES = (purchase_order, purchase_line, invoice, invoice_line, adjustment, payment,
               allocation, expense, sale, fulfillment, refund)
