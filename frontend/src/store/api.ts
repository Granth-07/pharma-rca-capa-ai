import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react'

export interface CaseIntake {
  id: string
  case_id: string
  deviation_ref?: string
  title?: string
  event_timestamp?: string
  reporting_area?: string
  product_name?: string
  batch_numbers: string[]
  manufacturing_step?: string
  equipment_id?: string
  expected_condition?: string
  observed_condition?: string
  problem_statement?: string
  impact_scope?: string
  immediate_containment?: string
  missing_information: string[]
  conflicting_values: any[]
  field_citations: Record<string, string>
  reviewer_overrides: Record<string, any>
  confirmed_at?: string
  confirmed_by?: string
  updated_at: string
}

export interface Passage {
  id: string
  case_source_id: string
  case_id: string
  passage_index: number
  page_number?: number
  start_line?: number
  end_line?: number
  text_content: string
  locator_hash: string
  created_at: string
}

export interface EvidenceAssessment {
  id: string
  case_id: string
  passage_id: string
  relevance: string
  reliability_rationale?: string
  qualification_status: 'PENDING' | 'QUALIFIED' | 'EXCLUDED'
  exclusion_reason?: string
  reviewer_notes?: string
  updated_by?: string
  updated_at: string
  passage?: Passage
}

export interface HypothesisEvidenceLink {
  id: string
  hypothesis_id: string
  passage_id: string
  link_type: 'SUPPORTS' | 'CONTRADICTS' | 'CONTEXTUAL'
  notes?: string
  created_at: string
  passage?: Passage
  qualification_status?: 'PENDING' | 'QUALIFIED' | 'EXCLUDED'
}

export interface Hypothesis {
  id: string
  case_id: string
  method: 'FIVE_WHYS' | 'FISHBONE'
  category: string
  statement: string
  status: 'OPEN' | 'SUPPORTED' | 'RULED_OUT' | 'CONFIRMED'
  is_primary_cause: boolean
  needs_re_review?: boolean
  rationale?: string
  open_checks: string[]
  order_index: number
  created_at: string
  updated_at: string
  evidence_links: HypothesisEvidenceLink[]
}

export interface CapaAction {
  id: string
  case_id: string
  hypothesis_id?: string
  action_type: 'CONTAINMENT' | 'CORRECTIVE' | 'PREVENTIVE'
  title: string
  description: string
  rationale?: string
  owner_role?: string
  owner_name?: string
  due_date?: string
  priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
  verification_metric?: string
  verification_target?: string
  effectiveness_window_days: number
  status: 'DRAFT' | 'APPROVED' | 'COMPLETED' | 'VERIFIED'
  effectiveness_outcome: 'PENDING' | 'PASS' | 'FAIL'
  implementation_evidence?: string
  effectiveness_reviewed_at?: string
  completed_at?: string
  verified_at?: string
  reviewer_notes?: string
  created_at: string
  updated_at: string
}

export interface AuditEvent {
  id: string
  case_id: string
  event_type: string
  actor: string
  delta: Record<string, any>
  note?: string
  created_at: string
}

export interface Case {
  id: string
  reference: string
  title: string
  status: 'DRAFT' | 'IN_INVESTIGATION' | 'RCA_REVIEWED' | 'CAPA_APPROVED' | 'CLOSED'
  severity: 'CRITICAL' | 'MAJOR' | 'MINOR'
  current_revision: number
  created_at: string
  updated_at: string
  intake?: CaseIntake
  evidence: EvidenceAssessment[]
  hypotheses: Hypothesis[]
  capa_actions: CapaAction[]
  audit_events: AuditEvent[]
}

export interface HealthResponse {
  status: string
  database: boolean
  version: string
  model: string
}

const getBaseUrl = () => {
  const envBaseUrl = import.meta.env.VITE_API_BASE_URL
  if (envBaseUrl) {
    return envBaseUrl.endsWith('/') ? envBaseUrl : `${envBaseUrl}/`
  }
  if (typeof window !== 'undefined' && window.location?.origin && window.location.origin !== 'null') {
    return `${window.location.origin}/`
  }
  return 'http://127.0.0.1:5173/'
}

