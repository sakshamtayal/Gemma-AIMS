import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AppLayout } from '@/layouts/AppLayout'
import { DashboardPage } from '@/pages/DashboardPage'
import { CreateCasePage } from '@/pages/CreateCasePage'
import { CaseWorkspacePage } from '@/pages/CaseWorkspacePage'
import { ResearchPage } from '@/pages/ResearchPage'
import { DraftPage } from '@/pages/DraftPage'
import { TrustReportPage } from '@/pages/TrustReportPage'
import { NotFoundPage } from '@/pages/ErrorPages'
import { useKeyboardShortcuts } from '@/hooks/useKeyboardShortcuts'
import { useNavigate } from 'react-router-dom'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
})

function KeyboardShortcuts() {
  const navigate = useNavigate()
  useKeyboardShortcuts({
    'mod+k': () => navigate('/'),
    'mod+n': () => navigate('/cases/new'),
    'g+d': () => navigate('/'),
  })
  return null
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <KeyboardShortcuts />
        <Routes>
          <Route path="/" element={<AppLayout><DashboardPage /></AppLayout>} />
          <Route path="/cases/new" element={<AppLayout><CreateCasePage /></AppLayout>} />
          <Route path="/cases/:caseId" element={<CaseWorkspacePage />} />
          <Route path="/cases/:caseId/research" element={<ResearchPage />} />
          <Route path="/cases/:caseId/draft" element={<DraftPage />} />
          <Route path="/cases/:caseId/trust" element={<TrustReportPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
