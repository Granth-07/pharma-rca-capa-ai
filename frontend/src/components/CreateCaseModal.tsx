import React, { useState, useEffect, useRef } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { RootState } from '../store/index.ts'
import { setIsCreatingCase, setSelectedCaseId, setActiveStep } from '../store/caseSlice.ts'
import { useCreateCaseMutation } from '../store/api.ts'
import { X, PlusCircle, AlertCircle } from 'lucide-react'

export const CreateCaseModal: React.FC = () => {
  const dispatch = useDispatch()
  const isCreating = useSelector((state: RootState) => state.caseUi.isCreatingCase)
  const [createCase, { isLoading }] = useCreateCaseMutation()

  const [title, setTitle] = useState('')
  const [reference, setReference] = useState('')
  const [severity, setSeverity] = useState<'CRITICAL' | 'MAJOR' | 'MINOR'>('MAJOR')
  const [errorMsg, setErrorMsg] = useState('')

  const titleInputRef = useRef<HTMLInputElement>(null)

  // Focus input on mount and handle Escape key
  useEffect(() => {
    if (isCreating) {
      setTimeout(() => {
        titleInputRef.current?.focus()
      }, 50)

      const handleKeyDown = (e: KeyboardEvent) => {
        if (e.key === 'Escape') {
          handleCancel()
        }
      }
      window.addEventListener('keydown', handleKeyDown)
      return () => window.removeEventListener('keydown', handleKeyDown)
    }
  }, [isCreating])

  if (!isCreating) return null

  const handleCancel = () => {
    dispatch(setIsCreatingCase(false))
    setTitle('')
    setReference('')
    setErrorMsg('')
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!title.trim()) {
      setErrorMsg('Deviation title is required.')
      return
    }

    setErrorMsg('')
    try {
      const res = await createCase({
        title: title.trim(),
        reference: reference.trim() || undefined,
        severity,
      }).unwrap()

      dispatch(setIsCreatingCase(false))
      dispatch(setSelectedCaseId(res.id))
      dispatch(setActiveStep('intake'))
      setTitle('')
      setReference('')
    } catch (err: any) {
      setErrorMsg(err?.data?.detail || 'Failed to initialize deviation case.')
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="modal-title"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(15, 23, 42, 0.65)',
        backdropFilter: 'blur(3px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 9999,
        padding: '1rem',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) handleCancel()
      }}
    >
      <div
        style={{
          backgroundColor: '#ffffff',
          borderRadius: '10px',
          width: '100%',
          maxWidth: '560px',
          padding: '1.75rem',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
          border: '1px solid #cbd5e1',
          animation: 'fadeIn 0.15s ease-out',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '1.25rem',
            borderBottom: '1px solid #f1f5f9',
            paddingBottom: '0.75rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <PlusCircle size={20} color="#0284c7" />
            <h2 id="modal-title" style={{ fontSize: '1.15rem', fontWeight: 700, color: '#0f172a' }}>
              Initialize New Deviation Investigation
            </h2>
          </div>
          <button
            type="button"
            onClick={handleCancel}
            aria-label="Close modal"
            style={{
              background: 'none',
              border: 'none',
              color: '#94a3b8',
              cursor: 'pointer',
              padding: '0.25rem',
              borderRadius: '4px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <X size={18} />
          </button>
        </div>

        {errorMsg && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.75rem',
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              borderRadius: '6px',
              color: '#991b1b',
              fontSize: '0.8125rem',
              marginBottom: '1rem',
            }}
          >
            <AlertCircle size={16} />
            <span>{errorMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: '1rem' }}>
            <label
              htmlFor="deviation-title-input"
              style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.35rem' }}
            >
              Deviation Title *
            </label>
            <input
              id="deviation-title-input"
              ref={titleInputRef}
              type="text"
              required
              placeholder="e.g. Exothermic Temperature Excursion in Reactor R-102 during Coupling"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              style={{
                width: '100%',
                padding: '0.6rem 0.75rem',
                fontSize: '0.875rem',
                borderRadius: '6px',
                border: '1px solid #cbd5e1',
                boxSizing: 'border-box',
              }}
            />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '1.5rem' }}>
            <div>
              <label
                htmlFor="deviation-ref-input"
                style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.35rem' }}
              >
                Deviation Reference (Optional)
              </label>
              <input
                id="deviation-ref-input"
                type="text"
                placeholder="e.g. DEV-2026-002"
                value={reference}
                onChange={(e) => setReference(e.target.value)}
                className="mono"
                style={{
                  width: '100%',
                  padding: '0.6rem 0.75rem',
                  fontSize: '0.875rem',
                  borderRadius: '6px',
                  border: '1px solid #cbd5e1',
                  boxSizing: 'border-box',
                }}
              />
              <span style={{ fontSize: '0.7rem', color: '#94a3b8', display: 'block', marginTop: '0.25rem' }}>
                Auto-assigned if omitted
              </span>
            </div>

            <div>
              <label
                htmlFor="deviation-severity-select"
                style={{ display: 'block', fontSize: '0.8125rem', fontWeight: 600, color: '#334155', marginBottom: '0.35rem' }}
              >
                Initial Severity
              </label>
              <select
                id="deviation-severity-select"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as any)}
                style={{
                  width: '100%',
                  padding: '0.6rem 0.75rem',
                  fontSize: '0.875rem',
                  borderRadius: '6px',
                  border: '1px solid #cbd5e1',
                  backgroundColor: '#ffffff',
                  boxSizing: 'border-box',
                }}
              >
                <option value="CRITICAL">CRITICAL (Direct Quality Impact)</option>
                <option value="MAJOR">MAJOR (Process Parameter Deviation)</option>
                <option value="MINOR">MINOR (Documentation / Facility Alert)</option>
              </select>
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', borderTop: '1px solid #f1f5f9', paddingTop: '1rem' }}>
            <button
              type="button"
              onClick={handleCancel}
              style={{
                padding: '0.55rem 1rem',
                fontSize: '0.8125rem',
                fontWeight: 600,
                color: '#475569',
                backgroundColor: '#ffffff',
                border: '1px solid #cbd5e1',
                borderRadius: '6px',
                cursor: 'pointer',
              }}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isLoading}
              style={{
                padding: '0.55rem 1.25rem',
                fontSize: '0.8125rem',
                fontWeight: 600,
                color: '#ffffff',
                backgroundColor: '#0284c7',
                border: 'none',
                borderRadius: '6px',
                cursor: isLoading ? 'not-allowed' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '0.4rem',
              }}
            >
              {isLoading ? 'Initializing...' : 'Create Draft Investigation'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
