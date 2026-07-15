import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Scale, LayoutDashboard, FolderPlus, FolderOpen, Search, FileText, Shield } from 'lucide-react'
import { cn } from '@/lib/utils'

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/cases/new', label: 'New Case', icon: FolderPlus },
]

interface SidebarProps {
  caseId?: string
  children?: ReactNode
}

export function Sidebar({ caseId, children }: SidebarProps) {
  const location = useLocation()
  const isActive = (to: string) => location.pathname === to
  return (
    <aside className="w-56 bg-bg-secondary border-r border-border flex flex-col h-screen sticky top-0">
      <div className="p-4 border-b border-border">
        <Link to="/" className="flex items-center gap-2">
          <div className="h-8 w-8 rounded bg-accent flex items-center justify-center">
            <Scale className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-sm font-bold text-text-primary">NyayaBot</div>
            <div className="text-[10px] text-text-muted">AI Legal Agent</div>
          </div>
        </Link>
      </div>
      <nav className="flex-1 p-2 space-y-1">
        {navItems.map((item) => (
          <Link
            key={item.to}
            to={item.to}
            className={cn(
              'flex items-center gap-2 px-3 py-2 rounded-md text-sm transition-colors',
              isActive(item.to)
                ? 'bg-accent/10 text-accent'
                : 'text-text-secondary hover:text-text-primary hover:bg-bg-hover',
            )}
          >
            <item.icon className="h-4 w-4" />
            {item.label}
          </Link>
        ))}
        {caseId && (
          <div className="pt-2 mt-2 border-t border-border-subtle space-y-1">
            <Link
              to={`/cases/${caseId}`}
              className={cn(
                'flex items-center gap-2 px-3 py-2 rounded-md text-sm',
                isActive(`/cases/${caseId}`) ? 'bg-accent/10 text-accent' : 'text-text-secondary hover:bg-bg-hover',
              )}
            >
              <FolderOpen className="h-4 w-4" /> Case Workspace
            </Link>
            <Link
              to={`/cases/${caseId}/research`}
              className={cn(
                'flex items-center gap-2 px-3 py-2 rounded-md text-sm',
                isActive(`/cases/${caseId}/research`) ? 'bg-accent/10 text-accent' : 'text-text-secondary hover:bg-bg-hover',
              )}
            >
              <Search className="h-4 w-4" /> Research
            </Link>
            <Link
              to={`/cases/${caseId}/draft`}
              className={cn(
                'flex items-center gap-2 px-3 py-2 rounded-md text-sm',
                isActive(`/cases/${caseId}/draft`) ? 'bg-accent/10 text-accent' : 'text-text-secondary hover:bg-bg-hover',
              )}
            >
              <FileText className="h-4 w-4" /> Draft
            </Link>
            <Link
              to={`/cases/${caseId}/trust`}
              className={cn(
                'flex items-center gap-2 px-3 py-2 rounded-md text-sm',
                isActive(`/cases/${caseId}/trust`) ? 'bg-accent/10 text-accent' : 'text-text-secondary hover:bg-bg-hover',
              )}
            >
              <Shield className="h-4 w-4" /> Trust Report
            </Link>
          </div>
        )}
      </nav>
      {children}
    </aside>
  )
}
