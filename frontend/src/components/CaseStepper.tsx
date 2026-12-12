import React from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { RootState } from '../store/index.ts'
import { setActiveStep, CaseStep } from '../store/caseSlice.ts'
import { FileText, Database, GitFork, CheckSquare, Clock, LucideIcon } from 'lucide-react'

const steps: { id: CaseStep; label: string; icon: LucideIcon }[] = [
  { id: 'intake', label: '1. Deviation Intake', icon: FileText },
  { id: 'evidence', label: '2. Evidence Register', icon: Database },
  { id: 'rca', label: '3. Root Cause Analysis', icon: GitFork },
  { id: 'capa', label: '4. CAPA & Actions', icon: CheckSquare },
  { id: 'history', label: '5. Audit History', icon: Clock },
]

export const CaseStepper: React.FC = () => {
  const dispatch = useDispatch()
  const activeStep = useSelector((state: RootState) => state.caseUi.activeStep)

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      backgroundColor: '#ffffff',
      borderBottom: '1px solid #e2e8f0',
      padding: '0.5rem 1.5rem',
      gap: '0.5rem',
      overflowX: 'auto'
    }}>
      {steps.map((step, idx) => {
        const Icon = step.icon
        const isActive = activeStep === step.id
        return (
          <React.Fragment key={step.id}>
            <button
              onClick={() => dispatch(setActiveStep(step.id))}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.4rem',
                padding: '0.5rem 0.85rem',
                border: 'none',
                backgroundColor: isActive ? '#e0f2fe' : 'transparent',
                color: isActive ? '#0369a1' : '#64748b',
                fontWeight: isActive ? 600 : 500,
                fontSize: '0.8125rem',
                borderRadius: '6px',
              }}
            >
              <Icon size={16} />
              <span>{step.label}</span>
            </button>
            {idx < steps.length - 1 && (
              <span style={{ color: '#cbd5e1', fontSize: '0.875rem' }}>›</span>
            )}
          </React.Fragment>
        )
      })}
    </div>
  )
}
