"""001_initial_schema

Revision ID: 001_initial
Revises: 
Create Date: 2026-11-06 23:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Cases
    op.create_table(
        "cases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("reference", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, index=True, server_default="DRAFT"),
        sa.Column("severity", sa.String(32), nullable=True, server_default="MAJOR"),
        sa.Column("current_revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 2. Case Intakes
    op.create_table(
        "case_intakes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("deviation_ref", sa.String(64), nullable=True),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("event_timestamp", sa.String(64), nullable=True),
        sa.Column("reporting_area", sa.String(128), nullable=True),
        sa.Column("product_name", sa.String(128), nullable=True),
        sa.Column("batch_numbers", sa.JSON(), nullable=False),
        sa.Column("manufacturing_step", sa.String(128), nullable=True),
        sa.Column("equipment_id", sa.String(128), nullable=True),
        sa.Column("expected_condition", sa.Text(), nullable=True),
        sa.Column("observed_condition", sa.Text(), nullable=True),
        sa.Column("problem_statement", sa.Text(), nullable=True),
        sa.Column("impact_scope", sa.Text(), nullable=True),
        sa.Column("immediate_containment", sa.Text(), nullable=True),
        sa.Column("missing_information", sa.JSON(), nullable=False),
        sa.Column("conflicting_values", sa.JSON(), nullable=False),
        sa.Column("field_citations", sa.JSON(), nullable=False),
        sa.Column("reviewer_overrides", sa.JSON(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 3. Case Sources
    op.create_table(
        "case_sources",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=False),
        sa.Column("raw_content", sa.Text(), nullable=False),
        sa.Column("parsed_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 4. Passages
    op.create_table(
        "passages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_source_id", sa.String(36), sa.ForeignKey("case_sources.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("passage_index", sa.Integer(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("start_line", sa.Integer(), nullable=True),
        sa.Column("end_line", sa.Integer(), nullable=True),
        sa.Column("text_content", sa.Text(), nullable=False),
        sa.Column("locator_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 5. Evidence Assessments
    op.create_table(
        "evidence_assessments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("passage_id", sa.String(36), sa.ForeignKey("passages.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("relevance", sa.String(64), nullable=False, server_default="DIRECT"),
        sa.Column("reliability_rationale", sa.Text(), nullable=True),
        sa.Column("qualification_status", sa.String(32), nullable=False, index=True, server_default="PENDING"),
        sa.Column("exclusion_reason", sa.Text(), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.String(128), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 6. Hypotheses
    op.create_table(
        "hypotheses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("method", sa.String(32), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, index=True, server_default="OPEN"),
        sa.Column("is_primary_cause", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("open_checks", sa.JSON(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 7. Hypothesis Evidence Links
    op.create_table(
        "hypothesis_evidence_links",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("hypothesis_id", sa.String(36), sa.ForeignKey("hypotheses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("passage_id", sa.String(36), sa.ForeignKey("passages.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("link_type", sa.String(32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 8. CAPA Actions
    op.create_table(
        "capa_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("hypothesis_id", sa.String(36), sa.ForeignKey("hypotheses.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("action_type", sa.String(32), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("owner_role", sa.String(128), nullable=True),
        sa.Column("owner_name", sa.String(128), nullable=True),
        sa.Column("due_date", sa.String(64), nullable=True),
        sa.Column("priority", sa.String(32), nullable=False, server_default="MEDIUM"),
        sa.Column("verification_metric", sa.Text(), nullable=True),
        sa.Column("verification_target", sa.Text(), nullable=True),
        sa.Column("effectiveness_window_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("status", sa.String(32), nullable=False, server_default="DRAFT"),
        sa.Column("effectiveness_outcome", sa.String(32), nullable=False, server_default="PENDING"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 9. AI Runs
    op.create_table(
        "ai_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("input_revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="PENDING"),
        sa.Column("model_name", sa.String(128), nullable=False),
        sa.Column("prompt_version", sa.String(32), nullable=False, server_default="v1.0"),
        sa.Column("execution_time_ms", sa.Integer(), nullable=True),
        sa.Column("raw_request", sa.JSON(), nullable=True),
        sa.Column("raw_response", sa.JSON(), nullable=True),
        sa.Column("structured_output", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 10. Audit Events
    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("actor", sa.String(128), nullable=False),
        sa.Column("delta", sa.JSON(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("ai_runs")
    op.drop_table("capa_actions")
    op.drop_table("hypothesis_evidence_links")
    op.drop_table("hypotheses")
    op.drop_table("evidence_assessments")
    op.drop_table("passages")
    op.drop_table("case_sources")
    op.drop_table("case_intakes")
    op.drop_table("cases")
