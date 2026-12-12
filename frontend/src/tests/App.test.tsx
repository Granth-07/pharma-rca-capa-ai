import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { Provider } from 'react-redux'
import { store } from '../store/index.ts'
import App from '../App.tsx'

describe('Pharma RCA Frontend Application', () => {
  it('renders Header with system branding and reviewer info', () => {
    render(
      <Provider store={store}>
        <App />
      </Provider>
    )
    expect(screen.getByText('Pharma RCA & CAPA')).toBeInTheDocument()
    expect(screen.getByText('ICH Q7 / Q10 Quality Investigation Platform')).toBeInTheDocument()
    expect(screen.getByText('local-reviewer')).toBeInTheDocument()
  })

  it('renders Case List heading and new investigation trigger', () => {
    render(
      <Provider store={store}>
        <App />
      </Provider>
    )
    expect(screen.getByText('Deviation Investigations')).toBeInTheDocument()
    expect(screen.getAllByText('New Investigation').length).toBeGreaterThan(0)
  })
})
