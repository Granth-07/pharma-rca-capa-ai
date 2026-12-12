from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, field_validator


# --- Health ---
class HealthResponse(BaseModel):
    status: str
    database: bool
    version: str
    model: str


# --- Audit Event ---
class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    event_type: str
    actor: str
    delta: Dict[str, Any] = {}
    note: Optional[str] = None
    created_at: datetime


# --- Passage & Source ---
class PassageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_source_id: str
    case_id: str
    passage_index: int
    page_number: Optional[int] = None
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    text_content: str
    locator_hash: str
    created_at: datetime


class CaseSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    source_type: str
    filename: str
    file_hash: str
    parsed_metadata: Dict[str, Any] = {}
    created_at: datetime
    passages: List[PassageResponse] = []


# --- Evidence Assessment ---
class EvidenceAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    passage_id: str
    relevance: str
    reliability_rationale: Optional[str] = None
    qualification_status: str
    exclusion_reason: Optional[str] = None
    reviewer_notes: Optional[str] = None
    updated_by: Optional[str] = None
    updated_at: datetime
    passage: Optional[PassageResponse] = None


class EvidenceQualifyRequest(BaseModel):
    qualification_status: str = Field(..., pattern="^(PENDING|QUALIFIED|EXCLUDED)$")
    exclusion_reason: Optional[str] = None
    reliability_rationale: Optional[str] = None
    reviewer_notes: Optional[str] = None


# --- Case Intake ---
class CaseIntakeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    deviation_ref: Optional[str] = None
    title: Optional[str] = None
    event_timestamp: Optional[str] = None
    reporting_area: Optional[str] = None
    product_name: Optional[str] = None
    batch_numbers: List[str] = []
    manufacturing_step: Optional[str] = None
    equipment_id: Optional[str] = None
    expected_condition: Optional[str] = None
    observed_condition: Optional[str] = None
    problem_statement: Optional[str] = None
    impact_scope: Optional[str] = None
    immediate_containment: Optional[str] = None
    missing_information: List[str] = []
    conflicting_values: List[Dict[str, Any]] = []
    field_citations: Dict[str, str] = {}
    reviewer_overrides: Dict[str, Any] = {}
    confirmed_at: Optional[datetime] = None
    confirmed_by: Optional[str] = None
    updated_at: datetime

    @field_validator("field_citations", mode="before")
    @classmethod
    def sanitize_field_citations(cls, v: Any) -> Dict[str, str]:
        if not isinstance(v, dict):
            return {}
        sanitized = {}
        for k, val in v.items():
            if isinstance(val, list) and val:
                sanitized[k] = str(val[0])
            elif isinstance(val, str):
                sanitized[k] = val
            elif val is not None:
                sanitized[k] = str(val)
        return sanitized


class CaseIntakeUpdate(BaseModel):
    deviation_ref: Optional[str] = None
    title: Optional[str] = None
    event_timestamp: Optional[str] = None
    reporting_area: Optional[str] = None
    product_name: Optional[str] = None
    batch_numbers: Optional[List[str]] = None
    manufacturing_step: Optional[str] = None
    equipment_id: Optional[str] = None
    expected_condition: Optional[str] = None
    observed_condition: Optional[str] = None
    problem_statement: Optional[str] = None
    impact_scope: Optional[str] = None
    immediate_containment: Optional[str] = None
    reviewer_overrides: Optional[Dict[str, Any]] = None


class ApplyPatchRequest(BaseModel):
    patch_fields: Dict[str, Any]
    explanation: Optional[str] = None

    @field_validator("patch_fields")
    @classmethod
    def validate_editable_patch(cls, value: Dict[str, Any]) -> Dict[str, Any]:
        allowed = set(CaseIntakeUpdate.model_fields) - {"reviewer_overrides"}
        if set(value) - allowed:
            raise ValueError("Patch contains fields that are not editable intake fields.")
        if "batch_numbers" in value and value["batch_numbers"] is None:
            raise ValueError("batch_numbers must be a list; use [] to clear it.")
        return CaseIntakeUpdate.model_validate(value).model_dump(exclude_unset=True)


# --- Hypothesis & RCA ---
class HypothesisEvidenceLinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    hypothesis_id: str
    passage_id: str
    link_type: str  # SUPPORTS, CONTRADICTS, CONTEXTUAL
    notes: Optional[str] = None
    created_at: datetime
    passage: Optional[PassageResponse] = None
    qualification_status: Optional[str] = None


class HypothesisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    method: str
    category: str
    statement: str
    status: str
    is_primary_cause: bool
    needs_re_review: bool = False
    rationale: Optional[str] = None
    open_checks: List[str] = []
    order_index: int
    created_at: datetime
    updated_at: datetime
    evidence_links: List[HypothesisEvidenceLinkResponse] = []


