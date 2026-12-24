import type { IconName } from '~/utils/icons'

export interface Toast {
  id: number
  tone: 'success' | 'warning' | 'danger' | 'neutral'
  icon: IconName
  title: string
  text?: string
  action?: { label: string, run: () => void }
}

let nextId = 0

export function useToasts() {
  const toasts = useState<Toast[]>('toasts', () => [])
  const dismiss = (id: number) => { toasts.value = toasts.value.filter(t => t.id !== id) }
  function toast(t: Omit<Toast, 'id'>) {
    const id = ++nextId
    toasts.value = [...toasts.value, { ...t, id }].slice(-3)
    setTimeout(() => dismiss(id), t.action ? 7000 : 4500)
  }
  return { toasts, toast, dismiss }
}
