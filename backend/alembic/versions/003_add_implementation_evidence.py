"""003_add_implementation_evidence

Revision ID: 003_add_implementation_evidence
Revises: 002_add_needs_re_review
Create Date: 2026-11-07 11:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "003_add_implementation_evidence"
down_revision = "002_add_needs_re_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "capa_actions",
        sa.Column("implementation_evidence", sa.Text(), nullable=True)
    )
    op.add_column(
        "capa_actions",
        sa.Column("effectiveness_reviewed_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("capa_actions", "effectiveness_reviewed_at")
    op.drop_column("capa_actions", "implementation_evidence")
