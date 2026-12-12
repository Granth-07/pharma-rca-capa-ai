import React from 'react'
import { useSelector, useDispatch } from 'react-redux'
import { RootState } from '../store/index.ts'
import { useGetCaseQuery, useGetEventsQuery } from '../store/api.ts'
import { setSelectedCaseId } from '../store/caseSlice.ts'
import { Header } from './Header.tsx'
import { CaseStepper } from './CaseStepper.tsx'
import { IntakeScreen } from './IntakeScreen.tsx'
import { EvidenceScreen } from './EvidenceScreen.tsx'
import { RcaScreen } from './RcaScreen.tsx'
import { CapaScreen } from './CapaScreen.tsx'
import { ArrowLeft, Clock, AlertCircle } from 'lucide-react'

export const CaseWorkspace: React.FC = () => {
  const dispatch = useDispatch()
  const selectedCaseId = useSelector((state: RootState) => state.caseUi.selectedCaseId)
  const activeStep = useSelector((state: RootState) => state.caseUi.activeStep)

  const { data: caseData, isLoading, error } = useGetCaseQuery(selectedCaseId!, {
    skip: !selectedCaseId,
  })

  const { data: events } = useGetEventsQuery(selectedCaseId!, {
    skip: !selectedCaseId || activeStep !== 'history',
  })

  if (isLoading) {
    return (
      <div>
        <Header />
        <div style={{ textAlign: 'center', padding: '4rem', color: '#64748b' }}>
          Loading investigation case workspace...
        </div>
      </div>
    )
  }

  if (error || !caseData) {
    return (
      <div>
        <Header />
        <div style={{ maxWidth: '800px', margin: '3rem auto', padding: '1.5rem', backgroundColor: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', color: '#991b1b' }}>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '0.5rem' }}>
            <AlertCircle size={20} />
            <strong>Case Not Found</strong>
          </div>
          <button
            onClick={() => dispatch(setSelectedCaseId(null))}
            style={{ marginTop: '0.5rem', padding: '0.4rem 0.8rem', backgroundColor: '#ffffff', border: '1px solid #cbd5e1' }}
          >
            Back to Case Register
          </button>
        </div>
      </div>
    )
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Header activeCaseReference={caseData.reference} activeCaseStatus={caseData.status} />
      
      {/* Sub-header navigation */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0.5rem 1.5rem',
        backgroundColor: '#ffffff',
        borderBottom: '1px solid #e2e8f0'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <button
            onClick={() => dispatch(setSelectedCaseId(null))}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              border: 'none',
              background: 'transparent',
              color: '#0284c7',
              fontWeight: 600,
              fontSize: '0.8125rem'
            }}
          >
            <ArrowLeft size={16} /> All Deviations
          </button>
          <span style={{ color: '#cbd5e1' }}>|</span>
          <span style={{ fontWeight: 600, fontSize: '0.875rem', color: '#0f172a' }}>
            {caseData.title}
          </span>
        </div>
        <div style={{ fontSize: '0.75rem', color: '#64748b' }} className="mono">
          Case ID: {caseData.id.slice(0, 8)}... | Revision: {caseData.current_revision}
        </div>
      </div>

      <CaseStepper />

      {/* Main Workspace Step Render */}
      <main style={{ flex: 1, backgroundColor: '#f8fafc' }}>
        {activeStep === 'intake' && <IntakeScreen caseData={caseData} />}
        {activeStep === 'evidence' && <EvidenceScreen caseData={caseData} />}
        {activeStep === 'rca' && <RcaScreen caseData={caseData} />}

        {activeStep === 'capa' && <CapaScreen caseData={caseData} />}

        {activeStep === 'history' && (
          <div style={{ maxWidth: '900px', margin: '2rem auto', padding: '0 1.5rem' }}>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 700, marginBottom: '0.5rem', color: '#0f172a' }}>
              Chronological Audit Trail
            </h2>
            <p style={{ color: '#64748b', fontSize: '0.875rem', marginBottom: '1.5rem' }}>
              Immutable record of all reviewer decisions, edits, and state transitions
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {events?.map((ev) => (
                <div key={ev.id} style={{ display: 'flex', gap: '1rem', backgroundColor: '#ffffff', padding: '1rem', borderRadius: '6px', border: '1px solid #e2e8f0' }}>
                  <Clock size={16} color="#64748b" style={{ marginTop: '0.2rem' }} />
                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
                      <span style={{ fontWeight: 600, fontSize: '0.8125rem', color: '#0284c7' }}>{ev.event_type}</span>
                      <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                        {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </div>
                    <div style={{ fontSize: '0.8125rem', color: '#475569' }}>
                      Actor: <span className="mono" style={{ fontWeight: 500 }}>{ev.actor}</span>
                    </div>
                    {ev.note && (
                      <div style={{ fontSize: '0.8125rem', color: '#64748b', marginTop: '0.25rem', fontStyle: 'italic' }}>
                        "{ev.note}"
                      </div>
                    )}
                    {ev.delta && Object.keys(ev.delta).length > 0 && (
                      <div style={{ fontSize: '0.75rem', color: '#475569', marginTop: '0.4rem', backgroundColor: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: '4px', padding: '0.35rem 0.6rem' }} className="mono">
                        {Object.entries(ev.delta).map(([k, v]: [string, any]) => (
                          <div key={k}>
                            <strong>{k}:</strong> {typeof v === 'object' && v !== null && 'old' in v ? `${v.old} → ${v.new}` : JSON.stringify(v)}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
