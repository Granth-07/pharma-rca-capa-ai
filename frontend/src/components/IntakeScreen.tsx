import React, { useState, useEffect, useRef } from 'react'
import {
  Case,
  useUpdateIntakeMutation,
  useTransitionCaseMutation,
  useUploadSourceMutation,
  useRunAiStageMutation,
  useApplyPatchMutation,
} from '../store/api.ts'
import {
  Save,
  CheckCircle2,
  Sparkles,
  Paperclip,
  Send,
  FileText,
  User,
  Bot,
  ShieldAlert,
  Check,
  X,
  RefreshCw,
} from 'lucide-react'

interface IntakeScreenProps {
  caseData: Case
}

interface ChatMessage {
  id: string
  sender: 'user' | 'assistant'
  timestamp: string
  text?: string
  fileName?: string
  fileSize?: string
  isProgress?: boolean
  progressText?: string
  extractionSummary?: {
    model: string
    isMock: boolean
    fieldsCount: number
    citationsCount: number
    differentIncident?: boolean
    conflictReason?: string
    missingInfo?: string[]
  }
  patchProposal?: {
    explanation: string
    patch_fields: Record<string, any>
  }
  citationInspection?: {
    passageIndex: number
    pageNumber?: number
    startLine?: number
    endLine?: number
    textContent: string
    fileName?: string
    qualificationStatus?: string
  }
}