export const rcaApi = createApi({
  reducerPath: 'rcaApi',
  baseQuery: fetchBaseQuery({ baseUrl: getBaseUrl() }),
  tagTypes: ['Case', 'Evidence', 'Capa', 'Audit'],
  endpoints: (builder) => ({
    getHealth: builder.query<HealthResponse, void>({
      query: () => 'health',
    }),
    getCases: builder.query<Case[], { status?: string; search?: string } | void>({
      query: (params) => {
        const queryParams = new URLSearchParams()
        if (params?.status) queryParams.append('status', params.status)
        if (params?.search) queryParams.append('search', params.search)
        return `api/v1/cases?${queryParams.toString()}`
      },
      providesTags: ['Case'],
    }),
    getCase: builder.query<Case, string>({
      query: (id) => `api/v1/cases/${id}`,
      providesTags: (_res, _err, id) => [{ type: 'Case', id }],
    }),
    createCase: builder.mutation<Case, { title: string; reference?: string; severity?: string }>({
      query: (body) => ({
        url: 'api/v1/cases',
        method: 'POST',
        body,
      }),
      invalidatesTags: ['Case'],
    }),
    updateIntake: builder.mutation<CaseIntake, { caseId: string; data: Partial<CaseIntake> }>({
      query: ({ caseId, data }) => ({
        url: `api/v1/cases/${caseId}/intake`,
        method: 'PATCH',
        body: data,
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }],
    }),
    qualifyEvidence: builder.mutation<
      EvidenceAssessment,
      { caseId: string; evidenceId: string; status: string; reason?: string }
    >({
      query: ({ caseId, evidenceId, status, reason }) => ({
        url: `api/v1/cases/${caseId}/evidence/${evidenceId}`,
        method: 'PATCH',
        body: { qualification_status: status, exclusion_reason: reason },
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }],
    }),
    transitionCase: builder.mutation<any, { caseId: string; transition: string; rationale?: string }>({
      query: ({ caseId, transition, rationale }) => ({
        url: `api/v1/cases/${caseId}/transitions`,
        method: 'POST',
        body: { transition, rationale },
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }],
    }),
    uploadSource: builder.mutation<any, { caseId: string; formData: FormData }>({
      query: ({ caseId, formData }) => ({
        url: `api/v1/cases/${caseId}/sources`,
        method: 'POST',
        body: formData,
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }],
    }),
    runAiStage: builder.mutation<any, { caseId: string; stage: string; followUpPrompt?: string }>({
      query: ({ caseId, stage, followUpPrompt }) => ({
        url: `api/v1/cases/${caseId}/ai-runs`,
        method: 'POST',
        body: { stage, follow_up_prompt: followUpPrompt },
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Audit', 'Capa', 'Evidence'],
    }),
    applyPatch: builder.mutation<CaseIntake, { caseId: string; patchFields: Record<string, any>; explanation?: string }>({
      query: ({ caseId, patchFields, explanation }) => ({
        url: `api/v1/cases/${caseId}/apply-patch`,
        method: 'POST',
        body: { patch_fields: patchFields, explanation },
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Audit', 'Capa', 'Evidence'],
    }),
    getEvidence: builder.query<EvidenceAssessment[], string>({
      query: (caseId) => `api/v1/cases/${caseId}/evidence`,
      providesTags: (_res, _err, caseId) => [{ type: 'Evidence', id: caseId }],
    }),
    getHypotheses: builder.query<Hypothesis[], string>({
      query: (caseId) => `api/v1/cases/${caseId}/hypotheses`,
      providesTags: (_res, _err, caseId) => [{ type: 'Case', id: caseId }],
    }),
    createHypothesis: builder.mutation<
      Hypothesis,
      { caseId: string; method: string; category: string; statement: string; order_index?: number; open_checks?: string[] }
    >({
      query: ({ caseId, ...body }) => ({
        url: `api/v1/cases/${caseId}/hypotheses`,
        method: 'POST',
        body,
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Audit', 'Capa', 'Evidence'],
    }),
    updateHypothesis: builder.mutation<
      Hypothesis,
      { caseId: string; hypothesisId: string; data: Partial<Hypothesis> }
    >({
      query: ({ caseId, hypothesisId, data }) => ({
        url: `api/v1/cases/${caseId}/hypotheses/${hypothesisId}`,
        method: 'PATCH',
        body: data,
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Audit', 'Capa', 'Evidence'],
    }),
    linkEvidence: builder.mutation<
      Hypothesis,
      { caseId: string; hypothesisId: string; passageId: string; linkType: 'SUPPORTS' | 'CONTRADICTS' | 'CONTEXTUAL'; notes?: string }
    >({
      query: ({ caseId, hypothesisId, passageId, linkType, notes }) => ({
        url: `api/v1/cases/${caseId}/hypotheses/${hypothesisId}/evidence`,
        method: 'POST',
        body: { passage_id: passageId, link_type: linkType, notes },
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, { type: 'Evidence', id: caseId }, 'Audit'],
    }),
    unlinkEvidence: builder.mutation<
      Hypothesis,
      { caseId: string; hypothesisId: string; linkId: string }
    >({
      query: ({ caseId, hypothesisId, linkId }) => ({
        url: `api/v1/cases/${caseId}/hypotheses/${hypothesisId}/evidence/${linkId}`,
        method: 'DELETE',
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, { type: 'Evidence', id: caseId }, 'Audit'],
    }),
    confirmCause: builder.mutation<
      Hypothesis,
      { caseId: string; hypothesisId: string; isPrimaryCause: boolean; rationale: string; contradictionDisposition?: string }
    >({
      query: ({ caseId, hypothesisId, isPrimaryCause, rationale, contradictionDisposition }) => ({
        url: `api/v1/cases/${caseId}/hypotheses/${hypothesisId}/confirm`,
        method: 'POST',
        body: {
          is_primary_cause: isPrimaryCause,
          rationale,
          contradiction_disposition: contradictionDisposition,
        },
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Audit', 'Capa', 'Evidence'],
    }),
    markInconclusive: builder.mutation<
      any,
      { caseId: string; rationale: string; containmentVerificationPlan?: string }
    >({
      query: ({ caseId, rationale, containmentVerificationPlan }) => ({
        url: `api/v1/cases/${caseId}/rca/inconclusive`,
        method: 'POST',
        body: {
          rationale,
          containment_verification_plan: containmentVerificationPlan,
        },
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Audit', 'Capa', 'Evidence'],
    }),
    getEvents: builder.query<AuditEvent[], string>({
      query: (caseId) => `api/v1/cases/${caseId}/events`,
      providesTags: ['Audit'],
    }),
    getCapaActions: builder.query<CapaAction[], string>({
      query: (caseId) => `api/v1/cases/${caseId}/capa`,
      providesTags: (_res, _err, caseId) => [{ type: 'Case', id: caseId }, 'Capa'],
    }),
    createCapaAction: builder.mutation<
      CapaAction,
      { caseId: string; data: Partial<CapaAction> }
    >({
      query: ({ caseId, data }) => ({
        url: `api/v1/cases/${caseId}/capa`,
        method: 'POST',
        body: data,
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Capa', 'Audit'],
    }),
    updateCapaAction: builder.mutation<
      CapaAction,
      { caseId: string; actionId: string; data: Partial<CapaAction> }
    >({
      query: ({ caseId, actionId, data }) => ({
        url: `api/v1/cases/${caseId}/capa/${actionId}`,
        method: 'PATCH',
        body: data,
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Capa', 'Audit'],
    }),
    deleteCapaAction: builder.mutation<
      any,
      { caseId: string; actionId: string }
    >({
      query: ({ caseId, actionId }) => ({
        url: `api/v1/cases/${caseId}/capa/${actionId}`,
        method: 'DELETE',
      }),
      invalidatesTags: (_res, _err, { caseId }) => [{ type: 'Case', id: caseId }, 'Capa', 'Audit'],
    }),
  }),
})

export const {
  useGetHealthQuery,
  useGetCasesQuery,
  useGetCaseQuery,
  useCreateCaseMutation,
  useUpdateIntakeMutation,
  useQualifyEvidenceMutation,
  useTransitionCaseMutation,
  useUploadSourceMutation,
  useRunAiStageMutation,
  useApplyPatchMutation,
  useGetEventsQuery,
  useGetEvidenceQuery,
  useGetHypothesesQuery,
  useCreateHypothesisMutation,
  useUpdateHypothesisMutation,
  useLinkEvidenceMutation,
  useUnlinkEvidenceMutation,
  useConfirmCauseMutation,
  useMarkInconclusiveMutation,
  useGetCapaActionsQuery,
  useCreateCapaActionMutation,
  useUpdateCapaActionMutation,
  useDeleteCapaActionMutation,
} = rcaApi
