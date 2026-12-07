"""Keep evaluation configuration in the isolated manifest."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE enterprise.dataset
        SET config = config - 'expense_cases' - 'procurement_cases' - 'margin_cases'
        WHERE config ?| array['expense_cases', 'procurement_cases', 'margin_cases']
    """)


def downgrade() -> None:
    # Evaluation configuration is intentionally irrecoverable from business metadata.
    pass
