import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCreateCase } from '@/hooks'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { pushToast } from '@/components/Toast'
import type { Jurisdiction } from '@/types'
import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

const jurisdictions: Jurisdiction[] = ['IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ']

export function CreateCasePage() {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [jurisdiction, setJurisdiction] = useState<Jurisdiction>('IN')
  const navigate = useNavigate()
  const createCase = useCreateCase()

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!title.trim()) {
      pushToast({ type: 'error', title: 'Title required', message: 'Please enter a case title.' })
      return
    }
    try {
      const c = await createCase.mutateAsync({ title, description, jurisdiction })
      pushToast({ type: 'success', title: 'Case created', message: c.title })
      navigate(`/cases/${c.id}`)
    } catch (err) {
      pushToast({ type: 'error', title: 'Failed to create case', message: (err as Error).message })
    }
  }

  return (
    <div className="p-8 max-w-2xl mx-auto animate-fade-in">
      <Link to="/" className="inline-flex items-center gap-1 text-sm text-text-secondary hover:text-text-primary mb-4">
        <ArrowLeft className="h-4 w-4" /> Back to Dashboard
      </Link>
      <h1 className="text-2xl font-bold text-text-primary mb-1">Create New Case</h1>
      <p className="text-sm text-text-secondary mb-6">Start a new legal matter for the AI agent to work on.</p>

      <Card>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1">Case Title</label>
            <input
              className="input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Tenant eviction without notice"
              autoFocus
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1">Description</label>
            <textarea
              className="input min-h-[120px] resize-y"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe the legal problem in detail. Include relevant dates, parties, and what happened."
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1">Jurisdiction</label>
            <select
              className="input"
              value={jurisdiction}
              onChange={(e) => setJurisdiction(e.target.value as Jurisdiction)}
            >
              {jurisdictions.map((j) => (
                <option key={j} value={j}>{j === 'IN' ? 'India (National)' : `India — ${j.split('-')[1]}`}</option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Link to="/"><Button variant="ghost">Cancel</Button></Link>
            <Button type="submit" variant="primary" loading={createCase.isPending}>
              Create Case
            </Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
