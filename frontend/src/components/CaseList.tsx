import React, { useState } from 'react'
import { useGetCasesQuery } from '../store/api.ts'
import { useDispatch } from 'react-redux'
import { setSelectedCaseId, setIsCreatingCase } from '../store/caseSlice.ts'
import { Search, Plus, AlertCircle, Calendar, RefreshCw } from 'lucide-react'

export const CaseList: React.FC = () => {
  const dispatch = useDispatch()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')

  const { data: cases, isLoading, error, refetch } = useGetCasesQuery({
    search: search || undefined,
    status: statusFilter || undefined,
  })

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'DRAFT': return { bg: '#fef3c7', text: '#92400e' }
      case 'IN_INVESTIGATION': return { bg: '#e0f2fe', text: '#0369a1' }
      case 'RCA_REVIEWED': return { bg: '#ede9fe', text: '#6d28d9' }
      case 'CAPA_APPROVED': return { bg: '#ccfbf1', text: '#0f766e' }
      case 'CLOSED': return { bg: '#dcfce7', text: '#15803d' }
      default: return { bg: '#f1f5f9', text: '#475569' }
    }
  }

  return (
    <div style={{ maxWidth: '1200px', margin: '2rem auto', padding: '0 1.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 700, color: '#0f172a' }}>Deviation Investigations</h1>
          <p style={{ color: '#64748b', fontSize: '0.875rem' }}>
            ICH Q7/Q10 API Non-Conformance Register & Root Cause Analyses
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button
            onClick={() => refetch()}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              backgroundColor: '#ffffff',
              border: '1px solid #cbd5e1',
              padding: '0.5rem 0.75rem',
              fontSize: '0.8125rem',
              color: '#475569'
            }}
          >
            <RefreshCw size={14} /> Refresh
          </button>
          <button
            onClick={() => dispatch(setIsCreatingCase(true))}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              backgroundColor: '#0284c7',
              color: '#ffffff',
              border: 'none',
              padding: '0.5rem 1rem',
              fontSize: '0.875rem',
              fontWeight: 600,
            }}
          >
            <Plus size={16} /> New Investigation
          </button>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div style={{
        display: 'flex',
        gap: '1rem',
        backgroundColor: '#ffffff',
        padding: '1rem',
        borderRadius: '8px',
        border: '1px solid #e2e8f0',
        marginBottom: '1.5rem'
      }}>
        <div style={{ flex: 1, position: 'relative' }}>
          <Search size={16} style={{ position: 'absolute', left: '0.75rem', top: '50%', transform: 'translateY(-50%)', color: '#94a3b8' }} />
          <input
            type="text"
            placeholder="Search by reference (DEV-2026-...) or deviation title..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{ width: '100%', paddingLeft: '2.25rem' }}
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          style={{ width: '200px' }}
        >
          <option value="">All Statuses</option>
          <option value="DRAFT">Draft Intake</option>
          <option value="IN_INVESTIGATION">In Investigation</option>
          <option value="RCA_REVIEWED">RCA Reviewed</option>
          <option value="CAPA_APPROVED">CAPA Approved</option>
          <option value="CLOSED">Closed & Verified</option>
        </select>
      </div>

      {/* Case List Table / Cards */}
      {isLoading ? (
        <div style={{ textAlign: 'center', padding: '3rem', color: '#64748b' }}>
          Loading deviation records from PostgreSQL...
        </div>
      ) : error ? (
        <div style={{
          padding: '1.5rem',
          backgroundColor: '#fef2f2',
          border: '1px solid #fecaca',
          borderRadius: '8px',
          color: '#991b1b',
          display: 'flex',
          gap: '0.75rem',
          alignItems: 'center'
        }}>
          <AlertCircle size={20} />
          <div>
            <strong>Unable to load cases from database.</strong> Verify API and database services are running.
          </div>
        </div>
      ) : cases?.length === 0 ? (
        <div style={{
          textAlign: 'center',
          padding: '3rem',
          backgroundColor: '#ffffff',
          borderRadius: '8px',
          border: '1px dashed #cbd5e1',
          color: '#64748b'
        }}>
          No deviation cases found matching your criteria. Initialize a new case to start an investigation.
        </div>
      ) : (
        <div style={{
          backgroundColor: '#ffffff',
          borderRadius: '8px',
          border: '1px solid #e2e8f0',
          overflow: 'hidden',
          boxShadow: 'var(--shadow-sm)'
        }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.875rem' }}>
            <thead>
              <tr style={{ backgroundColor: '#f8fafc', borderBottom: '1px solid #e2e8f0', color: '#475569' }}>
                <th style={{ padding: '0.75rem 1rem', fontWeight: 600 }}>Reference</th>
                <th style={{ padding: '0.75rem 1rem', fontWeight: 600 }}>Deviation Title</th>
                <th style={{ padding: '0.75rem 1rem', fontWeight: 600 }}>Severity</th>
                <th style={{ padding: '0.75rem 1rem', fontWeight: 600 }}>Status</th>
                <th style={{ padding: '0.75rem 1rem', fontWeight: 600 }}>Revision</th>
                <th style={{ padding: '0.75rem 1rem', fontWeight: 600 }}>Updated</th>
                <th style={{ padding: '0.75rem 1rem', fontWeight: 600, textAlign: 'right' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {cases?.map((c) => {
                const statusStyle = getStatusColor(c.status)
                return (
                  <tr
                    key={c.id}
                    onClick={() => dispatch(setSelectedCaseId(c.id))}
                    style={{
                      borderBottom: '1px solid #f1f5f9',
                      cursor: 'pointer',
                      transition: 'background-color 0.15s'
                    }}
                    onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = '#f8fafc')}
                    onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'transparent')}
                  >
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 600, color: '#0284c7' }} className="mono">
                      {c.reference}
                    </td>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 500, color: '#0f172a' }}>
                      {c.title}
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <span style={{
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        padding: '0.15rem 0.5rem',
                        borderRadius: '4px',
                        backgroundColor: c.severity === 'CRITICAL' ? '#fef2f2' : c.severity === 'MAJOR' ? '#fffbeb' : '#f0fdf4',
                        color: c.severity === 'CRITICAL' ? '#b91c1c' : c.severity === 'MAJOR' ? '#b45309' : '#15803d',
                      }}>
                        {c.severity}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <span style={{
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        padding: '0.2rem 0.6rem',
                        borderRadius: '4px',
                        backgroundColor: statusStyle.bg,
                        color: statusStyle.text
                      }}>
                        {c.status.replace('_', ' ')}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem 1rem', color: '#64748b' }} className="mono">
                      rev {c.current_revision}
                    </td>
                    <td style={{ padding: '0.75rem 1rem', color: '#64748b', fontSize: '0.8125rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                        <Calendar size={13} />
                        {new Date(c.updated_at).toLocaleDateString()}
                      </div>
                    </td>
                    <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          dispatch(setSelectedCaseId(c.id))
                        }}
                        style={{
                          padding: '0.35rem 0.75rem',
                          backgroundColor: '#e0f2fe',
                          color: '#0369a1',
                          border: 'none',
                          fontWeight: 600,
                          fontSize: '0.8125rem'
                        }}
                      >
                        Open Workspace
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
