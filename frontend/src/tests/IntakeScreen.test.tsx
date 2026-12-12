import { it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { IntakeScreen } from '../components/IntakeScreen'
import type { Case } from '../store/api'

const mocks = vi.hoisted(() => ({
  save: vi.fn(() => ({ unwrap: () => Promise.reject({ data: { detail: 'Save rejected' } }) })),
  transition: vi.fn(),
}))
vi.mock('../store/api.ts', () => ({
  useUpdateIntakeMutation: () => [mocks.save, {}],
  useTransitionCaseMutation: () => [mocks.transition, {}],
  useUploadSourceMutation: () => [vi.fn(), {}],
  useRunAiStageMutation: () => [vi.fn(), {}],
  useApplyPatchMutation: () => [vi.fn(), {}],
}))

it('does not confirm intake when the reviewer edits fail to save', async () => {
  Element.prototype.scrollIntoView = vi.fn()
  render(<IntakeScreen caseData={{ id: 'synthetic-case', status: 'DRAFT',
    intake: { problem_statement: 'Synthetic observation', batch_numbers: [] },
    sources: [], evidence: [],
  } as unknown as Case} />)
  fireEvent.click(screen.getByRole('button', { name: 'Confirm Intake' }))
  expect(await screen.findByText('Save rejected')).toBeInTheDocument()
  expect(mocks.save).toHaveBeenCalledOnce()
  expect(mocks.transition).not.toHaveBeenCalled()
})
