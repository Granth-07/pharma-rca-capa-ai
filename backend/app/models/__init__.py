import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Column, String, Text, Integer, Boolean, DateTime, ForeignKey, Enum as SQLEnum, JSON
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


def utc_now():
    return datetime.now(timezone.utc)


def generate_uuid():
    return str(uuid.uuid4())


class Case(Base):
    __tablename__ = "cases"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    reference = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(255), nullable=False)
    status = Column(
        String(32),
        nullable=False,
        default="DRAFT",
        index=True
    )  # DRAFT, IN_INVESTIGATION, RCA_REVIEWED, CAPA_APPROVED, CLOSED
    severity = Column(String(32), nullable=True, default="MAJOR")  # CRITICAL, MAJOR, MINOR
    current_revision = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    intake = relationship("CaseIntake", back_populates="case", uselist=False, cascade="all, delete-orphan")
    sources = relationship("CaseSource", back_populates="case", cascade="all, delete-orphan")
    passages = relationship("Passage", back_populates="case", cascade="all, delete-orphan")
    evidence = relationship("EvidenceAssessment", back_populates="case", cascade="all, delete-orphan")
    hypotheses = relationship("Hypothesis", back_populates="case", cascade="all, delete-orphan")
    capa_actions = relationship("CapaAction", back_populates="case", cascade="all, delete-orphan")
    audit_events = relationship("AuditEvent", back_populates="case", cascade="all, delete-orphan", order_by="AuditEvent.created_at.desc()")
    ai_runs = relationship("AiRun", back_populates="case", cascade="all, delete-orphan", order_by="AiRun.created_at.desc()")


class CaseIntake(Base):
    __tablename__ = "case_intakes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), unique=True, nullable=False)
    deviation_ref = Column(String(64), nullable=True)
    title = Column(String(255), nullable=True)
    event_timestamp = Column(String(64), nullable=True)
    reporting_area = Column(String(128), nullable=True)
    product_name = Column(String(128), nullable=True)
    batch_numbers = Column(JSON, default=list, nullable=False)
    manufacturing_step = Column(String(128), nullable=True)
    equipment_id = Column(String(128), nullable=True)
    expected_condition = Column(Text, nullable=True)
    observed_condition = Column(Text, nullable=True)
    problem_statement = Column(Text, nullable=True)
    impact_scope = Column(Text, nullable=True)
    immediate_containment = Column(Text, nullable=True)
    missing_information = Column(JSON, default=list, nullable=False)
    conflicting_values = Column(JSON, default=list, nullable=False)
    field_citations = Column(JSON, default=dict, nullable=False)
    reviewer_overrides = Column(JSON, default=dict, nullable=False)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    confirmed_by = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    case = relationship("Case", back_populates="intake")


class CaseSource(Base):
    __tablename__ = "case_sources"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type = Column(String(32), nullable=False)  # PDF, EMAIL, TEXT_NOTE
    filename = Column(String(255), nullable=False)
    file_hash = Column(String(64), nullable=False)
    raw_content = Column(Text, nullable=False)
    parsed_metadata = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("Case", back_populates="sources")
    passages = relationship("Passage", back_populates="source", cascade="all, delete-orphan")


class Passage(Base):
    __tablename__ = "passages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_source_id = Column(String(36), ForeignKey("case_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    passage_index = Column(Integer, nullable=False)
    page_number = Column(Integer, nullable=True)
    start_line = Column(Integer, nullable=True)
    end_line = Column(Integer, nullable=True)
    text_content = Column(Text, nullable=False)
    locator_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    source = relationship("CaseSource", back_populates="passages")
    case = relationship("Case", back_populates="passages")
    evidence_assessment = relationship("EvidenceAssessment", back_populates="passage", uselist=False, cascade="all, delete-orphan")


