import { Link } from 'react-router-dom'
import { AppLayout } from '@/layouts/AppLayout'
import { Button } from '@/components/Button'
import { AlertCircle } from 'lucide-react'

export function NotFoundPage() {
  return (
    <AppLayout>
      <div className="p-8 max-w-md mx-auto text-center mt-20">
        <AlertCircle className="h-12 w-12 text-text-muted mx-auto mb-4" />
        <h1 className="text-2xl font-bold text-text-primary mb-2">Page not found</h1>
        <p className="text-sm text-text-secondary mb-6">The page you're looking for doesn't exist or has been moved.</p>
        <Link to="/"><Button variant="primary">Back to Dashboard</Button></Link>
      </div>
    </AppLayout>
  )
}

export function ErrorPage({ message }: { message: string }) {
  return (
    <AppLayout>
      <div className="p-8 max-w-md mx-auto text-center mt-20">
        <AlertCircle className="h-12 w-12 text-danger mx-auto mb-4" />
        <h1 className="text-2xl font-bold text-text-primary mb-2">Something went wrong</h1>
        <p className="text-sm text-text-secondary mb-6">{message}</p>
        <Link to="/"><Button variant="primary">Back to Dashboard</Button></Link>
      </div>
    </AppLayout>
  )
}
