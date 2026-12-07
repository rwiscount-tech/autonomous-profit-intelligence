"""Isolated verification, portfolio, approval, and simulation application state."""

from alembic import op

from app.portfolio.schema_v1 import metadata

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    metadata.create_all(op.get_bind(), checkfirst=False)
    op.execute("GRANT SELECT, INSERT ON investigation.verification, investigation.remediation_approval, investigation.remediation_simulation TO profit_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON investigation.opportunity, investigation.remediation_proposal TO profit_app")


def downgrade():
    metadata.drop_all(op.get_bind(), checkfirst=False)
