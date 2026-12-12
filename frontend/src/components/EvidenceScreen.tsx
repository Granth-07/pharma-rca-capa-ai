import React, { useState } from 'react'
import {
  useGetEvidenceQuery,
  useQualifyEvidenceMutation,
  useGetHypothesesQuery,
  useLinkEvidenceMutation,
  useUploadSourceMutation,
  Case
} from '../store/api.ts'
import {
  CheckCircle,
  XCircle,
  Clock,
  Link as LinkIcon,
  PlusCircle,
  FileText,
  AlertTriangle,
  Info,
  Upload
} from 'lucide-react'

interface EvidenceScreenProps {
  caseData: Case
}

export const EvidenceScreen: React.FC<EvidenceScreenProps> = ({ caseData }) => {
  const { data: evidenceList = [], isLoading, refetch } = useGetEvidenceQuery(caseData.id)
  const { data: hypotheses = [] } = useGetHypothesesQuery(caseData.id)
  const [qualifyEvidence] = useQualifyEvidenceMutation()
  const [linkEvidence, { isLoading: isLinking }] = useLinkEvidenceMutation()
  const [uploadSource, { isLoading: isUploading }] = useUploadSourceMutation()

  // State for exclusion modal/prompt
  const [excludingId, setExcludingId] = useState<string | null>(null)
  const [exclusionReason, setExclusionReason] = useState('')
  const [exclusionError, setExclusionError] = useState<string | null>(null)

  // State for evidence linking modal
  const [linkingEvidenceId, setLinkingEvidenceId] = useState<string | null>(null)
  const [linkingPassageId, setLinkingPassageId] = useState<string | null>(null)
  const [selectedHypothesisId, setSelectedHypothesisId] = useState<string>('')
  const [linkType, setLinkType] = useState<'SUPPORTS' | 'CONTRADICTS' | 'CONTEXTUAL'>('SUPPORTS')
  const [linkNotes, setLinkNotes] = useState('')
  const [linkSuccessMsg, setLinkSuccessMsg] = useState<string | null>(null)

  // State for quick paste
  const [showPasteModal, setShowPasteModal] = useState(false)
  const [pasteFilename, setPasteFilename] = useState('lab_result.txt')
  const [pasteContent, setPasteContent] = useState('')

  const handleSetStatus = async (evidenceId: string, status: 'PENDING' | 'QUALIFIED' | 'EXCLUDED') => {
    if (status === 'EXCLUDED') {
      setExcludingId(evidenceId)
      setExclusionReason('')
      setExclusionError(null)
      return
    }

    try {
      await qualifyEvidence({
        caseId: caseData.id,
        evidenceId,
        status,
        reason: undefined
      }).unwrap()
      refetch()
    } catch (err: any) {
      alert(`Error updating evidence qualification: ${err?.data?.detail || err.message}`)
    }
  }

  const handleConfirmExclusion = async () => {
    if (!exclusionReason.trim()) {
      setExclusionError('Exclusion requires a documented reason per ICH Q7/Q10 rules.')
      return
    }

    try {
      await qualifyEvidence({
        caseId: caseData.id,
        evidenceId: excludingId!,
        status: 'EXCLUDED',
        reason: exclusionReason.trim()
      }).unwrap()
      setExcludingId(null)
      setExclusionReason('')
      setExclusionError(null)
      refetch()
    } catch (err: any) {
      setExclusionError(err?.data?.detail || 'Failed to exclude evidence.')
    }
  }

  const handleLinkToHypothesis = async () => {
    if (!selectedHypothesisId || !linkingPassageId) return
    try {
      await linkEvidence({
        caseId: caseData.id,
        hypothesisId: selectedHypothesisId,
        passageId: linkingPassageId,
        linkType,
        notes: linkNotes.trim() || undefined
      }).unwrap()
      setLinkSuccessMsg(`Linked passage to hypothesis as ${linkType}`)
      setTimeout(() => {
        setLinkingEvidenceId(null)
        setLinkingPassageId(null)
        setLinkSuccessMsg(null)
      }, 1200)
    } catch (err: any) {
      alert(`Error linking evidence: ${err?.data?.detail || err.message}`)
    }
  }

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      const formData = new FormData()
      formData.append('file', file)
      await uploadSource({ caseId: caseData.id, formData }).unwrap()
      refetch()
    } catch (err: any) {
      alert(`Upload failed: ${err?.data?.detail || err.message}`)
    }
  }

  const handleQuickPaste = async () => {
    if (!pasteContent.trim()) return
    try {
      const formData = new FormData()
      formData.append('filename', pasteFilename.trim() || 'pasted_note.txt')
      formData.append('paste_content', pasteContent.trim())
      await uploadSource({ caseId: caseData.id, formData }).unwrap()
      setShowPasteModal(false)
      setPasteContent('')
      refetch()
    } catch (err: any) {
      alert(`Failed to add source: ${err?.data?.detail || err.message}`)
    }
  }

  const qualifiedCount = evidenceList.filter(e => e.qualification_status === 'QUALIFIED').length
  const pendingCount = evidenceList.filter(e => e.qualification_status === 'PENDING').length
  const excludedCount = evidenceList.filter(e => e.qualification_status === 'EXCLUDED').length

  return (
    <div style={{ maxWidth: '1200px', margin: '1.5rem auto', padding: '0 1.5rem' }}>
      {/* Top Header & Metrics */}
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
            Case Evidence Register
          </h2>
          <p style={{ color: '#64748b', fontSize: '0.875rem', margin: 0 }}>
            Review, qualify, or exclude ingested source records before linking to RCA hypotheses
          </p>
        </div>

        <div style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <span style={{ fontSize: '0.75rem', fontWeight: 600, padding: '0.25rem 0.6rem', borderRadius: '4px', backgroundColor: '#dcfce7', color: '#15803d' }}>
              Qualified: {qualifiedCount}
            </span>
            <span style={{ fontSize: '0.75rem', fontWeight: 600, padding: '0.25rem 0.6rem', borderRadius: '4px', backgroundColor: '#fef3c7', color: '#92400e' }}>
              Pending: {pendingCount}
            </span>
            <span style={{ fontSize: '0.75rem', fontWeight: 600, padding: '0.25rem 0.6rem', borderRadius: '4px', backgroundColor: '#fee2e2', color: '#b91c1c' }}>
              Excluded: {excludedCount}
            </span>
          </div>

          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              padding: '0.45rem 0.9rem',
              backgroundColor: '#0284c7',
              color: '#ffffff',
              border: 'none',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: 'pointer'
            }}
            data-testid="upload-evidence-pdf-btn"
          >
            <Upload size={15} /> Upload PDF Record
            <input
              type="file"
              accept=".pdf,.txt,.eml"
              style={{ display: 'none' }}
              onChange={handleFileUpload}
            />
          </label>

          <button
            onClick={() => setShowPasteModal(true)}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              padding: '0.45rem 0.9rem',
              backgroundColor: '#0284c7',
              color: '#ffffff',
              border: 'none',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            <PlusCircle size={15} /> Add Record / Note
          </button>
        </div>
      </div>

      {/* Info notice about ICH Q7 qualification rule */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '0.75rem',
        backgroundColor: '#eff6ff',
        border: '1px solid #bfdbfe',
        borderRadius: '6px',
        padding: '0.75rem 1rem',
        marginBottom: '1.5rem',
        fontSize: '0.8125rem',
        color: '#1e40af'
      }}>
        <Info size={18} style={{ flexShrink: 0 }} />
        <span>
          <strong>ICH Q7/Q10 Evidence Rule:</strong> Only records marked <strong>QUALIFIED</strong> can confirm a root cause hypothesis. Changing or excluding previously qualified evidence automatically flags affected conclusions for re-review.
        </span>
      </div>

      {/* Loading state */}
      {isLoading && (
        <div style={{ textAlign: 'center', padding: '3rem', color: '#64748b' }}>
          Loading case evidence items...
        </div>
      )}

      {/* Empty state */}
      {!isLoading && evidenceList.length === 0 && (
        <div style={{
          textAlign: 'center',
          padding: '3rem',
          backgroundColor: '#ffffff',
          borderRadius: '8px',
          border: '1px dashed #cbd5e1',
          color: '#64748b'
        }}>
          <FileText size={36} style={{ color: '#94a3b8', marginBottom: '0.5rem' }} />
          <h3 style={{ fontSize: '1rem', fontWeight: 600, color: '#334155' }}>No Evidence Records Ingested</h3>
          <p style={{ fontSize: '0.8125rem', maxWidth: '420px', margin: '0.5rem auto' }}>
            Upload deviation batch records, shift notes, or maintenance emails in Step 1 (Intake) to populate the register.
          </p>
        </div>
      )}

      {/* Evidence Cards List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {evidenceList.map((item) => {
          const isQualified = item.qualification_status === 'QUALIFIED'
          const isExcluded = item.qualification_status === 'EXCLUDED'
          const isPending = item.qualification_status === 'PENDING'

          return (
            <div
              key={item.id}
              data-testid={`evidence-item-${item.id}`}
              style={{
                backgroundColor: '#ffffff',
                borderRadius: '8px',
                border: isExcluded ? '1px solid #fecaca' : isQualified ? '1px solid #bbf7d0' : '1px solid #e2e8f0',
                boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
                padding: '1.25rem'
              }}
            >
              {/* Card Header */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                  <span
                    style={{
                      fontSize: '0.75rem',
                      fontWeight: 700,
                      padding: '0.2rem 0.5rem',
                      borderRadius: '4px',
                      backgroundColor: '#f1f5f9',
                      color: '#475569',
                      fontFamily: 'monospace'
                    }}
                  >
                    Passage #{item.passage?.passage_index}
                  </span>

                  {item.passage?.page_number && (
                    <span style={{ fontSize: '0.75rem', color: '#64748b' }}>
                      Page {item.passage.page_number}
                    </span>
                  )}
                  {item.passage?.start_line && item.passage?.end_line && (
                    <span style={{ fontSize: '0.75rem', color: '#64748b' }}>
                      Lines {item.passage.start_line}–{item.passage.end_line}
                    </span>
                  )}
                  <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                    ID: {item.passage_id.slice(0, 8)}...
                  </span>
                </div>

                {/* Qualification Controls */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <button
                    onClick={() => handleSetStatus(item.id, 'QUALIFIED')}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.3rem',
                      padding: '0.3rem 0.65rem',
                      borderRadius: '4px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: isQualified ? '1px solid #16a34a' : '1px solid #cbd5e1',
                      backgroundColor: isQualified ? '#dcfce7' : '#ffffff',
                      color: isQualified ? '#15803d' : '#64748b'
                    }}
                    title="Mark as verified, qualified evidence"
                  >
                    <CheckCircle size={14} /> Qualified
                  </button>

                  <button
                    onClick={() => handleSetStatus(item.id, 'PENDING')}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.3rem',
                      padding: '0.3rem 0.65rem',
                      borderRadius: '4px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: isPending ? '1px solid #d97706' : '1px solid #cbd5e1',
                      backgroundColor: isPending ? '#fef3c7' : '#ffffff',
                      color: isPending ? '#92400e' : '#64748b'
                    }}
                    title="Mark as unverified lead"
                  >
                    <Clock size={14} /> Pending
                  </button>

                  <button
                    onClick={() => handleSetStatus(item.id, 'EXCLUDED')}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.3rem',
                      padding: '0.3rem 0.65rem',
                      borderRadius: '4px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: isExcluded ? '1px solid #dc2626' : '1px solid #cbd5e1',
                      backgroundColor: isExcluded ? '#fee2e2' : '#ffffff',
                      color: isExcluded ? '#b91c1c' : '#64748b'
                    }}
                    title="Exclude from supporting findings (requires reason)"
                  >
                    <XCircle size={14} /> Excluded
                  </button>

                  <button
                    onClick={() => {
                      setLinkingEvidenceId(item.id)
                      setLinkingPassageId(item.passage_id)
                      setSelectedHypothesisId(hypotheses[0]?.id || '')
                      setLinkType('SUPPORTS')
                      setLinkNotes('')
                    }}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.3rem',
                      padding: '0.3rem 0.65rem',
                      borderRadius: '4px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: '1px solid #0284c7',
                      backgroundColor: '#f0f9ff',
                      color: '#0284c7'
                    }}
                    title="Link this record to an RCA hypothesis"
                  >
                    <LinkIcon size={14} /> Link to Cause
                  </button>
                </div>
              </div>

              {/* Excerpt Block */}
              <div style={{
                backgroundColor: isExcluded ? '#fef2f2' : '#f8fafc',
                borderLeft: isExcluded ? '4px solid #ef4444' : isQualified ? '4px solid #22c55e' : '4px solid #f59e0b',
                padding: '0.75rem 1rem',
                borderRadius: '0 6px 6px 0',
                fontSize: '0.875rem',
                color: '#1e293b',
                lineHeight: 1.5,
                marginBottom: '0.75rem'
              }}>
                "{item.passage?.text_content}"
              </div>

              {/* Rationale and Exclusion Details */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', fontSize: '0.8125rem' }}>
                <div>
                  <span style={{ fontWeight: 600, color: '#475569' }}>Reliability Rationale: </span>
                  <span style={{ color: '#334155' }}>
                    {item.reliability_rationale || 'Real-time observation record in original format.'}
                  </span>
                </div>

                {item.exclusion_reason && (
                  <div style={{ color: '#b91c1c' }}>
                    <span style={{ fontWeight: 600 }}>Exclusion Reason: </span>
                    <span>{item.exclusion_reason}</span>
                  </div>
                )}
              </div>

              {/* Reviewer provenance footer */}
              <div style={{
                marginTop: '0.75rem',
                paddingTop: '0.5rem',
                borderTop: '1px solid #f1f5f9',
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: '0.75rem',
                color: '#94a3b8'
              }}>
                <span>Reviewer: {item.updated_by || 'local reviewer'}</span>
                <span>Last Updated: {new Date(item.updated_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
              </div>
            </div>
          )
        })}
      </div>

      {/* Modal: Document Exclusion Reason */}
      {excludingId && (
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
          zIndex: 50
        }}>
          <div style={{
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            padding: '1.75rem',
            maxWidth: '520px',
            width: '90%',
            boxShadow: '0 10px 25px rgba(0,0,0,0.15)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem', color: '#b91c1c' }}>
              <AlertTriangle size={20} />
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, margin: 0 }}>Document Exclusion Reason</h3>
            </div>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              Per ICH Q7 §6.7 & Q10, excluding an observation or data source requires a documented justification in the audit trail.
            </p>

            {exclusionError && (
              <div style={{ padding: '0.6rem', backgroundColor: '#fef2f2', border: '1px solid #fecaca', borderRadius: '4px', color: '#b91c1c', fontSize: '0.8125rem', marginBottom: '0.75rem' }}>
                {exclusionError}
              </div>
            )}

            <textarea
              value={exclusionReason}
              onChange={(e) => setExclusionReason(e.target.value)}
              placeholder="e.g. Transmitter TT-102A was found out of calibration (+4.2°C drift during post-incident check) and does not reflect actual reactor conditions."
              rows={4}
              style={{
                width: '100%',
                padding: '0.6rem',
                borderRadius: '6px',
                border: '1px solid #cbd5e1',
                fontSize: '0.875rem',
                marginBottom: '1rem'
              }}
            />

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                onClick={() => setExcludingId(null)}
                style={{ padding: '0.45rem 0.9rem', backgroundColor: '#f1f5f9', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmExclusion}
                style={{ padding: '0.45rem 1rem', backgroundColor: '#dc2626', color: '#ffffff', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', fontWeight: 600, cursor: 'pointer' }}
              >
                Confirm Exclusion
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal: Link Evidence to RCA Hypothesis */}
      {linkingEvidenceId && (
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
          zIndex: 50
        }}>
          <div style={{
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            padding: '1.75rem',
            maxWidth: '560px',
            width: '90%',
            boxShadow: '0 10px 25px rgba(0,0,0,0.15)'
          }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 700, margin: '0 0 0.5rem 0', color: '#0f172a' }}>
              Link Evidence to Root Cause Hypothesis
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1.25rem' }}>
              Classify how this evidence relates to a specific 5 Whys step or Fishbone cause.
            </p>

            {linkSuccessMsg && (
              <div style={{ padding: '0.6rem', backgroundColor: '#dcfce7', border: '1px solid #bbf7d0', borderRadius: '4px', color: '#15803d', fontSize: '0.8125rem', marginBottom: '1rem' }}>
                {linkSuccessMsg}
              </div>
            )}

            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Target Hypothesis / Cause:
              </label>
              {hypotheses.length === 0 ? (
                <div style={{ fontSize: '0.8125rem', color: '#94a3b8' }}>
                  No hypotheses created yet. Run AI RCA generation or add hypotheses in Step 3 first.
                </div>
              ) : (
                <select
                  value={selectedHypothesisId}
                  onChange={(e) => setSelectedHypothesisId(e.target.value)}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
                >
                  {hypotheses.map(h => (
                    <option key={h.id} value={h.id}>
                      [{h.method}] {h.category}: {h.statement.slice(0, 70)}...
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Link Classification:
              </label>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                {(['SUPPORTS', 'CONTRADICTS', 'CONTEXTUAL'] as const).map(type => (
                  <button
                    key={type}
                    onClick={() => setLinkType(type)}
                    style={{
                      flex: 1,
                      padding: '0.5rem',
                      borderRadius: '6px',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      border: linkType === type ? '2px solid #0284c7' : '1px solid #cbd5e1',
                      backgroundColor: linkType === type ? (type === 'SUPPORTS' ? '#dcfce7' : type === 'CONTRADICTS' ? '#fee2e2' : '#f0f9ff') : '#ffffff',
                      color: linkType === type ? (type === 'SUPPORTS' ? '#15803d' : type === 'CONTRADICTS' ? '#b91c1c' : '#0369a1') : '#64748b'
                    }}
                  >
                    {type}
                  </button>
                ))}
              </div>
            </div>

            <div style={{ marginBottom: '1.25rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Reviewer Notes / Correlation (optional):
              </label>
              <input
                type="text"
                value={linkNotes}
                onChange={(e) => setLinkNotes(e.target.value)}
                placeholder="e.g. Directly correlates with DCS cooling valve actuator command discrepancy."
                style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                onClick={() => setLinkingEvidenceId(null)}
                style={{ padding: '0.45rem 0.9rem', backgroundColor: '#f1f5f9', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                onClick={handleLinkToHypothesis}
                disabled={!selectedHypothesisId || isLinking}
                style={{
                  padding: '0.45rem 1rem',
                  backgroundColor: '#0284c7',
                  color: '#ffffff',
                  border: 'none',
                  borderRadius: '6px',
                  fontSize: '0.8125rem',
                  fontWeight: 600,
                  cursor: (!selectedHypothesisId || isLinking) ? 'not-allowed' : 'pointer',
                  opacity: (!selectedHypothesisId || isLinking) ? 0.6 : 1
                }}
              >
                {isLinking ? 'Linking...' : 'Confirm Link'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal: Quick Paste New Record */}
      {showPasteModal && (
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
          zIndex: 50
        }}>
          <div style={{
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            padding: '1.75rem',
            maxWidth: '560px',
            width: '90%',
            boxShadow: '0 10px 25px rgba(0,0,0,0.15)'
          }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 700, margin: '0 0 0.5rem 0', color: '#0f172a' }}>
              Add Evidence Record
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              Paste calibration log, maintenance report, or laboratory result to ingest as case evidence.
            </p>

            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Record Identifier / Filename:
              </label>
              <input
                type="text"
                value={pasteFilename}
                onChange={(e) => setPasteFilename(e.target.value)}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
              />
            </div>

            <div style={{ marginBottom: '1.25rem' }}>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.35rem' }}>
                Record Content:
              </label>
              <textarea
                value={pasteContent}
                onChange={(e) => setPasteContent(e.target.value)}
                placeholder="Paste text notes, calibration findings, or log excerpts..."
                rows={5}
                style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.8125rem' }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                onClick={() => setShowPasteModal(false)}
                style={{ padding: '0.45rem 0.9rem', backgroundColor: '#f1f5f9', border: 'none', borderRadius: '6px', fontSize: '0.8125rem', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                onClick={handleQuickPaste}
                disabled={!pasteContent.trim() || isUploading}
                style={{
                  padding: '0.45rem 1rem',
                  backgroundColor: '#0284c7',
                  color: '#ffffff',
                  border: 'none',
                  borderRadius: '6px',
                  fontSize: '0.8125rem',
                  fontWeight: 600,
                  cursor: (!pasteContent.trim() || isUploading) ? 'not-allowed' : 'pointer'
                }}
              >
                {isUploading ? 'Ingesting...' : 'Ingest Record'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
