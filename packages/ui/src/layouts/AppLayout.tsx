import type { ReactNode } from 'react'
import { Sidebar } from '@/components/Sidebar'
import { ToastContainer } from '@/components/Toast'

interface AppLayoutProps {
  caseId?: string
  children: ReactNode
}

export function AppLayout({ caseId, children }: AppLayoutProps) {
  return (
    <div className="flex min-h-screen bg-bg-primary">
      <Sidebar caseId={caseId} />
      <main className="flex-1 overflow-auto">
        {children}
      </main>
      <ToastContainer />
    </div>
  )
}
