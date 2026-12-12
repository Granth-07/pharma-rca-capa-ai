import React, { useState } from 'react'
import {
  useGetHypothesesQuery,
  useGetEvidenceQuery,
  useRunAiStageMutation,
  useConfirmCauseMutation,
  useMarkInconclusiveMutation,
  useLinkEvidenceMutation,
  useUnlinkEvidenceMutation,
  Case,
  Hypothesis
} from '../store/api.ts'
import {
  Sparkles,
  CheckCircle,
  AlertTriangle,
  Link as LinkIcon,
  Trash2,
  List,
  Eye
} from 'lucide-react'

interface RcaScreenProps {
  caseData: Case
}

export const RcaScreen: React.FC<RcaScreenProps> = ({ caseData }) => {
  const { data: hypotheses = [], refetch } = useGetHypothesesQuery(caseData.id)
  const { data: evidenceList = [] } = useGetEvidenceQuery(caseData.id)

  const [runAiStage, { isLoading: isGeneratingRca }] = useRunAiStageMutation()
  const [confirmCause, { isLoading: isConfirming }] = useConfirmCauseMutation()
  const [markInconclusive, { isLoading: isInconcluding }] = useMarkInconclusiveMutation()
  const [unlinkEvidence] = useUnlinkEvidenceMutation()
  const [linkEvidence] = useLinkEvidenceMutation()

  // View state
  const [methodTab, setMethodTab] = useState<'FIVE_WHYS' | 'FISHBONE'>('FIVE_WHYS')
  const [fishboneViewMode, setFishboneViewMode] = useState<'DIAGRAM' | 'ACCESSIBLE_LIST'>('DIAGRAM')
  const [selectedHypothesisId, setSelectedHypothesisId] = useState<string | null>(null)

  // Confirmation Modal State
  const [confirmingHypo, setConfirmingHypo] = useState<Hypothesis | null>(null)
  const [isPrimaryCause, setIsPrimaryCause] = useState<boolean>(true)
  const [confirmationRationale, setConfirmationRationale] = useState<string>('')
  const [contradictionDisposition, setContradictionDisposition] = useState<string>('')
  const [confirmationError, setConfirmationError] = useState<string | null>(null)

  // Inconclusive Modal State
  const [showInconclusiveModal, setShowInconclusiveModal] = useState<boolean>(false)
  const [inconclusiveRationale, setInconclusiveRationale] = useState<string>('')
  const [containmentPlan, setContainmentPlan] = useState<string>('')
  const [inconclusiveError, setInconclusiveError] = useState<string | null>(null)

  // Link Evidence Modal inside RCA
  const [linkingToHypoId, setLinkingToHypoId] = useState<string | null>(null)
  const [selectedPassageId, setSelectedPassageId] = useState<string>('')
  const [selectedLinkType, setSelectedLinkType] = useState<'SUPPORTS' | 'CONTRADICTS' | 'CONTEXTUAL'>('SUPPORTS')

  // Generation status message
  const [aiGenMessage, setAiGenMessage] = useState<string | null>(null)

  const fiveWhys = hypotheses.filter(h => h.method === 'FIVE_WHYS').sort((a, b) => a.order_index - b.order_index)
  const fishbone = hypotheses.filter(h => h.method === 'FISHBONE')

  const confirmedPrimary = hypotheses.find(h => h.status === 'CONFIRMED' && h.is_primary_cause)
  const needsReReviewList = hypotheses.filter(h => h.needs_re_review)

  const handleGenerateRca = async () => {
    try {
      setAiGenMessage('Running LangGraph RCA generation node...')
      const res = await runAiStage({ caseId: caseData.id, stage: 'RCA' }).unwrap()
      setAiGenMessage(`Generated RCA proposal using ${res.model_name || 'deterministic-mock-v1'}`)
      refetch()
    } catch (err: any) {
      alert(`AI RCA generation failed: ${err?.data?.detail || err.message}`)
      setAiGenMessage(null)
    }
  }

  const handleOpenConfirmModal = (hypo: Hypothesis, primary: boolean) => {
    setConfirmingHypo(hypo)
    setIsPrimaryCause(primary)
    setConfirmationRationale(hypo.rationale || '')
    setContradictionDisposition('')
    setConfirmationError(null)
  }

  const handleExecuteConfirmation = async () => {
    if (!confirmingHypo) return

    // Quick client-side validation for friendly UI feedback
    const qualifiedSupporting = confirmingHypo.evidence_links.filter(
      l => l.link_type === 'SUPPORTS' && l.qualification_status === 'QUALIFIED'
    )
    if (qualifiedSupporting.length === 0) {
      setConfirmationError('Validation Blocked: Confirmation requires at least one QUALIFIED supporting record linked to this cause. Current evidence is pending or excluded.')
      return
    }

    if (!confirmationRationale.trim()) {
      setConfirmationError('Validation Blocked: A documented reviewer rationale is mandatory.')
      return
    }

    const hasContradictions = confirmingHypo.evidence_links.some(l => l.link_type === 'CONTRADICTS')
    if (hasContradictions && !contradictionDisposition.trim() && !confirmationRationale.toLowerCase().includes('contradict')) {
      setConfirmationError('Validation Blocked: This hypothesis contains contradictory evidence. You must explicitly address the contradiction in the disposition field.')
      return
    }

    try {
      await confirmCause({
        caseId: caseData.id,
        hypothesisId: confirmingHypo.id,
        isPrimaryCause,
        rationale: confirmationRationale.trim(),
        contradictionDisposition: contradictionDisposition.trim() || undefined
      }).unwrap()

      setConfirmingHypo(null)
      refetch()
    } catch (err: any) {
      setConfirmationError(err?.data?.detail || 'Server validation rejected confirmation.')
    }
  }

  const handleExecuteInconclusive = async () => {
    if (!inconclusiveRationale.trim()) {
      setInconclusiveError('A documented rationale explaining why the cause cannot be determined is required.')
      return
    }

    try {
      await markInconclusive({
        caseId: caseData.id,
        rationale: inconclusiveRationale.trim(),
        containmentVerificationPlan: containmentPlan.trim() || undefined
      }).unwrap()

      setShowInconclusiveModal(false)
      refetch()
    } catch (err: any) {
      setInconclusiveError(err?.data?.detail || 'Failed to record inconclusive determination.')
    }
  }

  const handleAddLink = async () => {
    if (!linkingToHypoId || !selectedPassageId) return
    try {
      await linkEvidence({
        caseId: caseData.id,
        hypothesisId: linkingToHypoId,
        passageId: selectedPassageId,
        linkType: selectedLinkType
      }).unwrap()
      setLinkingToHypoId(null)
      refetch()
    } catch (err: any) {
      alert(`Error linking evidence: ${err?.data?.detail || err.message}`)
    }
  }

  const handleUnlink = async (hypoId: string, linkId: string) => {
    try {
      await unlinkEvidence({ caseId: caseData.id, hypothesisId: hypoId, linkId }).unwrap()
      refetch()
    } catch (err: any) {
      alert(`Error unlinking evidence: ${err?.data?.detail || err.message}`)
    }
  }

  const FISHBONE_CATEGORIES = [
    { key: 'PEOPLE', label: 'People / Operators', color: '#6366f1' },
    { key: 'METHODS', label: 'Methods / Procedures', color: '#0ea5e9' },
    { key: 'MACHINES', label: 'Machines / Equipment', color: '#10b981' },
    { key: 'MATERIALS', label: 'Materials / Utilities', color: '#f59e0b' },
    { key: 'MEASUREMENT', label: 'Measurement / Sensors', color: '#ec4899' },
    { key: 'ENVIRONMENT', label: 'Environment / Facility', color: '#8b5cf6' }
  ]

  return (
    <div style={{ maxWidth: '1240px', margin: '1.5rem auto', padding: '0 1.5rem' }}>
      {/* Re-Review Alert Banner if Evidence was Reopened */}
      {needsReReviewList.length > 0 && (
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
          backgroundColor: '#fffbeb',
          border: '1px solid #fcd34d',
          borderRadius: '8px',
          padding: '1rem',
          marginBottom: '1.5rem',
          color: '#92400e'
        }}>
          <AlertTriangle size={24} style={{ flexShrink: 0, color: '#d97706' }} />
          <div>
            <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>
              Re-Review Required: Evidence Qualification Modified After Review
            </div>
            <div style={{ fontSize: '0.8125rem', marginTop: '0.2rem' }}>
              One or more evidence assessments linked to confirmed conclusions were re-qualified or excluded. Reviewers must re-evaluate affected hypotheses:
              {' '}<strong>{needsReReviewList.map(h => h.statement.slice(0, 45) + '...').join(' | ')}</strong>
            </div>
          </div>
        </div>
      )}

      {/* Top Header & Actions */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'flex-start',
        marginBottom: '1.5rem',
        paddingBottom: '1rem',
        borderBottom: '1px solid #e2e8f0'
      }}>
        <div>
          <h2 style={{ fontSize: '1.35rem', fontWeight: 700, color: '#0f172a', margin: '0 0 0.25rem 0' }}>
            Root Cause Analysis (RCA) Workspace
          </h2>
          <p style={{ color: '#64748b', fontSize: '0.875rem', margin: 0 }}>
            Confirmed Problem: <strong>"{caseData.intake?.problem_statement || 'Non-conformance under investigation'}"</strong>
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          <button
            onClick={handleGenerateRca}
            disabled={isGeneratingRca}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              padding: '0.5rem 1rem',
              backgroundColor: '#4338ca',
              color: '#ffffff',
              border: 'none',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: isGeneratingRca ? 'not-allowed' : 'pointer',
              boxShadow: '0 1px 2px rgba(0,0,0,0.05)'
            }}
          >
            <Sparkles size={16} />
            {isGeneratingRca ? 'Drafting with LangGraph...' : 'Draft RCA Proposals (AI)'}
          </button>

          <button
            onClick={() => setShowInconclusiveModal(true)}
            style={{
              padding: '0.5rem 0.9rem',
              backgroundColor: '#f1f5f9',
              color: '#475569',
              border: '1px solid #cbd5e1',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            Mark Inconclusive
          </button>
        </div>
      </div>

      {/* AI Run Labeled Mock Notice */}
      {aiGenMessage && (
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.5rem',
          backgroundColor: '#eff6ff',
          border: '1px solid #bfdbfe',
          borderRadius: '6px',
          padding: '0.65rem 1rem',
          marginBottom: '1rem',
          fontSize: '0.8125rem',
          color: '#1e40af'
        }}>
          <Sparkles size={16} />
          <span>{aiGenMessage}</span>
        </div>
      )}

      {/* Confirmed Primary Cause Banner */}
      {confirmedPrimary && (
        <div style={{
          backgroundColor: '#f0fdf4',
          border: '1px solid #86efac',
          borderRadius: '8px',
          padding: '1rem 1.25rem',
          marginBottom: '1.5rem',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center'
        }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#166534', fontWeight: 700, fontSize: '0.875rem' }}>
              <CheckCircle size={18} /> CONFIRMED PRIMARY CAUSE
            </div>
            <div style={{ fontSize: '0.95rem', fontWeight: 600, color: '#14532d', marginTop: '0.25rem' }}>
              {confirmedPrimary.statement}
            </div>
            <div style={{ fontSize: '0.8125rem', color: '#166534', marginTop: '0.35rem' }}>
              <strong>Reviewer Rationale:</strong> {confirmedPrimary.rationale}
            </div>
          </div>
          <span style={{ fontSize: '0.75rem', fontWeight: 700, padding: '0.3rem 0.75rem', borderRadius: '9999px', backgroundColor: '#bbf7d0', color: '#14532d' }}>
            RCA REVIEWED
          </span>
        </div>
      )}

      {/* Methodology Tab Navigation */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        borderBottom: '2px solid #e2e8f0',
        marginBottom: '1.5rem'
      }}>
        <div style={{ display: 'flex', gap: '1rem' }}>
          <button
            onClick={() => setMethodTab('FIVE_WHYS')}
            style={{
              padding: '0.6rem 1.25rem',
              fontSize: '0.875rem',
              fontWeight: 700,
              border: 'none',
              background: 'transparent',
              color: methodTab === 'FIVE_WHYS' ? '#0284c7' : '#64748b',
              borderBottom: methodTab === 'FIVE_WHYS' ? '2px solid #0284c7' : '2px solid transparent',
              cursor: 'pointer',
              marginBottom: '-2px'
            }}
          >
            5 Whys Method ({fiveWhys.length} Steps)
          </button>

          <button
            onClick={() => setMethodTab('FISHBONE')}
            style={{
              padding: '0.6rem 1.25rem',
              fontSize: '0.875rem',
              fontWeight: 700,
              border: 'none',
              background: 'transparent',
              color: methodTab === 'FISHBONE' ? '#0284c7' : '#64748b',
              borderBottom: methodTab === 'FISHBONE' ? '2px solid #0284c7' : '2px solid transparent',
              cursor: 'pointer',
              marginBottom: '-2px'
            }}
          >
            Fishbone / 6M Diagram ({fishbone.length} Hypotheses)
          </button>
        </div>

        {methodTab === 'FISHBONE' && (
          <div style={{ display: 'flex', gap: '0.25rem', backgroundColor: '#f1f5f9', padding: '0.2rem', borderRadius: '6px' }}>
            <button
              onClick={() => setFishboneViewMode('DIAGRAM')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.3rem',
                padding: '0.3rem 0.65rem',
                fontSize: '0.75rem',
                fontWeight: 600,
                border: 'none',
                borderRadius: '4px',
                backgroundColor: fishboneViewMode === 'DIAGRAM' ? '#ffffff' : 'transparent',
                color: fishboneViewMode === 'DIAGRAM' ? '#0f172a' : '#64748b',
                cursor: 'pointer',
                boxShadow: fishboneViewMode === 'DIAGRAM' ? '0 1px 2px rgba(0,0,0,0.05)' : 'none'
              }}
            >
              <Eye size={13} /> Visual Diagram
            </button>
            <button
              onClick={() => setFishboneViewMode('ACCESSIBLE_LIST')}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.3rem',
                padding: '0.3rem 0.65rem',
                fontSize: '0.75rem',
                fontWeight: 600,
                border: 'none',
                borderRadius: '4px',
                backgroundColor: fishboneViewMode === 'ACCESSIBLE_LIST' ? '#ffffff' : 'transparent',
                color: fishboneViewMode === 'ACCESSIBLE_LIST' ? '#0f172a' : '#64748b',
                cursor: 'pointer',
                boxShadow: fishboneViewMode === 'ACCESSIBLE_LIST' ? '0 1px 2px rgba(0,0,0,0.05)' : 'none'
              }}
            >
              <List size={13} /> Accessible List
            </button>
          </div>
        )}
      </div>

      {/* 5 WHYS METHOD VIEW */}
      {methodTab === 'FIVE_WHYS' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {fiveWhys.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '3rem', backgroundColor: '#ffffff', borderRadius: '8px', border: '1px dashed #cbd5e1', color: '#64748b' }}>
              No 5 Whys chain drafted. Click <strong>"Draft RCA Proposals (AI)"</strong> to generate an evidence-grounded trace.
            </div>
          ) : (
            fiveWhys.map((step, idx) => {
              const hasQualified = step.evidence_links.some(l => l.link_type === 'SUPPORTS' && l.qualification_status === 'QUALIFIED')
              const hasContradiction = step.evidence_links.some(l => l.link_type === 'CONTRADICTS')
              const isConfirmed = step.status === 'CONFIRMED'

              return (
                <div
                  key={step.id}
                  data-testid={`five-whys-step-${idx + 1}`}
                  style={{
                    backgroundColor: '#ffffff',
                    borderRadius: '8px',
                    border: step.is_primary_cause ? '2px solid #22c55e' : '1px solid #e2e8f0',
                    boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
                    padding: '1.25rem'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                      <span style={{
                        backgroundColor: '#0284c7',
                        color: '#ffffff',
                        fontWeight: 700,
                        fontSize: '0.75rem',
                        padding: '0.2rem 0.5rem',
                        borderRadius: '4px'
                      }}>
                        Why #{idx + 1}
                      </span>
                      <span style={{
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        padding: '0.2rem 0.6rem',
                        borderRadius: '4px',
                        backgroundColor: isConfirmed ? '#dcfce7' : hasQualified ? '#e0f2fe' : '#fef3c7',
                        color: isConfirmed ? '#15803d' : hasQualified ? '#0369a1' : '#92400e'
                      }}>
                        {step.status}
                      </span>

                      {hasContradiction && (
                        <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#dc2626', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                          <AlertTriangle size={14} /> Contradiction Detected
                        </span>
                      )}

                      {step.is_primary_cause && (
                        <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#16a34a', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                          <CheckCircle size={14} /> Primary Cause
                        </span>
                      )}

                      {step.needs_re_review && (
                        <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#d97706', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                          <AlertTriangle size={14} /> Re-review Required
                        </span>
                      )}
                    </div>

                    {/* Reviewer Action Buttons */}
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                      <button
                        onClick={() => {
                          setLinkingToHypoId(step.id)
                          setSelectedPassageId(evidenceList[0]?.passage_id || '')
                          setSelectedLinkType('SUPPORTS')
                        }}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.25rem',
                          padding: '0.3rem 0.6rem',
                          borderRadius: '4px',
                          border: '1px solid #cbd5e1',
                          backgroundColor: '#ffffff',
                          fontSize: '0.75rem',
                          fontWeight: 600,
                          cursor: 'pointer'
                        }}
                      >
                        <LinkIcon size={12} /> Link Evidence
                      </button>

                      <button
                        onClick={() => handleOpenConfirmModal(step, true)}
                        data-testid={`confirm-primary-btn-${step.id}`}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.25rem',
                          padding: '0.3rem 0.75rem',
                          borderRadius: '4px',
                          border: 'none',
                          backgroundColor: '#16a34a',
                          color: '#ffffff',
                          fontSize: '0.75rem',
                          fontWeight: 600,
                          cursor: 'pointer'
                        }}
                      >
                        <CheckCircle size={13} /> Confirm Primary Cause
                      </button>
                    </div>
                  </div>

                  {/* Statement */}
                  <div style={{ fontSize: '0.9rem', color: '#0f172a', lineHeight: 1.5, marginBottom: '0.75rem', whiteSpace: 'pre-line' }}>
                    {step.statement}
                  </div>

                  {/* Linked Evidence Badges */}
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
                    <span style={{ fontSize: '0.75rem', fontWeight: 600, color: '#64748b', alignSelf: 'center' }}>
                      Evidence Links ({step.evidence_links.length}):
                    </span>
                    {step.evidence_links.length === 0 ? (
                      <span style={{ fontSize: '0.75rem', color: '#94a3b8', fontStyle: 'italic' }}>
                        No evidence linked (unsupported)
                      </span>
                    ) : (
                      step.evidence_links.map(link => {
                        const isSupp = link.link_type === 'SUPPORTS'
                        const isContr = link.link_type === 'CONTRADICTS'
                        return (
                          <div
                            key={link.id}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '0.35rem',
                              padding: '0.2rem 0.5rem',
                              borderRadius: '4px',
                              fontSize: '0.75rem',
                              backgroundColor: isSupp ? '#f0fdf4' : isContr ? '#fef2f2' : '#f8fafc',
                              border: isSupp ? '1px solid #bbf7d0' : isContr ? '1px solid #fecaca' : '1px solid #e2e8f0',
                              color: isSupp ? '#166534' : isContr ? '#991b1b' : '#475569'
                            }}
                          >
                            <span>
                              [{link.link_type}] {link.passage?.text_content ? `"${link.passage.text_content.slice(0, 35)}..."` : `Passage ${link.passage_id.slice(0, 8)}`}
                            </span>
                            <span style={{ fontWeight: 700, fontSize: '0.7rem' }}>
                              ({link.qualification_status || 'PENDING'})
                            </span>
                            <button
                              onClick={() => handleUnlink(step.id, link.id)}
                              style={{ border: 'none', background: 'transparent', cursor: 'pointer', padding: 0, color: '#94a3b8' }}
                              title="Unlink evidence"
                            >
                              <Trash2 size={12} />
                            </button>
                          </div>
                        )
                      })
                    )}
                  </div>

                  {/* Open checks / Support Runs Out */}
                  {step.open_checks && step.open_checks.length > 0 && (
                    <div style={{
                      backgroundColor: '#fffbeb',
                      borderLeft: '3px solid #f59e0b',
                      padding: '0.5rem 0.75rem',
                      borderRadius: '0 4px 4px 0',
                      fontSize: '0.75rem',
                      color: '#92400e'
                    }}>
                      <strong>Support Limit Reached — Open Checks:</strong>
                      <ul style={{ margin: '0.25rem 0 0 1rem', padding: 0 }}>
                        {step.open_checks.map((chk, cIdx) => (
                          <li key={cIdx}>{chk}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )
            })
          )}
        </div>
      )}

      {/* FISHBONE (ISHIKAWA) VIEW */}
      {methodTab === 'FISHBONE' && (
        <div>
          {fishbone.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '3rem', backgroundColor: '#ffffff', borderRadius: '8px', border: '1px dashed #cbd5e1', color: '#64748b' }}>
              No Fishbone hypotheses drafted. Click <strong>"Draft RCA Proposals (AI)"</strong> to group causes across the 6Ms.
            </div>
          ) : fishboneViewMode === 'DIAGRAM' ? (
            /* Visual SVG Diagram View */
            <div style={{
              backgroundColor: '#ffffff',
              borderRadius: '8px',
              border: '1px solid #e2e8f0',
              padding: '1.5rem',
              boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
              overflowX: 'auto'
            }}>
              <div style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem', display: 'flex', justifyContent: 'space-between' }}>
                <span>Interactive 6M Ishikawa Diagram. Click any cause node to inspect or confirm.</span>
                <span style={{ fontWeight: 600 }}>Effect: {caseData.intake?.problem_statement || 'Excursion'}</span>
              </div>

              {/* Responsive SVG Diagram */}
              <svg viewBox="0 0 1000 520" style={{ width: '100%', minWidth: '900px', height: 'auto', display: 'block' }}>
                <defs>
                  <marker id="arrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                    <path d="M 0 0 L 10 5 L 0 10 z" fill="#0f172a" />
                  </marker>
                </defs>

                {/* Central Horizontal Spine */}
                <line x1="40" y1="260" x2="820" y2="260" stroke="#0f172a" strokeWidth="4" markerEnd="url(#arrow)" />

                {/* Effect Box on the right */}
                <rect x="830" y="210" width="160" height="100" rx="8" fill="#f8fafc" stroke="#0f172a" strokeWidth="2" />
                <text x="910" y="240" textAnchor="middle" fontSize="11" fontWeight="700" fill="#64748b">EFFECT / DEVIATION</text>
                <text x="910" y="265" textAnchor="middle" fontSize="12" fontWeight="700" fill="#0f172a">
                  {caseData.intake?.deviation_ref || 'DEV-2026-001'}
                </text>
                <text x="910" y="285" textAnchor="middle" fontSize="10" fill="#334155">
                  Temp Excursion 42.5°C
                </text>

                {/* Top 3 Ribs: People (x=200), Machines (x=420), Methods (x=640) */}
                {/* 1. PEOPLE */}
                <line x1="200" y1="80" x2="280" y2="260" stroke="#6366f1" strokeWidth="3" />
                <rect x="130" y="50" width="120" height="30" rx="4" fill="#e0e7ff" stroke="#6366f1" strokeWidth="1.5" />
                <text x="190" y="70" textAnchor="middle" fontSize="11" fontWeight="700" fill="#3730a3">1. PEOPLE</text>

                {/* 2. MACHINES */}
                <line x1="420" y1="80" x2="500" y2="260" stroke="#10b981" strokeWidth="3" />
                <rect x="350" y="50" width="120" height="30" rx="4" fill="#d1fae5" stroke="#10b981" strokeWidth="1.5" />
                <text x="410" y="70" textAnchor="middle" fontSize="11" fontWeight="700" fill="#065f46">2. MACHINES</text>

                {/* 3. METHODS */}
                <line x1="640" y1="80" x2="720" y2="260" stroke="#0ea5e9" strokeWidth="3" />
                <rect x="570" y="50" width="120" height="30" rx="4" fill="#e0f2fe" stroke="#0ea5e9" strokeWidth="1.5" />
                <text x="630" y="70" textAnchor="middle" fontSize="11" fontWeight="700" fill="#0369a1">3. METHODS</text>

                {/* Bottom 3 Ribs: Materials (x=200), Measurement (x=420), Environment (x=640) */}
                {/* 4. MATERIALS */}
                <line x1="200" y1="440" x2="280" y2="260" stroke="#f59e0b" strokeWidth="3" />
                <rect x="130" y="440" width="120" height="30" rx="4" fill="#fef3c7" stroke="#f59e0b" strokeWidth="1.5" />
                <text x="190" y="460" textAnchor="middle" fontSize="11" fontWeight="700" fill="#92400e">4. MATERIALS</text>

                {/* 5. MEASUREMENT */}
                <line x1="420" y1="440" x2="500" y2="260" stroke="#ec4899" strokeWidth="3" />
                <rect x="350" y="440" width="130" height="30" rx="4" fill="#fce7f3" stroke="#ec4899" strokeWidth="1.5" />
                <text x="415" y="460" textAnchor="middle" fontSize="11" fontWeight="700" fill="#9d174d">5. MEASUREMENT</text>

                {/* 6. ENVIRONMENT */}
                <line x1="640" y1="440" x2="720" y2="260" stroke="#8b5cf6" strokeWidth="3" />
                <rect x="570" y="440" width="130" height="30" rx="4" fill="#ede9fe" stroke="#8b5cf6" strokeWidth="1.5" />
                <text x="635" y="460" textAnchor="middle" fontSize="11" fontWeight="700" fill="#5b21b6">6. ENVIRONMENT</text>

                {/* Render Branch Nodes for Each Category */}
                {fishbone.map((h) => {
                  let bx = 0, by = 0
                  if (h.category === 'PEOPLE') { bx = 160; by = 130 }
                  else if (h.category === 'MACHINES') { bx = 380; by = 130 }
                  else if (h.category === 'METHODS') { bx = 600; by = 130 }
                  else if (h.category === 'MATERIALS') { bx = 160; by = 370 }
                  else if (h.category === 'MEASUREMENT') { bx = 380; by = 370 }
                  else if (h.category === 'ENVIRONMENT') { bx = 600; by = 370 }

                  const isPrim = h.is_primary_cause

                  return (
                    <g
                      key={h.id}
                      onClick={() => setSelectedHypothesisId(h.id)}
                      style={{ cursor: 'pointer' }}
                    >
                      <rect
                        x={bx}
                        y={by - 18}
                        width="180"
                        height="42"
                        rx="6"
                        fill={isPrim ? '#dcfce7' : selectedHypothesisId === h.id ? '#f0f9ff' : '#ffffff'}
                        stroke={isPrim ? '#16a34a' : selectedHypothesisId === h.id ? '#0284c7' : '#cbd5e1'}
                        strokeWidth={isPrim ? 2 : 1}
                      />
                      <text x={bx + 8} y={by} fontSize="10" fontWeight="600" fill="#0f172a">
                        {h.statement.slice(0, 26)}...
                      </text>
                      <text x={bx + 8} y={by + 16} fontSize="9" fill={isPrim ? '#15803d' : '#64748b'}>
                        {h.status} | {h.evidence_links.length} Links {isPrim ? '★ Primary' : ''}
                      </text>
                    </g>
                  )
                })}
              </svg>

              {/* Selected Cause Inspector Drawer below SVG */}
              {selectedHypothesisId && (() => {
                const sel = fishbone.find(h => h.id === selectedHypothesisId)
                if (!sel) return null
                return (
                  <div style={{ marginTop: '1.5rem', padding: '1.25rem', backgroundColor: '#f8fafc', borderRadius: '8px', border: '1px solid #cbd5e1' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <span style={{ fontWeight: 700, fontSize: '0.9rem', color: '#0f172a' }}>
                        Category: {sel.category} — {sel.statement}
                      </span>
                      <div style={{ display: 'flex', gap: '0.5rem' }}>
                        <button
                          onClick={() => {
                            setLinkingToHypoId(sel.id)
                            setSelectedPassageId(evidenceList[0]?.passage_id || '')
                            setSelectedLinkType('SUPPORTS')
                          }}
                          style={{ padding: '0.3rem 0.6rem', fontSize: '0.75rem', fontWeight: 600, backgroundColor: '#ffffff', border: '1px solid #cbd5e1', borderRadius: '4px', cursor: 'pointer' }}
                        >
                          <LinkIcon size={12} style={{ marginRight: '4px' }} /> Link Evidence
                        </button>
                        <button
                          onClick={() => handleOpenConfirmModal(sel, true)}
                          style={{ padding: '0.3rem 0.75rem', fontSize: '0.75rem', fontWeight: 600, backgroundColor: '#16a34a', color: '#ffffff', border: 'none', borderRadius: '4px', cursor: 'pointer' }}
                        >
                          <CheckCircle size={12} style={{ marginRight: '4px' }} /> Confirm as Primary Cause
                        </button>
                      </div>
                    </div>
                    <div style={{ fontSize: '0.8125rem', color: '#475569', marginBottom: '0.5rem' }}>
                      <strong>Draft Rationale:</strong> {sel.rationale || 'N/A'}
                    </div>
                    <div style={{ fontSize: '0.8125rem', color: '#64748b' }}>
                      <strong>Linked Evidence Excerpts ({sel.evidence_links.length}):</strong>
                      {sel.evidence_links.length === 0 ? ' None' : (
                        <div style={{ marginTop: '0.25rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                          {sel.evidence_links.map(l => (
                            <div key={l.id} style={{ padding: '0.35rem 0.6rem', backgroundColor: '#ffffff', borderRadius: '4px', border: '1px solid #e2e8f0', fontSize: '0.75rem' }}>
                              [{l.link_type}] {l.passage?.text_content || l.passage_id} ({l.qualification_status})
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                )
              })()}
            </div>
          ) : (
            /* Accessible List View */
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {FISHBONE_CATEGORIES.map(cat => {
                const catHypos = fishbone.filter(h => h.category === cat.key)
                return (
                  <div
                    key={cat.key}
                    style={{
                      backgroundColor: '#ffffff',
                      borderRadius: '8px',
                      border: '1px solid #e2e8f0',
                      padding: '1.25rem'
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem', borderBottom: '1px solid #f1f5f9', paddingBottom: '0.5rem' }}>
                      <div style={{ width: '10px', height: '10px', borderRadius: '50%', backgroundColor: cat.color }} />
                      <h4 style={{ margin: 0, fontSize: '0.95rem', fontWeight: 700, color: '#0f172a' }}>
                        {cat.label} ({catHypos.length})
                      </h4>
                    </div>

                    {catHypos.length === 0 ? (
                      <div style={{ fontSize: '0.8125rem', color: '#94a3b8', fontStyle: 'italic' }}>
                        No causes listed under this category.
                      </div>
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                        {catHypos.map(h => (
                          <div
                            key={h.id}
                            style={{
                              padding: '0.75rem',
                              backgroundColor: '#f8fafc',
                              borderRadius: '6px',
                              borderLeft: h.is_primary_cause ? '4px solid #16a34a' : '3px solid #cbd5e1'
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                              <span style={{ fontWeight: 600, fontSize: '0.875rem', color: '#0f172a' }}>
                                {h.statement}
                              </span>
                              <div style={{ display: 'flex', gap: '0.4rem' }}>
                                <button
                                  onClick={() => handleOpenConfirmModal(h, true)}
                                  style={{ padding: '0.25rem 0.5rem', fontSize: '0.75rem', fontWeight: 600, backgroundColor: '#16a34a', color: '#ffffff', border: 'none', borderRadius: '4px', cursor: 'pointer' }}
                                >
                                  Confirm Primary
                                </button>
                              </div>
                            </div>
                            <div style={{ fontSize: '0.8125rem', color: '#475569', marginTop: '0.25rem' }}>
                              Status: <strong>{h.status}</strong> | Rationale: {h.rationale || 'N/A'}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {/* MODAL: Human Reviewer Confirmation Authority */}
      {confirmingHypo && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundColor: 'rgba(15, 23, 42, 0.5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 60
        }}>
          <div style={{
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            padding: '1.75rem',
            maxWidth: '620px',
            width: '90%',
            boxShadow: '0 10px 25px rgba(0,0,0,0.15)',
            maxHeight: '90vh',
            overflowY: 'auto'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem', color: '#166534' }}>
              <CheckCircle size={22} />
              <h3 style={{ fontSize: '1.15rem', fontWeight: 700, margin: 0 }}>
                Reviewer Confirmation Authority: Root Cause
              </h3>
            </div>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              Under ICH Q7/Q10 rules, confirming a cause transitions the investigation into a formal conclusion. The investigator retains full ownership of the rationale.
            </p>

            {/* Candidate Cause Statement */}
            <div style={{ padding: '0.75rem', backgroundColor: '#f8fafc', borderRadius: '6px', border: '1px solid #e2e8f0', fontSize: '0.875rem', fontWeight: 600, color: '#0f172a', marginBottom: '1rem' }}>
              {confirmingHypo.statement}
            </div>

            {/* Error banner */}
            {confirmationError && (
              <div style={{
                padding: '0.75rem',
                backgroundColor: '#fef2f2',
                border: '1px solid #fecaca',
                borderRadius: '6px',
                color: '#b91c1c',
                fontSize: '0.8125rem',
                marginBottom: '1rem',
                lineHeight: 1.4
              }}>
                <strong>Confirmation Rejected:</strong> {confirmationError}
              </div>
            )}

            {/* Evidence Audit Check */}
            <div style={{ marginBottom: '1rem' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#475569' }}>
                Grounding Verification ({confirmingHypo.evidence_links.length} Linked Records):
              </span>
              <div style={{ marginTop: '0.35rem', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                {confirmingHypo.evidence_links.length === 0 ? (
                  <div style={{ fontSize: '0.8125rem', color: '#dc2626', fontWeight: 600 }}>
                    ⚠️ No evidence linked. You cannot confirm an unsupported hypothesis. Link qualified evidence first.
                  </div>
                ) : (
                  confirmingHypo.evidence_links.map(l => (
                    <div key={l.id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', padding: '0.35rem 0.6rem', backgroundColor: '#f8fafc', borderRadius: '4px', border: '1px solid #e2e8f0' }}>
                      <span>[{l.link_type}] {l.passage?.text_content?.slice(0, 50)}...</span>
                      <span style={{ fontWeight: 700, color: l.qualification_status === 'QUALIFIED' ? '#16a34a' : '#d97706' }}>
                        {l.qualification_status || 'PENDING'}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Contradiction Warning */}
            {confirmingHypo.evidence_links.some(l => l.link_type === 'CONTRADICTS') && (
              <div style={{ backgroundColor: '#fffbeb', border: '1px solid #fcd34d', borderRadius: '6px', padding: '0.75rem', marginBottom: '1rem' }}>
                <div style={{ fontSize: '0.8125rem', fontWeight: 700, color: '#92400e', marginBottom: '0.35rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                  <AlertTriangle size={15} /> Contradictory Evidence Present
                </div>
                <div style={{ fontSize: '0.75rem', color: '#78350f', marginBottom: '0.5rem' }}>
                  This hypothesis has conflicting observations linked. Per regulatory standards, you must explicitly document how contradictions were investigated and resolved.
                </div>
                <textarea
                  value={contradictionDisposition}
                  onChange={(e) => setContradictionDisposition(e.target.value)}
                  placeholder="Mandatory: Document how contradictory evidence was refuted, reconciled, or ruled out..."
                  rows={2}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '4px', border: '1px solid #d97706', fontSize: '0.8125rem' }}
                />
              </div>
            )}

            {/* Rationale Input */}
            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 700, color: '#334155', marginBottom: '0.35rem' }}>
                Investigator Rationale (Mandatory):
              </label>
              <textarea
                value={confirmationRationale}
                onChange={(e) => setConfirmationRationale(e.target.value)}
                placeholder="State your technical justification, data synthesis, and verification steps confirming this root cause..."
                rows={4}
                style={{ width: '100%', padding: '0.6rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              />
            </div>

            {/* Primary vs Contributing Cause Checkbox */}
            <div style={{ marginBottom: '1.25rem' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.8125rem', fontWeight: 600, color: '#0f172a', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={isPrimaryCause}
                  onChange={(e) => setIsPrimaryCause(e.target.checked)}
                />
                Confirm as Primary Root Cause (Unsets prior primary cause)
              </label>
            </div>

            {/* Action Buttons */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                onClick={() => setConfirmingHypo(null)}
                style={{ padding: '0.45rem 0.9rem', backgroundColor: '#f1f5f9', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                onClick={handleExecuteConfirmation}
                disabled={isConfirming}
                data-testid="submit-cause-confirmation-btn"
                style={{
                  padding: '0.45rem 1.1rem',
                  backgroundColor: '#16a34a',
                  color: '#ffffff',
                  border: 'none',
                  borderRadius: '6px',
                  fontSize: '0.8125rem',
                  fontWeight: 600,
                  cursor: isConfirming ? 'not-allowed' : 'pointer'
                }}
              >
                {isConfirming ? 'Confirming...' : 'Approve & Confirm Cause'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: Link Evidence from RCA */}
      {linkingToHypoId && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundColor: 'rgba(15, 23, 42, 0.5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 60
        }}>
          <div style={{
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            padding: '1.5rem',
            maxWidth: '520px',
            width: '90%',
            boxShadow: '0 10px 25px rgba(0,0,0,0.15)'
          }}>
            <h3 style={{ fontSize: '1.05rem', fontWeight: 700, margin: '0 0 0.5rem 0', color: '#0f172a' }}>
              Link Evidence Record to Cause
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              Select an ingested excerpt and classify its correlation.
            </p>

            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Select Evidence Passage:
              </label>
              <select
                value={selectedPassageId}
                onChange={(e) => setSelectedPassageId(e.target.value)}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
              >
                {evidenceList.map(ev => (
                  <option key={ev.passage_id} value={ev.passage_id}>
                    [{ev.qualification_status}] {ev.passage?.text_content ? `"${ev.passage.text_content.slice(0, 50)}..."` : ev.passage_id}
                  </option>
                ))}
              </select>
            </div>

            <div style={{ marginBottom: '1.25rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Relationship Classification:
              </label>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                {(['SUPPORTS', 'CONTRADICTS', 'CONTEXTUAL'] as const).map(type => (
                  <button
                    key={type}
                    onClick={() => setSelectedLinkType(type)}
                    style={{
                      flex: 1,
                      padding: '0.45rem',
                      borderRadius: '6px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: selectedLinkType === type ? '2px solid #0284c7' : '1px solid #cbd5e1',
                      backgroundColor: selectedLinkType === type ? '#f0f9ff' : '#ffffff',
                      color: selectedLinkType === type ? '#0284c7' : '#64748b'
                    }}
                  >
                    {type}
                  </button>
                ))}
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                onClick={() => setLinkingToHypoId(null)}
                style={{ padding: '0.4rem 0.8rem', backgroundColor: '#f1f5f9', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                onClick={handleAddLink}
                disabled={!selectedPassageId}
                style={{ padding: '0.4rem 1rem', backgroundColor: '#0284c7', color: '#ffffff', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', fontWeight: 600, cursor: 'pointer' }}
              >
                Add Link
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: Mark Inconclusive */}
      {showInconclusiveModal && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundColor: 'rgba(15, 23, 42, 0.5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 60
        }}>
          <div style={{
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            padding: '1.75rem',
            maxWidth: '540px',
            width: '90%',
            boxShadow: '0 10px 25px rgba(0,0,0,0.15)'
          }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 700, margin: '0 0 0.5rem 0', color: '#0f172a' }}>
              Mark Investigation Inconclusive
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              When root cause cannot be confirmed due to missing physical evidence or contradictory observations, document the technical rationale and ongoing containment plan.
            </p>

            {inconclusiveError && (
              <div style={{ padding: '0.6rem', backgroundColor: '#fef2f2', border: '1px solid #fecaca', borderRadius: '4px', color: '#b91c1c', fontSize: '0.8125rem', marginBottom: '0.75rem' }}>
                {inconclusiveError}
              </div>
            )}

            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Inconclusive Rationale (Mandatory):
              </label>
              <textarea
                value={inconclusiveRationale}
                onChange={(e) => setInconclusiveRationale(e.target.value)}
                placeholder="e.g. Investigation remains inconclusive pending external metallurgical lab examination of cooling valve actuator stem."
                rows={3}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
              />
            </div>

            <div style={{ marginBottom: '1.25rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Ongoing Containment & Verification Plan:
              </label>
              <textarea
                value={containmentPlan}
                onChange={(e) => setContainmentPlan(e.target.value)}
                placeholder="e.g. Manual brine bypass primed before every batch; continuous DCS alarm logging."
                rows={2}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                onClick={() => setShowInconclusiveModal(false)}
                style={{ padding: '0.45rem 0.9rem', backgroundColor: '#f1f5f9', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                onClick={handleExecuteInconclusive}
                disabled={isInconcluding}
                style={{ padding: '0.45rem 1rem', backgroundColor: '#475569', color: '#ffffff', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', fontWeight: 600, cursor: 'pointer' }}
              >
                {isInconcluding ? 'Saving...' : 'Confirm Inconclusive Determination'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
