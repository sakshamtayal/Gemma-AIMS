import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { DashboardPage } from '@/pages/DashboardPage'
import { CreateCasePage } from '@/pages/CreateCasePage'
import { NotFoundPage } from '@/pages/ErrorPages'
import { AppLayout } from '@/layouts/AppLayout'

function renderWithProviders(ui: React.ReactNode, initialRoute: string = '/') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <Routes>
          <Route path="/" element={<AppLayout>{ui}</AppLayout>} />
          <Route path="/cases/new" element={<AppLayout><CreateCasePage /></AppLayout>} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Routing', () => {
  it('Dashboard renders at /', () => {
    renderWithProviders(<DashboardPage />, '/')
    // 'Dashboard' appears in both the sidebar nav and the page heading
    const matches = screen.getAllByText('Dashboard')
    expect(matches.length).toBeGreaterThanOrEqual(1)
  })

  it('Create Case renders at /cases/new', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/cases/new']}>
          <Routes>
            <Route path="/cases/new" element={<CreateCasePage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(screen.getByText(/Create New Case/)).toBeInTheDocument()
  })

  it('404 renders for unknown route', () => {
    render(
      <MemoryRouter initialEntries={['/nonexistent']}>
        <Routes>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </MemoryRouter>,
    )
    expect(screen.getByText(/Page not found/)).toBeInTheDocument()
  })
})

describe('Layout', () => {
  it('Sidebar shows NyayaBot brand', () => {
    renderWithProviders(<DashboardPage />, '/')
    expect(screen.getByText('NyayaBot')).toBeInTheDocument()
  })

  it('Sidebar shows nav items', () => {
    renderWithProviders(<DashboardPage />, '/')
    // 'Dashboard' appears in both sidebar nav and page heading
    const dashboards = screen.getAllByText('Dashboard')
    expect(dashboards.length).toBeGreaterThanOrEqual(1)
    // 'New Case' appears in sidebar nav
    const newCases = screen.getAllByText('New Case')
    expect(newCases.length).toBeGreaterThanOrEqual(1)
  })
})
