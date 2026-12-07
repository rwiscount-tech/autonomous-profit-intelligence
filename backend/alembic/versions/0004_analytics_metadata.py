"""Expose the business fingerprint and add analytical lookup indexes."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE VIEW enterprise.analytics_dataset AS
        SELECT enterprise_id, start_date, end_date, fingerprint FROM enterprise.dataset
    """)
    op.execute("GRANT SELECT ON enterprise.analytics_dataset TO profit_app")
    op.execute("CREATE INDEX ix_invoice_line_purchase_line ON enterprise.invoice_line (purchase_line_id)")
    op.execute("""
        CREATE INDEX ix_expense_service_scope ON enterprise.expense
        (vendor_id, store_id, service_reference, start_date)
    """)
    op.execute("""
        CREATE INDEX ix_invoice_normalized_reference ON enterprise.invoice
        (vendor_id, (regexp_replace(lower(reference), '[^a-z0-9]', '', 'g')), issued_on)
    """)


def downgrade():
    op.execute("DROP INDEX enterprise.ix_invoice_line_purchase_line")
    op.execute("DROP INDEX enterprise.ix_invoice_normalized_reference")
    op.execute("DROP INDEX enterprise.ix_expense_service_scope")
    op.execute("DROP VIEW enterprise.analytics_dataset")