export const IntakeScreen: React.FC<IntakeScreenProps> = ({ caseData }) => {
  const intake = caseData.intake
  const [updateIntake, { isLoading: isSaving }] = useUpdateIntakeMutation()
  const [transitionCase, { isLoading: isTransitioning }] = useTransitionCaseMutation()
  const [uploadSource, { isLoading: isUploading }] = useUploadSourceMutation()
  const [runAiStage, { isLoading: isExtracting }] = useRunAiStageMutation()
  const [applyPatch, { isLoading: isApplyingPatch }] = useApplyPatchMutation()

  // Form State
  const [formData, setFormData] = useState({
    deviation_ref: '',
    title: '',
    event_timestamp: '',
    reporting_area: '',
    product_name: '',
    batch_numbers: '',
    manufacturing_step: '',
    equipment_id: '',
    expected_condition: '',
    observed_condition: '',
    problem_statement: '',
    impact_scope: '',
    immediate_containment: '',
  })

  const [localCitations, setLocalCitations] = useState<Record<string, string>>({})
  const [saveSuccess, setSaveSuccess] = useState(false)
  const [statusMessage, setStatusMessage] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [highlightedPassageId, setHighlightedPassageId] = useState<string | null>(null)
  const lastLoadedCaseIdRef = useRef<string | null>(null)

  // Composer & Copilot Conversation State
  const [composerText, setComposerText] = useState('')
  const [stagedFile, setStagedFile] = useState<File | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const chatBottomRef = useRef<HTMLDivElement>(null)

  // Chat message stream
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'msg-welcome',
      sender: 'assistant',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      text: 'Hello Quality Investigator. I am your API Deviation Copilot. Ingest a deviation report (paste shift notes or attach a PDF/.eml below) to extract structured fields and grounded citations, or enter follow-up instructions to refine any value.',
    },
  ])

  // Synchronize form with loaded case data
  useEffect(() => {
    if (intake && lastLoadedCaseIdRef.current !== caseData.id) {
      lastLoadedCaseIdRef.current = caseData.id
      setLocalCitations(intake.field_citations || {})
      setFormData({
        deviation_ref: intake.deviation_ref || caseData.reference || '',
        title: intake.title || caseData.title || '',
        event_timestamp: intake.event_timestamp || '',
        reporting_area: intake.reporting_area || '',
        product_name: intake.product_name || '',
        batch_numbers: (intake.batch_numbers || []).join(', '),
        manufacturing_step: intake.manufacturing_step || '',
        equipment_id: intake.equipment_id || '',
        expected_condition: intake.expected_condition || '',
        observed_condition: intake.observed_condition || '',
        problem_statement: intake.problem_statement || '',
        impact_scope: intake.impact_scope || '',
        immediate_containment: intake.immediate_containment || '',
      })
    }
  }, [intake, caseData.id])

  // Auto-scroll chat to bottom on new messages
  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleFieldChange = (field: string, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }))
    setSaveSuccess(false)
    setErrorMessage('')
  }

  const handleSaveEdits = async () => {
    try {
      const batches = formData.batch_numbers
        .split(',')
        .map((b) => b.trim())
        .filter((b) => b.length > 0)

      const currentOverrides = { ...(intake?.reviewer_overrides || {}) }
      for (const [key, val] of Object.entries(formData)) {
        if (val) {
          currentOverrides[key] = `Reviewer manual edit (${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })})`
        }
      }
      currentOverrides['manual_save'] = new Date().toISOString()

      await updateIntake({
        caseId: caseData.id,
        data: {
          ...formData,
          batch_numbers: batches,
          reviewer_overrides: currentOverrides,
        },
      }).unwrap()

      setSaveSuccess(true)
      setStatusMessage('Edits saved successfully and locked against re-extraction.')
      setTimeout(() => {
        setSaveSuccess(false)
        setStatusMessage('')
      }, 3500)
      return true
    } catch (err: any) {
      setErrorMessage(err?.data?.detail || 'Failed to save intake edits.')
      return false
    }
  }

  const handleConfirmIntake = async () => {
    try {
      if (!formData.problem_statement.trim()) {
        setErrorMessage('Problem statement is required before confirming intake.')
        return
      }
      if (!(await handleSaveEdits())) return
      await transitionCase({
        caseId: caseData.id,
        transition: 'CONFIRM_INTAKE',
        rationale: 'Reviewer verified and locked deviation intake fields',
      }).unwrap()
      setStatusMessage('Intake confirmed. Case advanced to IN_INVESTIGATION.')
    } catch (err: any) {
      setErrorMessage(err?.data?.detail || 'Failed to confirm intake transition.')
    }
  }

  // Execute Extraction & Prefill Flow
  const executeExtractionFlow = async (sourceFileName?: string) => {
    const progressId = `progress-${Date.now()}`
    setMessages((prev) => [
      ...prev,
      {
        id: progressId,
        sender: 'assistant',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        isProgress: true,
        progressText: 'Extracting deviation fields & grounding citations via LangGraph StateGraph...',
      },
    ])

    try {
      const runRes = await runAiStage({ caseId: caseData.id, stage: 'INTAKE' }).unwrap()
      const draft = runRes.structured_output || {}

      if (draft.field_citations && !draft.is_different_incident) {
        setLocalCitations(draft.field_citations)
      }

      // Preserve existing reviewer overrides
      const currentOverrides = intake?.reviewer_overrides || {}
      if (!draft.is_different_incident) setFormData((prev) => ({
        ...prev,
        title: 'title' in currentOverrides ? prev.title : draft.title || prev.title,
        deviation_ref:
          'deviation_ref' in currentOverrides ? prev.deviation_ref : draft.deviation_ref || prev.deviation_ref,
        batch_numbers:
          'batch_numbers' in currentOverrides
            ? prev.batch_numbers
            : (draft.batch_numbers || []).join(', ') || prev.batch_numbers,
        equipment_id:
          'equipment_id' in currentOverrides ? prev.equipment_id : draft.equipment_id || prev.equipment_id,
        observed_condition:
          'observed_condition' in currentOverrides
            ? prev.observed_condition
            : draft.observed_condition || prev.observed_condition,
        expected_condition:
          'expected_condition' in currentOverrides
            ? prev.expected_condition
            : draft.expected_condition || prev.expected_condition,
        problem_statement:
          'problem_statement' in currentOverrides
            ? prev.problem_statement
            : draft.problem_statement || prev.problem_statement,
        reporting_area:
          'reporting_area' in currentOverrides ? prev.reporting_area : draft.reporting_area || prev.reporting_area,
        product_name:
          'product_name' in currentOverrides ? prev.product_name : draft.product_name || prev.product_name,
        manufacturing_step:
          'manufacturing_step' in currentOverrides
            ? prev.manufacturing_step
            : draft.manufacturing_step || prev.manufacturing_step,
        impact_scope:
          'impact_scope' in currentOverrides ? prev.impact_scope : draft.impact_scope || prev.impact_scope,
        immediate_containment:
          'immediate_containment' in currentOverrides
            ? prev.immediate_containment
            : draft.immediate_containment || prev.immediate_containment,
      }))

      // Remove progress message and add structured result message
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== progressId),
        {
          id: `res-${Date.now()}`,
          sender: 'assistant',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          text: draft.is_different_incident
            ? '⚠️ Potential disparate incident document detected.'
            : sourceFileName
            ? `Deviation report "${sourceFileName}" analyzed. Review the source-linked draft before confirming it.`
            : `Deviation report analyzed. Review the source-linked draft before confirming it.`,
          extractionSummary: {
            model: runRes.model_name || 'openai/gpt-oss-20b',
            isMock: runRes.model_name === 'deterministic-mock-v1',
            fieldsCount: Object.keys(draft).filter((k) => draft[k] && k !== 'field_citations').length,
            citationsCount: Object.keys(draft.field_citations || {}).length,
            differentIncident: draft.is_different_incident || false,
            conflictReason: draft.conflict_reason,
            missingInfo: draft.missing_information,
          },
        },
      ])
    } catch (err: any) {
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== progressId),
        {
          id: `err-${Date.now()}`,
          sender: 'assistant',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          text: `Extraction error: ${err?.data?.detail || 'Failed to extract draft via AI.'}`,
        },
      ])
    }
  }

  // Execute Follow-up Correction (Patch) Flow
  const executeCorrectionFlow = async (promptText: string) => {
    const progressId = `progress-${Date.now()}`
    setMessages((prev) => [
      ...prev,
      {
        id: progressId,
        sender: 'assistant',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        isProgress: true,
        progressText: 'Analyzing reviewer correction & formulating patch proposal...',
      },
    ])

    try {
      const res = await runAiStage({
        caseId: caseData.id,
        stage: 'PATCH',
        followUpPrompt: promptText,
      }).unwrap()

      const patch = res.structured_output

      setMessages((prev) => [
        ...prev.filter((m) => m.id !== progressId),
        {
          id: `patch-${Date.now()}`,
          sender: 'assistant',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          text: 'I analyzed your correction and prepared the following proposed patch for the deviation draft:',
          patchProposal: patch,
        },
      ])
    } catch (err: any) {
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== progressId),
        {
          id: `err-${Date.now()}`,
          sender: 'assistant',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          text: `Correction analysis failed: ${err?.data?.detail || 'Unable to generate patch proposal.'}`,
        },
      ])
    }
  }

  // Apply Proposed Patch from Chat Card
  const handleApplyChatPatch = async (patch: any) => {
    if (!patch?.patch_fields) return
    try {
      await applyPatch({
        caseId: caseData.id,
        patchFields: patch.patch_fields,
        explanation: patch.explanation,
      }).unwrap()

      const patchFields = patch.patch_fields
      setFormData((prev) => {
        const next = { ...prev }
        for (const [k, v] of Object.entries(patchFields)) {
          if (k === 'batch_numbers') {
            next.batch_numbers = Array.isArray(v) ? v.join(', ') : String(v)
          } else if (k in next) {
            ;(next as any)[k] = String(v)
          }
        }
        return next
      })

      // Add confirmation message to chat
      setMessages((prev) => [
        ...prev,
        {
          id: `patch-applied-${Date.now()}`,
          sender: 'assistant',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          text: `Applied correction to draft: "${patch.explanation}". Reviewer override recorded in audit history.`,
        },
      ])
      setStatusMessage('Reviewer correction patch applied to draft.')
    } catch (err: any) {
      setErrorMessage(err?.data?.detail || 'Failed to apply patch.')
    }
  }

  // Unified Send Handler in Composer
  const handleComposerSend = async () => {
    const text = composerText.trim()
    const file = stagedFile

    if (!text && !file) return

    // Clear composer immediately
    setComposerText('')
    setStagedFile(null)
    if (fileInputRef.current) fileInputRef.current.value = ''

    // Post user message in chat
    const userMsgId = `user-${Date.now()}`
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

    if (file) {
      setMessages((prev) => [
        ...prev,
        {
          id: userMsgId,
          sender: 'user',
          timestamp: timeStr,
          text: text || undefined,
          fileName: file.name,
          fileSize: `${(file.size / 1024).toFixed(1)} KB`,
        },
      ])

      // Upload file then extract
      try {
        const form = new FormData()
        form.append('file', file)
        await uploadSource({ caseId: caseData.id, formData: form }).unwrap()
        await executeExtractionFlow(file.name)
      } catch (err: any) {
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            sender: 'assistant',
            timestamp: timeStr,
            text: `File upload rejected: ${err?.data?.detail || 'Unsupported or invalid file.'}`,
          },
        ])
      }
      return
    }

    // Text-only submission:
    setMessages((prev) => [
      ...prev,
      {
        id: userMsgId,
        sender: 'user',
        timestamp: timeStr,
        text,
      },
    ])

    // Determine intent:
    // If text looks like a correction instruction ("change", "update", "set", "replace", "correct", etc.):
    const isCorrection =
      /^(please\s+)?(change|update|set|replace|correct|modify|reassign|edit|fix)\b/i.test(text.trim()) ||
      /\b(correct|change|update|replace)\s+(the\s+)?(batch|equipment|step|product|title|severity|scope|quantity)\b/i.test(text)

    if (isCorrection) {
      await executeCorrectionFlow(text)
    } else {
      // Ingest text note then run extraction & prefill
      try {
        const form = new FormData()
        form.append('paste_content', text)
        form.append('filename', 'copilot_submitted_notes.txt')
        await uploadSource({ caseId: caseData.id, formData: form }).unwrap()
        await executeExtractionFlow('copilot_submitted_notes.txt')
      } catch (err: any) {
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            sender: 'assistant',
            timestamp: timeStr,
            text: `Ingestion failed: ${err?.data?.detail || 'Could not ingest text note.'}`,
          },
        ])
      }
    }
  }

  // Handle file selection from paperclip
  const handleFilePicked = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      setStagedFile(file)
    }
  }

  // Citation inspection triggered from form badge
  const handleInspectCitation = (fieldName: string, passageId: string) => {
    setHighlightedPassageId(passageId)
    const ev = caseData.evidence?.find((e) => e.passage?.id === passageId)
    const passage = ev?.passage

    if (passage) {
      // Post citation inspection card into chat feed
      setMessages((prev) => [
        ...prev,
        {
          id: `cite-${Date.now()}`,
          sender: 'assistant',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          text: `Grounded Source Passage for "${fieldName.replace(/_/g, ' ')}":`,
          citationInspection: {
            passageIndex: passage.passage_index,
            pageNumber: passage.page_number,
            startLine: passage.start_line,
            endLine: passage.end_line,
            textContent: passage.text_content,
            qualificationStatus: ev.qualification_status,
          },
        },
      ])
    }
  }

  const isConfirmed = caseData.status !== 'DRAFT'
  const citations = { ...(intake?.field_citations || {}), ...localCitations }
  const overrides = intake?.reviewer_overrides || {}

  // Helper to render field citation badge
  const renderCitationBadge = (fieldName: string) => {
    const citedPassageId = citations[fieldName]
    const isOverridden = fieldName in overrides
    return (
      <div style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', marginLeft: '0.5rem' }}>
        {citedPassageId && (
          <button
            type="button"
            data-testid={`citation-pill-${fieldName}`}
            onClick={() => handleInspectCitation(fieldName, citedPassageId)}
            style={{
              fontSize: '0.7rem',
              padding: '0.1rem 0.45rem',
              borderRadius: '4px',
              backgroundColor: highlightedPassageId === citedPassageId ? '#0284c7' : '#e0f2fe',
              color: highlightedPassageId === citedPassageId ? '#ffffff' : '#0369a1',
              border: 'none',
              cursor: 'pointer',
              fontWeight: 600,
            }}
            title="Inspect cited source passage in Copilot"
          >
            Source Citation
          </button>
        )}
        {isOverridden && (
          <span
            style={{
              fontSize: '0.65rem',
              padding: '0.1rem 0.35rem',
              borderRadius: '3px',
              backgroundColor: '#fef3c7',
              color: '#92400e',
              fontWeight: 600,
            }}
            title="Reviewer manual edit - preserved across AI re-extraction"
          >
            Reviewer Override
          </span>
        )}
      </div>
    )
  }

  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'minmax(500px, 1.25fr) minmax(420px, 1fr)',
        gap: '1.5rem',
        padding: '1.5rem',
        maxWidth: '1750px',
        margin: '0 auto',
      }}
      className="intake-grid-layout"
    >
      {/* ======================================================== */}
      {/* LEFT PANE: Editable API Deviation Form                   */}
      {/* ======================================================== */}
      <div
        style={{
          backgroundColor: '#ffffff',
          borderRadius: '8px',
          border: '1px solid #e2e8f0',
          padding: '1.5rem',
          boxShadow: 'var(--shadow-sm)',
          display: 'flex',
          flexDirection: 'column',
          gap: '1rem',
        }}
      >
        {/* Form Header */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            borderBottom: '1px solid #f1f5f9',
            paddingBottom: '0.75rem',
          }}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <h2 style={{ fontSize: '1.15rem', fontWeight: 700, color: '#0f172a' }}>
                Structured Deviation Intake Draft
              </h2>
              <span
                style={{
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  padding: '0.15rem 0.5rem',
                  borderRadius: '9999px',
                  backgroundColor: isConfirmed ? '#dcfce7' : '#fef3c7',
                  color: isConfirmed ? '#166534' : '#92400e',
                }}
              >
                {caseData.status}
              </span>
            </div>
            <p style={{ fontSize: '0.8125rem', color: '#64748b' }}>
              ICH Q7 §2 / §8 API manufacturing deviation record. Editable fields with citation grounding.
            </p>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            {saveSuccess && (
              <span
                style={{
                  fontSize: '0.8125rem',
                  color: '#16a34a',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.25rem',
                  fontWeight: 600,
                }}
              >
                <CheckCircle2 size={16} /> Saved
              </span>
            )}
            <button
              onClick={handleSaveEdits}
              disabled={isSaving}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                backgroundColor: '#ffffff',
                border: '1px solid #cbd5e1',
                padding: '0.45rem 0.85rem',
                fontSize: '0.8125rem',
                fontWeight: 600,
                color: '#334155',
                cursor: 'pointer',
                borderRadius: '6px',
              }}
            >
              <Save size={15} /> Save Draft
            </button>
            <button
              onClick={handleConfirmIntake}
                disabled={isSaving || isTransitioning || isConfirmed}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                backgroundColor: isConfirmed ? '#94a3b8' : '#15803d',
                border: 'none',
                padding: '0.45rem 0.85rem',
                fontSize: '0.8125rem',
                fontWeight: 600,
                color: '#ffffff',
                cursor: isConfirmed ? 'not-allowed' : 'pointer',
                borderRadius: '6px',
              }}
            >
              <CheckCircle2 size={15} />
              {isConfirmed ? 'Intake Confirmed' : 'Confirm Intake'}
            </button>
          </div>
        </div>

        {/* Status & Error Alerts */}
        {statusMessage && (
          <div
            style={{
              padding: '0.65rem 0.85rem',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              backgroundColor: '#f0fdf4',
              color: '#166534',
              border: '1px solid #bbf7d0',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <span>{statusMessage}</span>
            <button
              onClick={() => setStatusMessage('')}
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'inherit' }}
            >
              <X size={14} />
            </button>
          </div>
        )}

        {errorMessage && (
          <div
            style={{
              padding: '0.65rem 0.85rem',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              backgroundColor: '#fef2f2',
              color: '#991b1b',
              border: '1px solid #fecaca',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <span>{errorMessage}</span>
            <button
              onClick={() => setErrorMessage('')}
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'inherit' }}
            >
              <X size={14} />
            </button>
          </div>
        )}

        {/* Deviation Form Inputs */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1rem' }}>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Deviation Reference {renderCitationBadge('deviation_ref')}
              </label>
              <input
                type="text"
                value={formData.deviation_ref}
                onChange={(e) => handleFieldChange('deviation_ref', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
                className="mono"
              />
            </div>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Deviation Title * {renderCitationBadge('title')}
              </label>
              <input
                type="text"
                value={formData.title}
                onChange={(e) => handleFieldChange('title', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
              />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem' }}>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Event Timestamp (UTC) {renderCitationBadge('event_timestamp')}
              </label>
              <input
                type="text"
                placeholder="e.g. 2026-11-04 14:15:00 UTC"
                value={formData.event_timestamp}
                onChange={(e) => handleFieldChange('event_timestamp', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
                className="mono"
              />
            </div>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Reporting Area / Facility {renderCitationBadge('reporting_area')}
              </label>
              <input
                type="text"
                placeholder="e.g. API Synthesis Bay 2"
                value={formData.reporting_area}
                onChange={(e) => handleFieldChange('reporting_area', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
              />
            </div>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Product / API Name {renderCitationBadge('product_name')}
              </label>
              <input
                type="text"
                placeholder="e.g. Atorvastatin Intermediate"
                value={formData.product_name}
                onChange={(e) => handleFieldChange('product_name', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
              />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem' }}>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Batch / Lot Numbers {renderCitationBadge('batch_numbers')}
              </label>
              <input
                type="text"
                id="batch_numbers"
                data-testid="input-batch_numbers"
                placeholder="e.g. BAT-2026-X88"
                value={formData.batch_numbers}
                onChange={(e) => handleFieldChange('batch_numbers', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
                className="mono"
              />
            </div>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Manufacturing Step {renderCitationBadge('manufacturing_step')}
              </label>
              <input
                type="text"
                placeholder="e.g. Step 4 - Catalytic Coupling"
                value={formData.manufacturing_step}
                onChange={(e) => handleFieldChange('manufacturing_step', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
              />
            </div>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Equipment ID {renderCitationBadge('equipment_id')}
              </label>
              <input
                type="text"
                id="equipment_id"
                data-testid="input-equipment_id"
                placeholder="e.g. Reactor R-102 / CV-102"
                value={formData.equipment_id}
                onChange={(e) => handleFieldChange('equipment_id', e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box' }}
                className="mono"
              />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Expected Condition (Validated Range) {renderCitationBadge('expected_condition')}
              </label>
              <textarea
                rows={3}
                id="expected_condition"
                data-testid="input-expected_condition"
                placeholder="Established validated operating limits..."
                value={formData.expected_condition}
                onChange={(e) => handleFieldChange('expected_condition', e.target.value)}
                style={{ width: '100%', resize: 'vertical', boxSizing: 'border-box' }}
              />
            </div>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Observed Condition (Non-Conformance) {renderCitationBadge('observed_condition')}
              </label>
              <textarea
                rows={3}
                id="observed_condition"
                data-testid="input-observed_condition"
                placeholder="Actual non-conformance observed..."
                value={formData.observed_condition}
                onChange={(e) => handleFieldChange('observed_condition', e.target.value)}
                style={{ width: '100%', resize: 'vertical', boxSizing: 'border-box' }}
              />
            </div>
          </div>

          <div>
            <label
              style={{
                display: 'flex',
                alignItems: 'center',
                fontSize: '0.75rem',
                fontWeight: 600,
                color: '#475569',
                marginBottom: '0.25rem',
              }}
            >
              Problem Statement * (Factual Definition) {renderCitationBadge('problem_statement')}
            </label>
            <textarea
              rows={3}
              placeholder="Factual, concise definition of the non-conformance..."
              value={formData.problem_statement}
              onChange={(e) => handleFieldChange('problem_statement', e.target.value)}
              style={{ width: '100%', resize: 'vertical', borderLeft: '3px solid #0284c7', boxSizing: 'border-box' }}
            />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Impact & Scope Assessment {renderCitationBadge('impact_scope')}
              </label>
              <textarea
                rows={2}
                placeholder="Affected lots, quarantine actions..."
                value={formData.impact_scope}
                onChange={(e) => handleFieldChange('impact_scope', e.target.value)}
                style={{ width: '100%', resize: 'vertical', boxSizing: 'border-box' }}
              />
            </div>
            <div>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  color: '#475569',
                  marginBottom: '0.25rem',
                }}
              >
                Immediate Containment Actions {renderCitationBadge('immediate_containment')}
              </label>
              <textarea
                rows={2}
                placeholder="Immediate actions taken to contain API risk..."
                value={formData.immediate_containment}
                onChange={(e) => handleFieldChange('immediate_containment', e.target.value)}
                style={{ width: '100%', resize: 'vertical', boxSizing: 'border-box' }}
              />
            </div>
          </div>
        </div>
      </div>

      {/* ======================================================== */}
      {/* RIGHT PANE: AI Quality Copilot Conversation Panel        */}
      {/* ======================================================== */}
      <div
        style={{
          backgroundColor: '#ffffff',
          borderRadius: '8px',
          border: '1px solid #e2e8f0',
          boxShadow: 'var(--shadow-sm)',
          display: 'flex',
          flexDirection: 'column',
          height: 'calc(100vh - 150px)',
          minHeight: '620px',
          position: 'sticky',
          top: '1.5rem',
        }}
        data-testid="copilot-panel"
      >
        {/* Copilot Header */}
        <div
          style={{
            padding: '1rem 1.25rem',
            borderBottom: '1px solid #e2e8f0',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            backgroundColor: '#f8fafc',
            borderTopLeftRadius: '8px',
            borderTopRightRadius: '8px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div
              style={{
                backgroundColor: '#e0f2fe',
                color: '#0284c7',
                padding: '0.35rem',
                borderRadius: '6px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Sparkles size={18} />
            </div>
            <div>
              <h3 style={{ fontSize: '0.9375rem', fontWeight: 700, color: '#0f172a', margin: 0 }}>
                AI Quality Copilot
              </h3>
              <span style={{ fontSize: '0.7rem', color: '#64748b' }}>
                API Deviation Extraction & Grounding
              </span>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span
              style={{
                fontSize: '0.7rem',
                fontWeight: 600,
                padding: '0.2rem 0.5rem',
                borderRadius: '9999px',
                backgroundColor: '#eff6ff',
                color: '#1d4ed8',
                border: '1px solid #bfdbfe',
              }}
            >
              Groq LangGraph
            </span>
            <button
              onClick={() => executeExtractionFlow()}
              disabled={isExtracting}
              title="Re-extract draft from ingested sources"
              style={{
                background: 'none',
                border: '1px solid #cbd5e1',
                borderRadius: '4px',
                padding: '0.25rem 0.45rem',
                fontSize: '0.7rem',
                color: '#475569',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '0.25rem',
              }}
            >
              <RefreshCw size={12} className={isExtracting ? 'animate-spin' : ''} />
              Re-extract
            </button>
          </div>
        </div>

        {/* Conversation Feed */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: '1.25rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '1rem',
          }}
        >
          {messages.map((msg) => (
            <div
              key={msg.id}
              style={{
                display: 'flex',
                gap: '0.75rem',
                alignItems: 'flex-start',
                flexDirection: msg.sender === 'user' ? 'row-reverse' : 'row',
              }}
            >
              {/* Avatar */}
              <div
                style={{
                  width: '30px',
                  height: '30px',
                  borderRadius: '50%',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: msg.sender === 'user' ? '#0284c7' : '#f1f5f9',
                  color: msg.sender === 'user' ? '#ffffff' : '#475569',
                  flexShrink: 0,
                  marginTop: '0.1rem',
                }}
              >
                {msg.sender === 'user' ? <User size={16} /> : <Bot size={16} />}
              </div>

              {/* Message Body */}
              <div
                style={{
                  maxWidth: '85%',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.4rem',
                  alignItems: msg.sender === 'user' ? 'flex-end' : 'flex-start',
                }}
              >
                <div
                  style={{
                    backgroundColor: msg.sender === 'user' ? '#0284c7' : '#f8fafc',
                    color: msg.sender === 'user' ? '#ffffff' : '#1e293b',
                    padding: '0.75rem 1rem',
                    borderRadius: '8px',
                    border: msg.sender === 'user' ? 'none' : '1px solid #e2e8f0',
                    fontSize: '0.8125rem',
                    lineHeight: 1.45,
                    boxShadow: 'var(--shadow-sm)',
                  }}
                >
                  {/* File Attachment Card in User Message */}
                  {msg.fileName && (
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.5rem',
                        backgroundColor: 'rgba(255, 255, 255, 0.2)',
                        padding: '0.4rem 0.6rem',
                        borderRadius: '4px',
                        marginBottom: msg.text ? '0.4rem' : '0',
                        fontSize: '0.75rem',
                      }}
                    >
                      <FileText size={16} />
                      <span style={{ fontWeight: 600 }}>{msg.fileName}</span>
                      {msg.fileSize && <span style={{ opacity: 0.8 }}>({msg.fileSize})</span>}
                    </div>
                  )}

                  {/* Progress Indicator */}
                  {msg.isProgress && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#0284c7' }}>
                      <RefreshCw size={14} className="animate-spin" />
                      <span>{msg.progressText}</span>
                    </div>
                  )}

                  {/* Plain Text Content */}
                  {msg.text && <div>{msg.text}</div>}

                  {/* Extraction Summary Card */}
                  {msg.extractionSummary && (
                    <div
                      style={{
                        marginTop: '0.6rem',
                        padding: '0.65rem',
                        backgroundColor: '#ffffff',
                        border: '1px solid #cbd5e1',
                        borderRadius: '6px',
                        fontSize: '0.75rem',
                      }}
                    >
                      {msg.extractionSummary.differentIncident && (
                        <div
                          style={{
                            padding: '0.5rem',
                            backgroundColor: '#fef2f2',
                            border: '1px solid #fecaca',
                            borderRadius: '4px',
                            color: '#991b1b',
                            marginBottom: '0.5rem',
                            display: 'flex',
                            gap: '0.4rem',
                            alignItems: 'flex-start',
                          }}
                        >
                          <ShieldAlert size={16} color="#dc2626" style={{ flexShrink: 0, marginTop: '0.1rem' }} />
                          <div>
                            <strong>Disparate Equipment Safeguard:</strong> {msg.extractionSummary.conflictReason}
                          </div>
                        </div>
                      )}

                      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.4rem' }}>
                        <span
                          style={{
                            backgroundColor: '#f1f5f9',
                            padding: '0.15rem 0.4rem',
                            borderRadius: '3px',
                            fontWeight: 600,
                          }}
                        >
                          Engine: {msg.extractionSummary.model}
                          {msg.extractionSummary.isMock ? ' (Mock)' : ''}
                        </span>
                        <span
                          style={{
                            backgroundColor: '#dcfce7',
                            color: '#15803d',
                            padding: '0.15rem 0.4rem',
                            borderRadius: '3px',
                            fontWeight: 600,
                          }}
                        >
                          ✓ {msg.extractionSummary.fieldsCount} Fields Populated
                        </span>
                        <span
                          style={{
                            backgroundColor: '#e0f2fe',
                            color: '#0369a1',
                            padding: '0.15rem 0.4rem',
                            borderRadius: '3px',
                            fontWeight: 600,
                          }}
                        >
                          ⚓ {msg.extractionSummary.citationsCount} Citations Linked
                        </span>
                      </div>

                      {msg.extractionSummary.missingInfo && msg.extractionSummary.missingInfo.length > 0 && (
                        <div style={{ color: '#64748b', fontSize: '0.7rem' }}>
                          <strong>Missing Info:</strong> {msg.extractionSummary.missingInfo.join('; ')}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Patch Proposal Diff Card */}
                  {msg.patchProposal && (
                    <div
                      style={{
                        marginTop: '0.6rem',
                        padding: '0.65rem',
                        backgroundColor: '#ffffff',
                        border: '1px solid #86efac',
                        borderRadius: '6px',
                        fontSize: '0.75rem',
                      }}
                    >
                      <div style={{ fontWeight: 600, color: '#166534', marginBottom: '0.25rem' }}>
                        Proposed Deviation Corrections:
                      </div>
                      <div style={{ color: '#475569', marginBottom: '0.5rem', fontStyle: 'italic' }}>
                        "{msg.patchProposal.explanation}"
                      </div>

                      {/* Side by side diff table */}
                      <table style={{ width: '100%', borderCollapse: 'collapse', marginBottom: '0.5rem', fontSize: '0.72rem' }}>
                        <thead>
                          <tr style={{ backgroundColor: '#f8fafc', borderBottom: '1px solid #e2e8f0' }}>
                            <th style={{ padding: '0.3rem', textAlign: 'left' }}>Field</th>
                            <th style={{ padding: '0.3rem', textAlign: 'left' }}>Current Value</th>
                            <th style={{ padding: '0.3rem', textAlign: 'left', color: '#15803d' }}>Proposed Value</th>
                          </tr>
                        </thead>
                        <tbody>
                          {Object.entries(msg.patchProposal.patch_fields).map(([k, v]) => (
                            <tr key={k} style={{ borderBottom: '1px solid #f1f5f9' }}>
                              <td style={{ padding: '0.3rem', fontWeight: 600 }} className="mono">
                                {k}
                              </td>
                              <td style={{ padding: '0.3rem', color: '#64748b' }}>
                                {(formData as any)[k] || 'null'}
                              </td>
                              <td style={{ padding: '0.3rem', color: '#15803d', fontWeight: 600 }}>
                                {Array.isArray(v) ? v.join(', ') : String(v)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>

                      <div style={{ display: 'flex', gap: '0.4rem', justifyContent: 'flex-end' }}>
                        <button
                          onClick={() => handleApplyChatPatch(msg.patchProposal)}
                          disabled={isApplyingPatch}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.25rem',
                            backgroundColor: '#15803d',
                            color: '#ffffff',
                            border: 'none',
                            padding: '0.35rem 0.65rem',
                            borderRadius: '4px',
                            fontWeight: 600,
                            cursor: 'pointer',
                            fontSize: '0.72rem',
                          }}
                        >
                          <Check size={12} /> Apply Changes
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Citation Inspection Card */}
                  {msg.citationInspection && (
                    <div
                      style={{
                        marginTop: '0.5rem',
                        padding: '0.65rem',
                        backgroundColor: '#ffffff',
                        border: '1px solid #bae6fd',
                        borderRadius: '6px',
                        fontSize: '0.75rem',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.3rem' }}>
                        <span style={{ fontWeight: 700, color: '#0369a1' }} className="mono">
                          Passage #{msg.citationInspection.passageIndex}
                        </span>
                        <span style={{ fontSize: '0.7rem', color: '#64748b' }}>
                          {msg.citationInspection.pageNumber
                            ? `Page ${msg.citationInspection.pageNumber}`
                            : msg.citationInspection.startLine
                            ? `Lines ${msg.citationInspection.startLine}-${msg.citationInspection.endLine}`
                            : 'Text Excerpt'}
                        </span>
                      </div>
                      <div
                        style={{
                          color: '#334155',
                          fontStyle: 'italic',
                          lineHeight: 1.45,
                          backgroundColor: '#f0f9ff',
                          padding: '0.4rem',
                          borderRadius: '4px',
                        }}
                      >
                        "{msg.citationInspection.textContent}"
                      </div>
                    </div>
                  )}
                </div>

                {/* Message Timestamp */}
                <span style={{ fontSize: '0.65rem', color: '#94a3b8', padding: '0 0.2rem' }}>
                  {msg.timestamp}
                </span>
              </div>
            </div>
          ))}
          <div ref={chatBottomRef} />
        </div>

        {/* Quick Suggestion Pills */}
        <div
          style={{
            padding: '0.4rem 1.25rem',
            borderTop: '1px solid #f1f5f9',
            backgroundColor: '#ffffff',
            display: 'flex',
            gap: '0.4rem',
            overflowX: 'auto',
          }}
        >
          <button
            type="button"
            onClick={() =>
              setComposerText(
                'LOG ENTRY: Cooling valve CV-102 seized at 20% travel causing reactor temperature excursion to 42.5C during active coupling of batch BAT-2026-X88.'
              )
            }
            style={{
              fontSize: '0.7rem',
              padding: '0.2rem 0.5rem',
              borderRadius: '9999px',
              border: '1px solid #e2e8f0',
              backgroundColor: '#f8fafc',
              color: '#475569',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            📋 Paste Sample Log
          </button>
          <button
            type="button"
            onClick={() => setComposerText('Change batch to BAT-2026-X89 and reduce affected quantity to 150 kg')}
            style={{
              fontSize: '0.7rem',
              padding: '0.2rem 0.5rem',
              borderRadius: '9999px',
              border: '1px solid #e2e8f0',
              backgroundColor: '#f8fafc',
              color: '#475569',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            ✏️ Correction: Batch to X89
          </button>
          <button
            type="button"
            onClick={() => executeExtractionFlow()}
            disabled={isExtracting}
            style={{
              fontSize: '0.7rem',
              padding: '0.2rem 0.5rem',
              borderRadius: '9999px',
              border: '1px solid #e2e8f0',
              backgroundColor: '#f8fafc',
              color: '#0284c7',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            ⚡ Extract & Prefill
          </button>
        </div>

        {/* Bottom Composer Box */}
        <div
          style={{
            padding: '0.75rem 1.25rem',
            borderTop: '1px solid #e2e8f0',
            backgroundColor: '#f8fafc',
            borderBottomLeftRadius: '8px',
            borderBottomRightRadius: '8px',
          }}
        >
          {/* Staged file banner */}
          {stagedFile && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '0.35rem 0.65rem',
                backgroundColor: '#e0f2fe',
                borderRadius: '4px',
                marginBottom: '0.5rem',
                fontSize: '0.75rem',
                color: '#0369a1',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <FileText size={14} />
                <span style={{ fontWeight: 600 }}>{stagedFile.name}</span>
                <span>({(stagedFile.size / 1024).toFixed(1)} KB)</span>
              </div>
              <button
                type="button"
                onClick={() => setStagedFile(null)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#0369a1' }}
              >
                <X size={14} />
              </button>
            </div>
          )}

          {/* Composer Input Bar */}
          <div
            style={{
              display: 'flex',
              gap: '0.5rem',
              alignItems: 'flex-end',
              backgroundColor: '#ffffff',
              border: '1px solid #cbd5e1',
              borderRadius: '8px',
              padding: '0.4rem 0.6rem',
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            {/* Hidden File Picker */}
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.eml,.txt"
              onChange={handleFilePicked}
              style={{ display: 'none' }}
              id="copilot-file-picker"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              title="Attach PDF, .eml, or text deviation record"
              aria-label="Attach File"
              style={{
                background: 'none',
                border: 'none',
                color: stagedFile ? '#0284c7' : '#64748b',
                cursor: 'pointer',
                padding: '0.4rem',
                borderRadius: '4px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Paperclip size={18} />
            </button>

            {/* Textarea */}
            <textarea
              rows={2}
              value={composerText}
              onChange={(e) => setComposerText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  handleComposerSend()
                }
              }}
              placeholder="Paste deviation notes, ask for corrections (e.g. 'Change batch to...'), or attach reports..."
              style={{
                flex: 1,
                border: 'none',
                outline: 'none',
                resize: 'none',
                fontSize: '0.8125rem',
                fontFamily: 'inherit',
                lineHeight: 1.4,
                padding: '0.2rem',
                boxSizing: 'border-box',
              }}
            />

            {/* Send Button */}
            <button
              type="button"
              onClick={handleComposerSend}
              disabled={(!composerText.trim() && !stagedFile) || isExtracting || isUploading || isApplyingPatch}
              aria-label="Send Message"
              style={{
                backgroundColor:
                  (!composerText.trim() && !stagedFile) || isExtracting || isUploading
                    ? '#cbd5e1'
                    : '#0284c7',
                color: '#ffffff',
                border: 'none',
                borderRadius: '6px',
                padding: '0.45rem 0.65rem',
                cursor:
                  (!composerText.trim() && !stagedFile) || isExtracting || isUploading
                    ? 'not-allowed'
                    : 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                transition: 'background-color 0.15s ease',
              }}
            >
              <Send size={16} />
            </button>
          </div>
          <div style={{ fontSize: '0.68rem', color: '#94a3b8', marginTop: '0.35rem', textAlign: 'center' }}>
            Press Enter to send. Supports attachments, raw handover notes, and conversational batch/field corrections.
          </div>
        </div>
      </div>
    </div>
  )
}
