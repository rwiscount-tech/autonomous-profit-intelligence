"""Install the enterprise schema and explicit read privileges."""

from alembic import op

from app import enterprise_schema_v1 as schema

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema.metadata.create_all(op.get_bind(), checkfirst=False)
    for table in schema.metadata.sorted_tables:
        if table is schema.dataset:
            continue
        op.execute(f"GRANT SELECT ON {table.fullname} TO profit_app, profit_reader")
    op.execute("GRANT SELECT (id, enterprise_id, start_date, end_date) ON enterprise.dataset TO profit_app")


def downgrade() -> None:
    schema.metadata.drop_all(op.get_bind(), checkfirst=False)
