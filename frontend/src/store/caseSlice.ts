import { createSlice, PayloadAction } from '@reduxjs/toolkit'

export type CaseStep = 'intake' | 'evidence' | 'rca' | 'capa' | 'history'

interface CaseUiState {
  activeStep: CaseStep
  selectedCaseId: string | null
  activeCitationId: string | null
  isCreatingCase: boolean
}

const getInitialCaseId = (): string | null => {
  if (typeof window !== 'undefined') {
    try {
      const urlParams = new URLSearchParams(window.location.search)
      const caseParam = urlParams.get('case')
      if (caseParam) return caseParam
      return sessionStorage.getItem('pharma_rca_case_id')
    } catch {
      return null
    }
  }
  return null
}

const getInitialStep = (): CaseStep => {
  if (typeof window !== 'undefined') {
    try {
      const urlParams = new URLSearchParams(window.location.search)
      const stepParam = urlParams.get('step') as CaseStep
      if (stepParam && ['intake', 'evidence', 'rca', 'capa', 'history'].includes(stepParam)) {
        return stepParam
      }
      const savedStep = sessionStorage.getItem('pharma_rca_step') as CaseStep
      if (savedStep && ['intake', 'evidence', 'rca', 'capa', 'history'].includes(savedStep)) {
        return savedStep
      }
    } catch {
      return 'intake'
    }
  }
  return 'intake'
}

const initialState: CaseUiState = {
  activeStep: getInitialStep(),
  selectedCaseId: getInitialCaseId(),
  activeCitationId: null,
  isCreatingCase: false,
}

export const caseSlice = createSlice({
  name: 'caseUi',
  initialState,
  reducers: {
    setActiveStep: (state, action: PayloadAction<CaseStep>) => {
      state.activeStep = action.payload
      if (typeof window !== 'undefined') {
        try {
          sessionStorage.setItem('pharma_rca_step', action.payload)
          const url = new URL(window.location.href)
          url.searchParams.set('step', action.payload)
          window.history.replaceState({}, '', url.toString())
        } catch {
          // ignore
        }
      }
    },
    setSelectedCaseId: (state, action: PayloadAction<string | null>) => {
      state.selectedCaseId = action.payload
      if (typeof window !== 'undefined') {
        try {
          if (action.payload) {
            sessionStorage.setItem('pharma_rca_case_id', action.payload)
            const url = new URL(window.location.href)
            url.searchParams.set('case', action.payload)
            window.history.replaceState({}, '', url.toString())
          } else {
            sessionStorage.removeItem('pharma_rca_case_id')
            const url = new URL(window.location.href)
            url.searchParams.delete('case')
            window.history.replaceState({}, '', url.toString())
          }
        } catch {
          // ignore storage errors
        }
      }
    },
    setActiveCitationId: (state, action: PayloadAction<string | null>) => {
      state.activeCitationId = action.payload
    },
    setIsCreatingCase: (state, action: PayloadAction<boolean>) => {
      state.isCreatingCase = action.payload
    },
  },
})

export const { setActiveStep, setSelectedCaseId, setActiveCitationId, setIsCreatingCase } =
  caseSlice.actions

export default caseSlice.reducer
