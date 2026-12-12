import '@testing-library/jest-dom'
import { afterEach, beforeEach, vi } from 'vitest'
import { cleanup } from '@testing-library/react'

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async (request: Request | string) => {
    const url = typeof request === 'string' ? request : request.url
    const data = url.endsWith('/health')
      ? { status: 'ok', database: true, version: '0.1.0', model: 'deterministic-mock-v1' }
      : []
    return new Response(JSON.stringify(data), { status: 200, headers: { 'Content-Type': 'application/json' } })
  }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
