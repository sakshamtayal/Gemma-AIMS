import { useEffect, useCallback } from 'react'

export function useKeyboardShortcuts(shortcuts: Record<string, () => void>) {
  const handler = useCallback(
    (e: KeyboardEvent) => {
      // Skip if typing in an input/textarea
      const target = e.target as HTMLElement
      if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable) {
        return
      }
      const key = [
        e.ctrlKey || e.metaKey ? 'mod+' : '',
        e.shiftKey ? 'shift+' : '',
        e.key.toLowerCase(),
      ].join('')
      if (shortcuts[key]) {
        e.preventDefault()
        shortcuts[key]()
      }
    },
    [shortcuts],
  )

  useEffect(() => {
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [handler])
}