class EvidenceAssessment(Base):
    __tablename__ = "evidence_assessments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    passage_id = Column(String(36), ForeignKey("passages.id", ondelete="CASCADE"), unique=True, nullable=False)
    relevance = Column(String(64), default="DIRECT", nullable=False)
    reliability_rationale = Column(Text, nullable=True)
    qualification_status = Column(String(32), default="PENDING", nullable=False, index=True)  # PENDING, QUALIFIED, EXCLUDED
    exclusion_reason = Column(Text, nullable=True)
    reviewer_notes = Column(Text, nullable=True)
    updated_by = Column(String(128), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    case = relationship("Case", back_populates="evidence")
    passage = relationship("Passage", back_populates="evidence_assessment")


class Hypothesis(Base):
    __tablename__ = "hypotheses"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    method = Column(String(32), nullable=False)  # FIVE_WHYS, FISHBONE
    category = Column(String(64), nullable=False)  # PEOPLE, METHODS, MACHINES, MATERIALS, MEASUREMENT, ENVIRONMENT, STEP_1...
    statement = Column(Text, nullable=False)
    status = Column(String(32), default="OPEN", nullable=False, index=True)  # OPEN, SUPPORTED, RULED_OUT, CONFIRMED
    is_primary_cause = Column(Boolean, default=False, nullable=False)
    needs_re_review = Column(Boolean, default=False, nullable=False)
    rationale = Column(Text, nullable=True)
    open_checks = Column(JSON, default=list, nullable=False)
    order_index = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    case = relationship("Case", back_populates="hypotheses")
    evidence_links = relationship("HypothesisEvidenceLink", back_populates="hypothesis", cascade="all, delete-orphan")


class HypothesisEvidenceLink(Base):
    __tablename__ = "hypothesis_evidence_links"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    hypothesis_id = Column(String(36), ForeignKey("hypotheses.id", ondelete="CASCADE"), nullable=False, index=True)
    passage_id = Column(String(36), ForeignKey("passages.id", ondelete="CASCADE"), nullable=False, index=True)
    link_type = Column(String(32), nullable=False)  # SUPPORTS, CONTRADICTS, CONTEXTUAL
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    hypothesis = relationship("Hypothesis", back_populates="evidence_links")
    passage = relationship("Passage")


class CapaAction(Base):
    __tablename__ = "capa_actions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    hypothesis_id = Column(String(36), ForeignKey("hypotheses.id", ondelete="SET NULL"), nullable=True, index=True)
    action_type = Column(String(32), nullable=False)  # CONTAINMENT, CORRECTIVE, PREVENTIVE
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    rationale = Column(Text, nullable=True)
    owner_role = Column(String(128), nullable=True)
    owner_name = Column(String(128), nullable=True)
    due_date = Column(String(64), nullable=True)
    priority = Column(String(32), default="MEDIUM", nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    verification_metric = Column(Text, nullable=True)
    verification_target = Column(Text, nullable=True)
    effectiveness_window_days = Column(Integer, default=30, nullable=False)
    status = Column(String(32), default="DRAFT", nullable=False)  # DRAFT, APPROVED, COMPLETED, VERIFIED
    effectiveness_outcome = Column(String(32), default="PENDING", nullable=False)  # PENDING, PASS, FAIL
    implementation_evidence = Column(Text, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    effectiveness_reviewed_at = Column(DateTime(timezone=True), nullable=True)
    reviewer_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    case = relationship("Case", back_populates="capa_actions")
    hypothesis = relationship("Hypothesis")


class AiRun(Base):
    __tablename__ = "ai_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = Column(String(32), nullable=False)  # INTAKE, RCA, CAPA, PATCH
    input_revision = Column(Integer, nullable=False)
    status = Column(String(32), default="PENDING", nullable=False)  # PENDING, COMPLETED, FAILED
    model_name = Column(String(128), nullable=False)
    prompt_version = Column(String(32), default="v1.0", nullable=False)
    execution_time_ms = Column(Integer, nullable=True)
    raw_request = Column(JSON, nullable=True)
    raw_response = Column(JSON, nullable=True)
    structured_output = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("Case", back_populates="ai_runs")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(64), nullable=False)  # CASE_CREATED, INTAKE_EDITED, INTAKE_CONFIRMED, EVIDENCE_QUALIFIED, etc.
    actor = Column(String(128), nullable=False)
    delta = Column(JSON, default=dict, nullable=False)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("Case", back_populates="audit_events")
