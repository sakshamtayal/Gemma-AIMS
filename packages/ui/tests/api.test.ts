import { describe, it, expect, vi, beforeEach } from 'vitest'
import { apiClient, ApiClientError } from '@/api/client'

// Mock global fetch
const mockFetch = vi.fn()
vi.stubGlobal('fetch', mockFetch)

function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(data),
    text: () => Promise.resolve(JSON.stringify(data)),
  } as Response
}

function errorResponse(status: number, body: unknown): Response {
  return {
    ok: false,
    status,
    json: () => Promise.resolve(body),
    text: () => Promise.resolve(JSON.stringify(body)),
  } as Response
}

function lastCallArgs(): [string, RequestInit] {
  const calls = mockFetch.mock.calls
  return calls[calls.length - 1] as [string, RequestInit]
}

describe('ApiClient', () => {
  beforeEach(() => {
    mockFetch.mockReset()
  })

  it('health() calls GET /health', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse({ status: 'healthy', version: '1.0.0', packages: {} }))
    const r = await apiClient.health()
    expect(r.status).toBe('healthy')
    const [url] = lastCallArgs()
    expect(url).toContain('/health')
  })

  it('listCases() calls GET /cases', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse([]))
    const r = await apiClient.listCases()
    expect(r).toEqual([])
    const [url] = lastCallArgs()
    expect(url).toContain('/cases')
  })

  it('getCase(id) calls GET /cases/{id}', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse({ id: 'c1', title: 'Test' }))
    const r = await apiClient.getCase('c1')
    expect(r.id).toBe('c1')
    const [url] = lastCallArgs()
    expect(url).toContain('/cases/c1')
  })

  it('createCase() sends POST with body', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse({ id: 'c2', title: 'New' }))
    const r = await apiClient.createCase({ title: 'New', description: 'd', jurisdiction: 'IN' })
    expect(r.id).toBe('c2')
    const [, opts] = lastCallArgs()
    expect(opts.method).toBe('POST')
  })

  it('research() sends POST', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse({ case_id: 'c1', authorities: [], statutes: [], sections: [], retrieved_context: [] }))
    await apiClient.research('c1')
    const [url, opts] = lastCallArgs()
    expect(opts.method).toBe('POST')
    expect(url).toContain('/cases/c1/research')
  })

  it('generateDraft() sends POST', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse({ case_id: 'c1', draft: { id: 'd1' } }))
    await apiClient.generateDraft('c1')
    const [url, opts] = lastCallArgs()
    expect(opts.method).toBe('POST')
    expect(url).toContain('/cases/c1/draft')
  })

  it('verify() sends POST', async () => {
    mockFetch.mockResolvedValueOnce(jsonResponse({ case_id: 'c1', trust_report: { id: 't1' } }))
    await apiClient.verify('c1')
    const [url, opts] = lastCallArgs()
    expect(opts.method).toBe('POST')
    expect(url).toContain('/cases/c1/verify')
  })

  it('throws ApiClientError on non-2xx', async () => {
    mockFetch.mockResolvedValueOnce(errorResponse(404, { error: 'Not found' }))
    await expect(apiClient.getCase('missing')).rejects.toThrow(ApiClientError)
  })
})