class LinkEvidenceRequest(BaseModel):
    passage_id: str
    link_type: str = Field(..., pattern="^(SUPPORTS|CONTRADICTS|CONTEXTUAL)$")
    notes: Optional[str] = None


class HypothesisCreateRequest(BaseModel):
    method: str = Field(..., pattern="^(FIVE_WHYS|FISHBONE)$")
    category: str
    statement: str
    order_index: Optional[int] = 0
    open_checks: Optional[List[str]] = None


class HypothesisUpdateRequest(BaseModel):
    statement: Optional[str] = None
    category: Optional[str] = None
    status: Optional[str] = None
    rationale: Optional[str] = None
    is_primary_cause: Optional[bool] = None
    open_checks: Optional[List[str]] = None
    needs_re_review: Optional[bool] = None


class HypothesisConfirmRequest(BaseModel):
    is_primary_cause: bool = False
    rationale: str
    contradiction_disposition: Optional[str] = None


class InconclusiveRcaRequest(BaseModel):
    rationale: str
    containment_verification_plan: Optional[str] = None


class RcaUpdateRequest(BaseModel):
    hypotheses: List[Dict[str, Any]] = []
    primary_cause_id: Optional[str] = None
    investigation_conclusion: Optional[str] = None
    inconclusive_rationale: Optional[str] = None


# --- CAPA ---
class CapaActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    hypothesis_id: Optional[str] = None
    action_type: str
    title: str
    description: str
    rationale: Optional[str] = None
    owner_role: Optional[str] = None
    owner_name: Optional[str] = None
    due_date: Optional[str] = None
    priority: str
    verification_metric: Optional[str] = None
    verification_target: Optional[str] = None
    effectiveness_window_days: int
    status: str
    effectiveness_outcome: str
    implementation_evidence: Optional[str] = None
    completed_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    effectiveness_reviewed_at: Optional[datetime] = None
    reviewer_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CapaActionCreate(BaseModel):
    hypothesis_id: Optional[str] = None
    action_type: str = Field(..., pattern="^(CONTAINMENT|CORRECTIVE|PREVENTIVE)$")
    title: str
    description: str
    rationale: Optional[str] = None
    owner_role: Optional[str] = None
    owner_name: Optional[str] = None
    due_date: Optional[str] = None
    priority: str = "MEDIUM"
    verification_metric: Optional[str] = None
    verification_target: Optional[str] = None
    effectiveness_window_days: int = 30
    implementation_evidence: Optional[str] = None


class CapaActionUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    action_type: Optional[str] = None
    rationale: Optional[str] = None
    owner_role: Optional[str] = None
    owner_name: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[str] = None
    verification_metric: Optional[str] = None
    verification_target: Optional[str] = None
    effectiveness_window_days: Optional[int] = None
    status: Optional[str] = Field(None, pattern="^(DRAFT|APPROVED|COMPLETED|VERIFIED)$")
    effectiveness_outcome: Optional[str] = Field(None, pattern="^(PENDING|PASS|FAIL)$")
    implementation_evidence: Optional[str] = None
    reviewer_notes: Optional[str] = None


# --- Workflow Transitions ---
class TransitionRequest(BaseModel):
    transition: str = Field(
        ...,
        pattern="^(CONFIRM_INTAKE|SUBMIT_RCA_REVIEW|APPROVE_CAPA|CLOSE_CASE|REOPEN_INTAKE|REOPEN_RCA)$"
    )
    rationale: Optional[str] = None


class TransitionResponse(BaseModel):
    case_id: str
    previous_status: str
    current_status: str
    transition: str
    message: str


# --- AI Runs ---
class AiRunCreate(BaseModel):
    stage: str = Field(..., pattern="^(INTAKE|RCA|CAPA|PATCH)$")
    follow_up_prompt: Optional[str] = None


class AiRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    stage: str
    input_revision: int
    status: str
    model_name: str
    prompt_version: str
    execution_time_ms: Optional[int] = None
    structured_output: Optional[Dict[str, Any]] = None
    actions_generated: Optional[List[Dict[str, Any]]] = None
    error_message: Optional[str] = None
    created_at: datetime


# --- Case ---
class CaseCreate(BaseModel):
    title: str = "New Investigation"
    reference: Optional[str] = None
    severity: str = "MAJOR"


class CaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reference: str
    title: str
    status: str
    severity: Optional[str] = "MAJOR"
    current_revision: int
    created_at: datetime
    updated_at: datetime
    intake: Optional[CaseIntakeResponse] = None
    evidence: List[EvidenceAssessmentResponse] = []
    hypotheses: List[HypothesisResponse] = []
    capa_actions: List[CapaActionResponse] = []
    audit_events: List[AuditEventResponse] = []


class CaseListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reference: str
    title: str
    status: str
    severity: Optional[str] = "MAJOR"
    current_revision: int
    created_at: datetime
    updated_at: datetime
