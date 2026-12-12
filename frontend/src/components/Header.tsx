import React from 'react'
import { useGetHealthQuery } from '../store/api.ts'
import { Activity, ShieldCheck, UserCheck, Plus } from 'lucide-react'
import { useDispatch } from 'react-redux'
import { setIsCreatingCase, setSelectedCaseId } from '../store/caseSlice.ts'

interface HeaderProps {
  activeCaseReference?: string
  activeCaseStatus?: string
}

export const Header: React.FC<HeaderProps> = ({ activeCaseReference, activeCaseStatus }) => {
  const { data: health, isLoading } = useGetHealthQuery()
  const dispatch = useDispatch()

  return (
    <header style={{
      backgroundColor: '#0f172a',
      color: '#ffffff',
      padding: '0.75rem 1.5rem',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      borderBottom: '1px solid #1e293b'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        <div 
          onClick={() => dispatch(setSelectedCaseId(null))}
          style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}
        >
          <div style={{
            backgroundColor: '#0284c7',
            padding: '0.4rem',
            borderRadius: '6px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}>
            <ShieldCheck size={20} color="#ffffff" />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: '1rem', letterSpacing: '-0.025em' }}>
              Pharma RCA & CAPA
            </div>
            <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
              ICH Q7 / Q10 Quality Investigation Platform
            </div>
          </div>
        </div>

        {activeCaseReference && (
          <div style={{
            marginLeft: '1rem',
            paddingLeft: '1rem',
            borderLeft: '1px solid #334155',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem'
          }}>
            <span style={{ fontSize: '0.75rem', color: '#94a3b8' }}>Active Case:</span>
            <span style={{ fontWeight: 600, fontSize: '0.875rem' }} className="mono">{activeCaseReference}</span>
            {activeCaseStatus && (
              <span style={{
                fontSize: '0.7rem',
                padding: '0.15rem 0.5rem',
                borderRadius: '4px',
                backgroundColor: activeCaseStatus === 'CLOSED' ? '#166534' : activeCaseStatus === 'DRAFT' ? '#854d0e' : '#0369a1',
                color: '#ffffff',
                fontWeight: 600
              }}>
                {activeCaseStatus}
              </span>
            )}
          </div>
        )}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        <button
          onClick={() => dispatch(setIsCreatingCase(true))}
          data-testid="header-new-case-btn"
          aria-label="New Investigation"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.35rem',
            backgroundColor: '#0284c7',
            color: '#ffffff',
            border: 'none',
            padding: '0.4rem 0.75rem',
            fontSize: '0.8125rem',
            fontWeight: 500,
            borderRadius: '6px',
            cursor: 'pointer',
          }}
        >
          <Plus size={16} />
          New Investigation
        </button>

        {/* Health Indicator */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.4rem',
          backgroundColor: '#1e293b',
          padding: '0.35rem 0.75rem',
          borderRadius: '6px',
          fontSize: '0.75rem'
        }}>
          <Activity size={14} color={isLoading ? '#94a3b8' : health?.database ? '#4ade80' : '#f87171'} />
          <span style={{ color: '#94a3b8' }}>API:</span>
          <span style={{ fontWeight: 600, color: health?.database ? '#4ade80' : '#f87171' }}>
            {isLoading ? 'Checking...' : health?.database ? 'PostgreSQL Online' : 'Degraded'}
          </span>
          <span style={{ color: '#64748b' }}>|</span>
          <span style={{ color: '#94a3b8' }}>AI:</span>
          <span style={{ color: '#38bdf8' }} className="mono">{health?.model?.split('/').pop() || 'gpt-oss-20b'}</span>
        </div>

        {/* Actor */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.4rem',
          backgroundColor: '#1e293b',
          padding: '0.35rem 0.75rem',
          borderRadius: '6px',
          fontSize: '0.75rem'
        }}>
          <UserCheck size={14} color="#38bdf8" />
          <span style={{ color: '#94a3b8' }}>Reviewer:</span>
          <span style={{ fontWeight: 600, color: '#f1f5f9' }}>local-reviewer</span>
        </div>
      </div>
    </header>
  )
}
