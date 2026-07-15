import { useEffect, useState, useCallback } from 'react'
import { X, CheckCircle, AlertCircle, Info, AlertTriangle } from 'lucide-react'
import { cn } from '@/lib/utils'

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export interface Toast {
  id: string
  type: ToastType
  title: string
  message?: string
}

const icons = {
  success: CheckCircle,
  error: AlertCircle,
  info: Info,
  warning: AlertTriangle,
}

const colors = {
  success: 'text-success',
  error: 'text-danger',
  info: 'text-accent',
  warning: 'text-warning',
}

// Module-level toast store (no external state lib needed for hackathon MVP)
let _toasts: Toast[] = []
let _listeners: Array<(toasts: Toast[]) => void> = []

function emit() { _listeners.forEach((l) => l(_toasts)) }

export function pushToast(t: Omit<Toast, 'id'>) {
  const toast: Toast = { ...t, id: `toast-${Date.now()}-${Math.random().toString(36).slice(2, 8)}` }
  _toasts = [..._toasts, toast]
  emit()
}

function removeToast(id: string) {
  _toasts = _toasts.filter((t) => t.id !== id)
  emit()
}

function ToastItem({ toast, onClose }: { toast: Toast; onClose: () => void }) {
  useEffect(() => {
    const timer = setTimeout(onClose, 5000)
    return () => clearTimeout(timer)
  }, [onClose])
  const Icon = icons[toast.type]
  return (
    <div className="card flex items-start gap-3 animate-slide-up min-w-[300px] max-w-md">
      <Icon className={cn('h-5 w-5 mt-0.5 flex-shrink-0', colors[toast.type])} />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-text-primary">{toast.title}</p>
        {toast.message && <p className="text-xs text-text-secondary mt-0.5">{toast.message}</p>}
      </div>
      <button onClick={onClose} className="text-text-muted hover:text-text-primary">
        <X className="h-4 w-4" />
      </button>
    </div>
  )
}

export function ToastContainer() {
  const [toasts, setToasts] = useState<Toast[]>(_toasts)
  useEffect(() => {
    const listener = (next: Toast[]) => setToasts([...next])
    _listeners.push(listener)
    return () => { _listeners = _listeners.filter((l) => l !== listener) }
  }, [])
  const onClose = useCallback((id: string) => removeToast(id), [])
  return (
    <div className="fixed bottom-4 right-4 z-50 space-y-2">
      {toasts.map((t) => (
        <ToastItem key={t.id} toast={t} onClose={() => onClose(t.id)} />
      ))}
    </div>
  )
}
