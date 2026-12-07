from alembic import op

from app.investigations.schema_v1 import metadata

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    metadata.create_all(op.get_bind(), checkfirst=False)
    op.execute("GRANT USAGE ON SCHEMA investigation TO profit_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON investigation.run TO profit_app")
    op.execute("GRANT SELECT, INSERT ON investigation.event, investigation.tool_execution TO profit_app")
    op.execute("GRANT SELECT ON enterprise.analytics_dataset TO profit_reader")


def downgrade():
    op.execute("REVOKE SELECT ON enterprise.analytics_dataset FROM profit_reader")
    metadata.drop_all(op.get_bind(), checkfirst=False)
