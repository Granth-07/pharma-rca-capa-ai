import React, { useState } from 'react'
import {
  Sparkles,
  Plus,
  CheckCircle,
  AlertTriangle,
  ShieldAlert,
  Trash2,
  Edit2,
  FileCheck,
  Check,
  X
} from 'lucide-react'
import {
  Case,
  CapaAction,
  useCreateCapaActionMutation,
  useUpdateCapaActionMutation,
  useDeleteCapaActionMutation,
  useRunAiStageMutation,
  useTransitionCaseMutation
} from '../store/api'

interface CapaScreenProps {
  caseData: Case
}

export const CapaScreen: React.FC<CapaScreenProps> = ({ caseData }) => {
  const [createCapaAction, { isLoading: isCreating }] = useCreateCapaActionMutation()
  const [updateCapaAction, { isLoading: isUpdating }] = useUpdateCapaActionMutation()
  const [deleteCapaAction] = useDeleteCapaActionMutation()
  const [runAiStage, { isLoading: isGeneratingAi }] = useRunAiStageMutation()
  const [transitionCase, { isLoading: isTransitioning }] = useTransitionCaseMutation()

  // Modal states
  const [showAddModal, setShowAddModal] = useState(false)
  const [editingAction, setEditingAction] = useState<CapaAction | null>(null)
  const [completingAction, setCompletingAction] = useState<CapaAction | null>(null)
  const [verifyingAction, setVerifyingAction] = useState<CapaAction | null>(null)
  const [showCloseModal, setShowCloseModal] = useState(false)
  const [showApproveModal, setShowApproveModal] = useState(false)

  // Form states
  const [actionForm, setActionForm] = useState<{
    action_type: 'CONTAINMENT' | 'CORRECTIVE' | 'PREVENTIVE'
    title: string
    description: string
    rationale: string
    owner_role: string
    owner_name: string
    due_date: string
    priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
    verification_metric: string
    verification_target: string
    effectiveness_window_days: number
    hypothesis_id: string
  }>({
    action_type: 'CORRECTIVE',
    title: '',
    description: '',
    rationale: '',
    owner_role: 'Quality Assurance',
    owner_name: '',
    due_date: '',
    priority: 'HIGH',
    verification_metric: '',
    verification_target: '',
    effectiveness_window_days: 30,
    hypothesis_id: ''
  })

  const [implementationEvidence, setImplementationEvidence] = useState('')
  const [effectivenessOutcome, setEffectivenessOutcome] = useState<'PASS' | 'FAIL'>('PASS')
  const [reviewerNotes, setReviewerNotes] = useState('')
  const [closureRationale, setClosureRationale] = useState('')
  const [approveRationale, setApproveRationale] = useState('')
  const [feedbackMsg, setFeedbackMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  const actions = caseData.capa_actions || []
  const hasFailedAction = actions.some((a) => a.effectiveness_outcome === 'FAIL')

  const handleRunAiCapa = async () => {
    try {
      setFeedbackMsg(null)
      const res = await runAiStage({ caseId: caseData.id, stage: 'CAPA' }).unwrap()
      const count =
        res.actions_generated?.length ??
        (res.structured_output?.actions as any[])?.length ??
        0
      setFeedbackMsg({
        type: 'success',
        text: `CAPA draft generated successfully (${count} actions created). ${(res.structured_output?.validation_warnings || []).join(' ')}`
      })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to generate CAPA actions via AI'
      })
    }
  }

  const handleOpenAdd = () => {
    const primaryHypo = caseData.hypotheses.find((h) => h.is_primary_cause)
    setActionForm({
      action_type: 'CORRECTIVE',
      title: '',
      description: '',
      rationale: '',
      owner_role: 'Operations Lead',
      owner_name: '',
      due_date: new Date(Date.now() + 14 * 86400000).toISOString().split('T')[0],
      priority: 'HIGH',
      verification_metric: '',
      verification_target: '',
      effectiveness_window_days: 30,
      hypothesis_id: primaryHypo ? primaryHypo.id : ''
    })
    setShowAddModal(true)
  }

  const handleSaveNewAction = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      setFeedbackMsg(null)
      await createCapaAction({
        caseId: caseData.id,
        data: {
          ...actionForm,
          hypothesis_id: actionForm.hypothesis_id || undefined
        }
      }).unwrap()
      setShowAddModal(false)
      setFeedbackMsg({ type: 'success', text: 'CAPA action created successfully.' })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to create CAPA action'
      })
    }
  }

  const handleOpenEdit = (act: CapaAction) => {
    setEditingAction(act)
    setActionForm({
      action_type: act.action_type,
      title: act.title,
      description: act.description,
      rationale: act.rationale || '',
      owner_role: act.owner_role || 'Operations Lead',
      owner_name: act.owner_name || 'Dr. Alex Vance',
      due_date: act.due_date || new Date(Date.now() + 14 * 86400000).toISOString().split('T')[0],
      priority: act.priority,
      verification_metric: act.verification_metric || '',
      verification_target: act.verification_target || '',
      effectiveness_window_days: act.effectiveness_window_days || 30,
      hypothesis_id: act.hypothesis_id || ''
    })
  }

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editingAction) return
    try {
      setFeedbackMsg(null)
      await updateCapaAction({
        caseId: caseData.id,
        actionId: editingAction.id,
        data: {
          ...actionForm,
          hypothesis_id: actionForm.hypothesis_id || undefined
        }
      }).unwrap()
      setEditingAction(null)
      setFeedbackMsg({ type: 'success', text: 'CAPA action updated.' })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to update CAPA action'
      })
    }
  }

  const handleDelete = async (actionId: string) => {
    if (!confirm('Are you sure you want to delete this draft action?')) return
    try {
      setFeedbackMsg(null)
      await deleteCapaAction({ caseId: caseData.id, actionId }).unwrap()
      setFeedbackMsg({ type: 'success', text: 'Action deleted.' })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to delete action'
      })
    }
  }

  const handleOpenComplete = (act: CapaAction) => {
    setCompletingAction(act)
    setImplementationEvidence(act.implementation_evidence || '')
  }

  const handleSaveCompletion = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!completingAction) return
    if (!implementationEvidence.trim()) {
      setFeedbackMsg({ type: 'error', text: 'Implementation evidence is mandatory to complete an action.' })
      return
    }
    try {
      setFeedbackMsg(null)
      await updateCapaAction({
        caseId: caseData.id,
        actionId: completingAction.id,
        data: {
          status: 'COMPLETED',
          implementation_evidence: implementationEvidence
        }
      }).unwrap()
      setCompletingAction(null)
      setFeedbackMsg({ type: 'success', text: `Action "${completingAction.title}" marked as COMPLETED.` })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to complete action'
      })
    }
  }

  const handleOpenVerify = (act: CapaAction) => {
    setVerifyingAction(act)
    setEffectivenessOutcome(act.effectiveness_outcome === 'FAIL' ? 'FAIL' : 'PASS')
    setReviewerNotes(act.reviewer_notes || '')
  }

  const handleSaveVerification = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!verifyingAction) return
    try {
      setFeedbackMsg(null)
      await updateCapaAction({
        caseId: caseData.id,
        actionId: verifyingAction.id,
        data: {
          status: 'VERIFIED',
          effectiveness_outcome: effectivenessOutcome,
          reviewer_notes: reviewerNotes
        }
      }).unwrap()
      setVerifyingAction(null)
      setFeedbackMsg({
        type: effectivenessOutcome === 'PASS' ? 'success' : 'error',
        text: `Action verified with outcome: ${effectivenessOutcome}`
      })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to verify action'
      })
    }
  }

  const handleApprovePlan = async () => {
    // Check if any action lacks owner or due date
    const missingAssignments = actions.filter((a) => !a.owner_name || !a.due_date)
    if (missingAssignments.length > 0) {
      setFeedbackMsg({
        type: 'error',
        text: `Cannot approve plan: ${missingAssignments.length} action(s) lack an assigned owner or due date.`
      })
      return
    }

    try {
      setFeedbackMsg(null)
      await transitionCase({
        caseId: caseData.id,
        transition: 'APPROVE_CAPA',
        rationale: approveRationale.trim() || 'Quality unit approved the CAPA action plan.'
      }).unwrap()
      setShowApproveModal(false)
      setFeedbackMsg({ type: 'success', text: 'CAPA plan approved. Case status moved to CAPA_APPROVED.' })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to approve CAPA plan'
      })
    }
  }

  const handleCloseCase = async () => {
    if (hasFailedAction) {
      setFeedbackMsg({
        type: 'error',
        text: 'Closure Blocked: One or more actions failed effectiveness review (ICH Q10 §3.2.2).'
      })
      return
    }

    try {
      setFeedbackMsg(null)
      await transitionCase({
        caseId: caseData.id,
        transition: 'CLOSE_CASE',
        rationale: closureRationale.trim() || 'All CAPA actions implemented and verified effective.'
      }).unwrap()
      setShowCloseModal(false)
      setFeedbackMsg({ type: 'success', text: 'Case successfully CLOSED.' })
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.data?.detail || 'Failed to close investigation'
      })
    }
  }

  return (
    <div style={{ maxWidth: '1200px', margin: '2rem auto', padding: '0 1.5rem' }}>
      {/* Header bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.25rem' }}>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 700, color: '#0f172a' }}>
              CAPA Action Plan & Effectiveness Tracking
            </h2>
            <span
              data-testid="capa-status-badge"
              style={{
                fontSize: '0.75rem',
                fontWeight: 700,
                padding: '0.25rem 0.65rem',
                borderRadius: '9999px',
                backgroundColor: caseData.status === 'CLOSED' ? '#dcfce7' : caseData.status === 'CAPA_APPROVED' ? '#f3e8ff' : '#e0f2fe',
                color: caseData.status === 'CLOSED' ? '#15803d' : caseData.status === 'CAPA_APPROVED' ? '#7e22ce' : '#0369a1'
              }}
            >
              {caseData.status}
            </span>
          </div>
          <p style={{ color: '#64748b', fontSize: '0.875rem' }}>
            ICH Q10 §3.2.2 Corrective and preventive actions with assigned ownership, implementation evidence, and effectiveness review
          </p>
        </div>

        {/* Action button cluster */}
        <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
          <button
            onClick={handleRunAiCapa}
            disabled={isGeneratingAi || caseData.status === 'CLOSED'}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              backgroundColor: '#eff6ff',
              color: '#1d4ed8',
              border: '1px solid #bfdbfe',
              padding: '0.5rem 0.85rem',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: isGeneratingAi || caseData.status === 'CLOSED' ? 'not-allowed' : 'pointer'
            }}
          >
            <Sparkles size={16} />
            {isGeneratingAi ? 'Drafting Actions...' : 'Draft CAPA Plan (AI)'}
          </button>

          <button
            onClick={handleOpenAdd}
            disabled={caseData.status === 'CLOSED'}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              backgroundColor: '#ffffff',
              color: '#334155',
              border: '1px solid #cbd5e1',
              padding: '0.5rem 0.85rem',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: caseData.status === 'CLOSED' ? 'not-allowed' : 'pointer'
            }}
          >
            <Plus size={16} />
            Add Action
          </button>

          {caseData.status !== 'CAPA_APPROVED' && caseData.status !== 'CLOSED' && (
            <button
              onClick={() => setShowApproveModal(true)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.4rem',
                backgroundColor: '#7c3aed',
                color: '#ffffff',
                border: 'none',
                padding: '0.5rem 0.85rem',
                borderRadius: '6px',
                fontSize: '0.8125rem',
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              <CheckCircle size={16} />
              Approve CAPA Plan
            </button>
          )}

          {caseData.status === 'CAPA_APPROVED' && (
            <button
              onClick={() => setShowCloseModal(true)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.4rem',
                backgroundColor: hasFailedAction ? '#94a3b8' : '#15803d',
                color: '#ffffff',
                border: 'none',
                padding: '0.5rem 0.85rem',
                borderRadius: '6px',
                fontSize: '0.8125rem',
                fontWeight: 600,
                cursor: hasFailedAction ? 'not-allowed' : 'pointer'
              }}
            >
              <FileCheck size={16} />
              Close Investigation
            </button>
          )}
        </div>
      </div>

      {/* Feedback message banner */}
      {feedbackMsg && (
        <div
          data-testid="capa-feedback-msg"
          style={{
            padding: '0.75rem 1rem',
            borderRadius: '6px',
            marginBottom: '1rem',
            fontSize: '0.875rem',
            backgroundColor: feedbackMsg.type === 'success' ? '#f0fdf4' : '#fef2f2',
            color: feedbackMsg.type === 'success' ? '#15803d' : '#b91c1c',
            border: `1px solid ${feedbackMsg.type === 'success' ? '#bbf7d0' : '#fecaca'}`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}
        >
          <span>{feedbackMsg.text}</span>
          <button
            onClick={() => setFeedbackMsg(null)}
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'inherit' }}
          >
            <X size={16} />
          </button>
        </div>
      )}

      {/* Effectiveness FAIL Alert Banner */}
      {hasFailedAction && (
        <div
          data-testid="capa-closure-blocked-alert"
          style={{
            padding: '1rem',
            borderRadius: '8px',
            backgroundColor: '#fef2f2',
            border: '1px solid #f87171',
            marginBottom: '1.5rem',
            display: 'flex',
            gap: '0.75rem',
            alignItems: 'flex-start'
          }}
        >
          <ShieldAlert size={22} color="#dc2626" style={{ flexShrink: 0, marginTop: '0.1rem' }} />
          <div>
            <h4 style={{ fontSize: '0.9375rem', fontWeight: 700, color: '#991b1b', marginBottom: '0.25rem' }}>
              Closure Blocked: Action Failed Effectiveness Review (ICH Q10 §3.2.2)
            </h4>
            <p style={{ fontSize: '0.8125rem', color: '#b91c1c', lineHeight: 1.4 }}>
              One or more corrective or preventive actions failed effectiveness verification. The Quality Unit cannot close this investigation until the cause is re-evaluated or a modified corrective action is verified effective.
            </p>
          </div>
        </div>
      )}

      {/* Case Closed Banner */}
      {caseData.status === 'CLOSED' && (
        <div
          data-testid="capa-closed-success-alert"
          style={{
            padding: '1rem',
            borderRadius: '8px',
            backgroundColor: '#f0fdf4',
            border: '1px solid #86efac',
            marginBottom: '1.5rem',
            display: 'flex',
            gap: '0.75rem',
            alignItems: 'center'
          }}
        >
          <CheckCircle size={22} color="#15803d" style={{ flexShrink: 0 }} />
          <div>
            <h4 style={{ fontSize: '0.9375rem', fontWeight: 700, color: '#14532d', marginBottom: '0.2rem' }}>
              Investigation Successfully Closed
            </h4>
            <p style={{ fontSize: '0.8125rem', color: '#166534' }}>
              All CAPA actions were executed with verified implementation evidence and certified effective by the Quality Unit.
            </p>
          </div>
        </div>
      )}

      {/* Action List */}
      {actions.length === 0 ? (
        <div
          style={{
            backgroundColor: '#ffffff',
            borderRadius: '8px',
            border: '1px dashed #cbd5e1',
            padding: '3rem 1.5rem',
            textAlign: 'center'
          }}
        >
          <AlertTriangle size={36} color="#94a3b8" style={{ margin: '0 auto 0.75rem' }} />
          <h3 style={{ fontSize: '1rem', fontWeight: 600, color: '#334155', marginBottom: '0.5rem' }}>
            No CAPA Actions Registered
          </h3>
          <p style={{ fontSize: '0.875rem', color: '#64748b', maxWidth: '500px', margin: '0 auto 1.25rem' }}>
            Draft actions using LangGraph AI based on confirmed primary causes, or create manual containment, corrective, and preventive actions.
          </p>
          <button
            onClick={handleRunAiCapa}
            disabled={isGeneratingAi}
            style={{
              backgroundColor: '#0284c7',
              color: '#ffffff',
              border: 'none',
              padding: '0.5rem 1rem',
              borderRadius: '6px',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            Draft Actions with AI
          </button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {actions.map((act) => {
            const linkedHypo = caseData.hypotheses.find((h) => h.id === act.hypothesis_id)
            return (
              <div
                key={act.id}
                data-testid={`capa-card-${act.id}`}
                style={{
                  backgroundColor: '#ffffff',
                  padding: '1.25rem',
                  borderRadius: '8px',
                  border: `1px solid ${
                    act.effectiveness_outcome === 'FAIL'
                      ? '#fca5a5'
                      : act.effectiveness_outcome === 'PASS'
                      ? '#86efac'
                      : '#e2e8f0'
                  }`,
                  boxShadow: 'var(--shadow-sm)'
                }}
              >
                {/* Top bar */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <span
                      style={{
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        padding: '0.2rem 0.5rem',
                        borderRadius: '4px',
                        backgroundColor:
                          act.action_type === 'PREVENTIVE'
                            ? '#f0fdf4'
                            : act.action_type === 'CONTAINMENT'
                            ? '#fffbeb'
                            : '#eff6ff',
                        color:
                          act.action_type === 'PREVENTIVE'
                            ? '#15803d'
                            : act.action_type === 'CONTAINMENT'
                            ? '#b45309'
                            : '#1d4ed8'
                      }}
                    >
                      {act.action_type}
                    </span>

                    <span
                      style={{
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        padding: '0.2rem 0.5rem',
                        borderRadius: '4px',
                        backgroundColor: '#f1f5f9',
                        color: '#475569'
                      }}
                    >
                      Status: {act.status}
                    </span>

                    <span
                      style={{
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        padding: '0.2rem 0.5rem',
                        borderRadius: '4px',
                        backgroundColor:
                          act.effectiveness_outcome === 'PASS'
                            ? '#dcfce7'
                            : act.effectiveness_outcome === 'FAIL'
                            ? '#fee2e2'
                            : '#f8fafc',
                        color:
                          act.effectiveness_outcome === 'PASS'
                            ? '#15803d'
                            : act.effectiveness_outcome === 'FAIL'
                            ? '#b91c1c'
                            : '#64748b',
                        border: `1px solid ${
                          act.effectiveness_outcome === 'PASS'
                            ? '#86efac'
                            : act.effectiveness_outcome === 'FAIL'
                            ? '#fca5a5'
                            : '#e2e8f0'
                        }`
                      }}
                    >
                      Outcome: {act.effectiveness_outcome}
                    </span>

                    <span
                      style={{
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        color: act.priority === 'CRITICAL' ? '#dc2626' : '#64748b'
                      }}
                    >
                      Priority: {act.priority}
                    </span>
                  </div>

                  {/* Actions buttons */}
                  {caseData.status !== 'CLOSED' && (
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                      {(act.status === 'DRAFT' || act.status === 'APPROVED') && (
                        <>
                          <button
                            onClick={() => handleOpenEdit(act)}
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: '0.25rem',
                              padding: '0.3rem 0.6rem',
                              fontSize: '0.75rem',
                              borderRadius: '4px',
                              border: '1px solid #cbd5e1',
                              backgroundColor: '#ffffff',
                              cursor: 'pointer',
                              color: '#334155'
                            }}
                          >
                            <Edit2 size={13} />
                            Edit
                          </button>

                          <button
                            onClick={() => handleOpenComplete(act)}
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: '0.25rem',
                              padding: '0.3rem 0.6rem',
                              fontSize: '0.75rem',
                              borderRadius: '4px',
                              border: '1px solid #cbd5e1',
                              backgroundColor: '#f8fafc',
                              cursor: 'pointer',
                              color: '#0369a1',
                              fontWeight: 600
                            }}
                          >
                            <Check size={13} />
                            Complete Action
                          </button>
                        </>
                      )}

                      {(act.status === 'COMPLETED' || act.status === 'VERIFIED') && (
                        <button
                          onClick={() => handleOpenVerify(act)}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.25rem',
                            padding: '0.3rem 0.6rem',
                            fontSize: '0.75rem',
                            borderRadius: '4px',
                            border: '1px solid #cbd5e1',
                            backgroundColor: act.effectiveness_outcome === 'FAIL' ? '#fee2e2' : '#f0fdf4',
                            cursor: 'pointer',
                            color: act.effectiveness_outcome === 'FAIL' ? '#b91c1c' : '#15803d',
                            fontWeight: 600
                          }}
                        >
                          <FileCheck size={13} />
                          {act.status === 'VERIFIED' ? 'Update Review' : 'Review Effectiveness'}
                        </button>
                      )}

                      {act.status === 'DRAFT' && (
                        <button
                          onClick={() => handleDelete(act.id)}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.25rem',
                            padding: '0.3rem 0.5rem',
                            fontSize: '0.75rem',
                            borderRadius: '4px',
                            border: '1px solid #fecaca',
                            backgroundColor: '#ffffff',
                            cursor: 'pointer',
                            color: '#dc2626'
                          }}
                        >
                          <Trash2 size={13} />
                        </button>
                      )}
                    </div>
                  )}
                </div>

                {/* Title & Description */}
                <h4 style={{ fontSize: '1rem', fontWeight: 600, color: '#0f172a', marginBottom: '0.35rem' }}>
                  {act.title}
                </h4>
                <p style={{ fontSize: '0.875rem', color: '#334155', marginBottom: '0.75rem', lineHeight: 1.45 }}>
                  {act.description}
                </p>

                {/* Linked hypothesis */}
                {linkedHypo && (
                  <div style={{ backgroundColor: '#f8fafc', padding: '0.5rem 0.75rem', borderRadius: '4px', marginBottom: '0.75rem', fontSize: '0.8125rem', color: '#475569' }}>
                    <span style={{ fontWeight: 600, color: '#0284c7' }}>Addresses Cause: </span>
                    {linkedHypo.statement}
                  </div>
                )}

                {/* Metadata details */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem', fontSize: '0.8125rem', color: '#64748b', borderTop: '1px solid #f1f5f9', paddingTop: '0.75rem' }}>
                  <div>
                    <span style={{ color: '#94a3b8', display: 'block', fontSize: '0.75rem' }}>OWNER</span>
                    <strong style={{ color: act.owner_name ? '#0f172a' : '#dc2626' }}>
                      {act.owner_name || 'UNASSIGNED'}
                    </strong>{' '}
                    {act.owner_role && `(${act.owner_role})`}
                  </div>
                  <div>
                    <span style={{ color: '#94a3b8', display: 'block', fontSize: '0.75rem' }}>DUE DATE</span>
                    <strong style={{ color: act.due_date ? '#0f172a' : '#dc2626' }}>
                      {act.due_date || 'UNSET'}
                    </strong>
                  </div>
                  <div>
                    <span style={{ color: '#94a3b8', display: 'block', fontSize: '0.75rem' }}>VERIFICATION METRIC</span>
                    <strong style={{ color: '#0f172a' }}>{act.verification_metric || 'Standard inspection'}</strong>
                  </div>
                  <div>
                    <span style={{ color: '#94a3b8', display: 'block', fontSize: '0.75rem' }}>EFFECTIVENESS WINDOW</span>
                    <strong style={{ color: '#0f172a' }}>{act.effectiveness_window_days} days</strong>
                  </div>
                </div>

                {/* Implementation Evidence block */}
                {act.implementation_evidence && (
                  <div style={{ marginTop: '0.75rem', padding: '0.65rem 0.85rem', backgroundColor: '#f0fdf4', borderRadius: '6px', border: '1px solid #bbf7d0', fontSize: '0.8125rem' }}>
                    <div style={{ fontWeight: 600, color: '#15803d', marginBottom: '0.2rem' }}>
                      Implementation Evidence:
                    </div>
                    <div style={{ color: '#166534' }}>{act.implementation_evidence}</div>
                  </div>
                )}

                {/* Reviewer Notes block */}
                {act.reviewer_notes && (
                  <div style={{ marginTop: '0.5rem', padding: '0.65rem 0.85rem', backgroundColor: act.effectiveness_outcome === 'FAIL' ? '#fef2f2' : '#f8fafc', borderRadius: '6px', border: `1px solid ${act.effectiveness_outcome === 'FAIL' ? '#fecaca' : '#e2e8f0'}`, fontSize: '0.8125rem' }}>
                    <div style={{ fontWeight: 600, color: act.effectiveness_outcome === 'FAIL' ? '#b91c1c' : '#334155', marginBottom: '0.2rem' }}>
                      Reviewer Effectiveness Notes:
                    </div>
                    <div style={{ color: act.effectiveness_outcome === 'FAIL' ? '#991b1b' : '#475569' }}>
                      {act.reviewer_notes}
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {/* MODAL: Add Action */}
      {showAddModal && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(15, 23, 42, 0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, padding: '1rem' }}>
          <div style={{ backgroundColor: '#ffffff', borderRadius: '8px', maxWidth: '600px', width: '100%', maxHeight: '90vh', overflowY: 'auto', padding: '1.5rem', boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1)' }}>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '1rem', color: '#0f172a' }}>
              Add CAPA Action
            </h3>
            <form onSubmit={handleSaveNewAction} style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Action Type</label>
                <select
                  value={actionForm.action_type}
                  onChange={(e) => setActionForm({ ...actionForm, action_type: e.target.value as any })}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                >
                  <option value="CONTAINMENT">CONTAINMENT (Immediate risk barrier)</option>
                  <option value="CORRECTIVE">CORRECTIVE (Eliminate root cause)</option>
                  <option value="PREVENTIVE">PREVENTIVE (Prevent recurrence across site)</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Title</label>
                <input
                  type="text"
                  required
                  value={actionForm.title}
                  onChange={(e) => setActionForm({ ...actionForm, title: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  placeholder="e.g. Upgrade filtration gasket to USP Class VI"
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Description</label>
                <textarea
                  required
                  rows={3}
                  value={actionForm.description}
                  onChange={(e) => setActionForm({ ...actionForm, description: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  placeholder="Detailed execution instructions and criteria"
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Assigned Owner</label>
                  <input
                    type="text"
                    required
                    value={actionForm.owner_name}
                    onChange={(e) => setActionForm({ ...actionForm, owner_name: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                    placeholder="e.g. Dr. Jane Smith"
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Owner Role</label>
                  <input
                    type="text"
                    value={actionForm.owner_role}
                    onChange={(e) => setActionForm({ ...actionForm, owner_role: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                    placeholder="e.g. Maintenance Lead"
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Due Date</label>
                  <input
                    type="date"
                    required
                    value={actionForm.due_date}
                    onChange={(e) => setActionForm({ ...actionForm, due_date: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Priority</label>
                  <select
                    value={actionForm.priority}
                    onChange={(e) => setActionForm({ ...actionForm, priority: e.target.value as any })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  >
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Verification Metric</label>
                <input
                  type="text"
                  value={actionForm.verification_metric}
                  onChange={(e) => setActionForm({ ...actionForm, verification_metric: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  placeholder="e.g. Zero leakages observed across 10 consecutive API batches"
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.75rem' }}>
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: '1px solid #cbd5e1', backgroundColor: '#ffffff', cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isCreating}
                  style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: 'none', backgroundColor: '#0284c7', color: '#ffffff', fontWeight: 600, cursor: 'pointer' }}
                >
                  Create Action
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: Edit Action */}
      {editingAction && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(15, 23, 42, 0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, padding: '1rem' }}>
          <div style={{ backgroundColor: '#ffffff', borderRadius: '8px', maxWidth: '600px', width: '100%', maxHeight: '90vh', overflowY: 'auto', padding: '1.5rem', boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1)' }}>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '1rem', color: '#0f172a' }}>
              Edit Action: {editingAction.title}
            </h3>
            <form onSubmit={handleSaveEdit} style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Title</label>
                <input
                  type="text"
                  required
                  value={actionForm.title}
                  onChange={(e) => setActionForm({ ...actionForm, title: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Description</label>
                <textarea
                  rows={3}
                  value={actionForm.description}
                  onChange={(e) => setActionForm({ ...actionForm, description: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Assigned Owner</label>
                  <input
                    type="text"
                    value={actionForm.owner_name}
                    onChange={(e) => setActionForm({ ...actionForm, owner_name: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Owner Role</label>
                  <input
                    type="text"
                    value={actionForm.owner_role}
                    onChange={(e) => setActionForm({ ...actionForm, owner_role: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Due Date</label>
                  <input
                    type="date"
                    value={actionForm.due_date}
                    onChange={(e) => setActionForm({ ...actionForm, due_date: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Priority</label>
                  <select
                    value={actionForm.priority}
                    onChange={(e) => setActionForm({ ...actionForm, priority: e.target.value as any })}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                  >
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: '#475569', marginBottom: '0.25rem' }}>Verification Metric</label>
                <input
                  type="text"
                  data-testid="edit-verification-metric-input"
                  value={actionForm.verification_metric}
                  onChange={(e) => setActionForm({ ...actionForm, verification_metric: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid #cbd5e1' }}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.75rem' }}>
                <button
                  type="button"
                  onClick={() => setEditingAction(null)}
                  style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: '1px solid #cbd5e1', backgroundColor: '#ffffff', cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isUpdating}
                  style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: 'none', backgroundColor: '#0284c7', color: '#ffffff', fontWeight: 600, cursor: 'pointer' }}
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: Complete Action (Implementation Evidence) */}
      {completingAction && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(15, 23, 42, 0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, padding: '1rem' }}>
          <div style={{ backgroundColor: '#ffffff', borderRadius: '8px', maxWidth: '550px', width: '100%', padding: '1.5rem', boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1)' }}>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '0.5rem', color: '#0f172a' }}>
              Complete CAPA Action
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              ICH Q10 requires documented implementation evidence verifying that this action was fully executed.
            </p>
            <form onSubmit={handleSaveCompletion}>
              <div style={{ marginBottom: '1rem' }}>
                <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.35rem' }}>
                  Implementation Evidence (Required)
                </label>
                <textarea
                  required
                  rows={4}
                  value={implementationEvidence}
                  onChange={(e) => setImplementationEvidence(e.target.value)}
                  placeholder="e.g. Completed maintenance work order WO-88392. Replaced PTFE seal with FDA-compliant EPDM gasket. Leak test performed at 2.5 bar with 0 psi pressure decay over 60 mins."
                  style={{ width: '100%', padding: '0.6rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
                <button
                  type="button"
                  onClick={() => setCompletingAction(null)}
                  style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: '1px solid #cbd5e1', backgroundColor: '#ffffff', cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isUpdating}
                  style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: 'none', backgroundColor: '#15803d', color: '#ffffff', fontWeight: 600, cursor: 'pointer' }}
                >
                  Confirm Implementation
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: Verify Effectiveness */}
      {verifyingAction && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(15, 23, 42, 0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, padding: '1rem' }}>
          <div style={{ backgroundColor: '#ffffff', borderRadius: '8px', maxWidth: '550px', width: '100%', padding: '1.5rem', boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1)' }}>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '0.5rem', color: '#0f172a' }}>
              Effectiveness Review (ICH Q10 §3.2.2)
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              Evaluate whether the corrective or preventive action eliminated the root cause without unintended adverse effects.
            </p>
            <form onSubmit={handleSaveVerification}>
              <div style={{ marginBottom: '1rem' }}>
                <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.5rem' }}>
                  Effectiveness Outcome
                </label>
                <div style={{ display: 'flex', gap: '1rem' }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontSize: '0.875rem' }}>
                    <input
                      type="radio"
                      name="outcome"
                      value="PASS"
                      checked={effectivenessOutcome === 'PASS'}
                      onChange={() => setEffectivenessOutcome('PASS')}
                    />
                    <span style={{ color: '#15803d', fontWeight: 600 }}>PASS (Effective)</span>
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontSize: '0.875rem' }}>
                    <input
                      type="radio"
                      name="outcome"
                      value="FAIL"
                      checked={effectivenessOutcome === 'FAIL'}
                      onChange={() => setEffectivenessOutcome('FAIL')}
                    />
                    <span style={{ color: '#dc2626', fontWeight: 600 }}>FAIL (Not Effective / Blocks Closure)</span>
                  </label>
                </div>
              </div>

              <div style={{ marginBottom: '1rem' }}>
                <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.35rem' }}>
                  Reviewer Notes / Verification Data
                </label>
                <textarea
                  rows={3}
                  value={reviewerNotes}
                  onChange={(e) => setReviewerNotes(e.target.value)}
                  placeholder="e.g. Reviewed 5 consecutive post-implementation batch records. Yield within 99.2-99.8%, no seal leaks detected."
                  style={{ width: '100%', padding: '0.6rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
                <button
                  type="button"
                  onClick={() => setVerifyingAction(null)}
                  style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: '1px solid #cbd5e1', backgroundColor: '#ffffff', cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isUpdating}
                  style={{
                    padding: '0.5rem 1rem',
                    borderRadius: '6px',
                    border: 'none',
                    backgroundColor: effectivenessOutcome === 'PASS' ? '#15803d' : '#dc2626',
                    color: '#ffffff',
                    fontWeight: 600,
                    cursor: 'pointer'
                  }}
                >
                  Save Effectiveness Review
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: Approve Plan */}
      {showApproveModal && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(15, 23, 42, 0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, padding: '1rem' }}>
          <div style={{ backgroundColor: '#ffffff', borderRadius: '8px', maxWidth: '500px', width: '100%', padding: '1.5rem', boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1)' }}>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '0.5rem', color: '#0f172a' }}>
              Approve CAPA Plan
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              {actions.length === 0
                ? 'No actions are registered. Under ICH Q10, closing without CAPA requires a documented rationale.'
                : `Approve the plan of ${actions.length} action(s). Each action must have an assigned owner and due date.`}
            </p>

            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.35rem' }}>
                Reviewer Rationale
              </label>
              <textarea
                rows={3}
                value={approveRationale}
                onChange={(e) => setApproveRationale(e.target.value)}
                placeholder={actions.length === 0 ? "Document why no CAPA is required for this deviation..." : "Quality unit approval comments..."}
                style={{ width: '100%', padding: '0.6rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                type="button"
                onClick={() => setShowApproveModal(false)}
                style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: '1px solid #cbd5e1', backgroundColor: '#ffffff', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleApprovePlan}
                disabled={isTransitioning}
                style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: 'none', backgroundColor: '#7c3aed', color: '#ffffff', fontWeight: 600, cursor: 'pointer' }}
              >
                Confirm Approval
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: Close Investigation */}
      {showCloseModal && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(15, 23, 42, 0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, padding: '1rem' }}>
          <div style={{ backgroundColor: '#ffffff', borderRadius: '8px', maxWidth: '500px', width: '100%', padding: '1.5rem', boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.1)' }}>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '0.5rem', color: '#0f172a' }}>
              Close Investigation (ICH Q7 §2 / ICH Q10 §3.2.2)
            </h3>
            <p style={{ fontSize: '0.8125rem', color: '#64748b', marginBottom: '1rem' }}>
              Verify that all corrective and preventive actions are fully verified and effective before formal closure.
            </p>

            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.35rem' }}>
                Closure Summary Rationale (Required)
              </label>
              <textarea
                required
                rows={3}
                value={closureRationale}
                onChange={(e) => setClosureRationale(e.target.value)}
                placeholder="e.g. Investigation completed, primary cause remediated, all CAPA actions verified effective with passing metrics. Approved for formal closure."
                style={{ width: '100%', padding: '0.6rem', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.875rem' }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
              <button
                type="button"
                onClick={() => setShowCloseModal(false)}
                style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: '1px solid #cbd5e1', backgroundColor: '#ffffff', cursor: 'pointer' }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleCloseCase}
                disabled={isTransitioning}
                style={{ padding: '0.5rem 1rem', borderRadius: '6px', border: 'none', backgroundColor: '#15803d', color: '#ffffff', fontWeight: 600, cursor: 'pointer' }}
              >
                Close Case
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
