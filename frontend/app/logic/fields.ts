// How a value reads on screen and how what a reviewer typed goes back to the API. No Nuxt imports.
import type { FieldKind, LineItem } from '../../shared/types/documents'
import { formatMoney } from '../utils/format'

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/
const BR_DATE = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/

/** A value the API wrote, as shown. What does not fit the kind is shown as it is. */
export function displayValue(kind: FieldKind, value: unknown): string {
  const text = String(value ?? '').trim()
  if (!text) return ''
  if (kind === 'date') {
    const m = ISO_DATE.exec(text)
    return m ? `${m[3]}/${m[2]}/${m[1]}` : text
  }
  if (kind === 'money') {
    const amount = Number(text)
    // Never round away what the Document says.
    return Number.isFinite(amount) && /^-?\d+(\.\d{1,2})?$/.test(text) ? formatMoney(amount) : text
  }
  return text
}

/** What the API takes for a typed text. It validates; nothing is refused here. */
export function apiValue(kind: FieldKind, typed: string): string | null {
  const text = typed.trim()
  if (!text) return null
  if (kind === 'date') {
    const m = BR_DATE.exec(text)
    return m ? `${m[3]}-${m[2]!.padStart(2, '0')}-${m[1]!.padStart(2, '0')}` : text
  }
  return text
}

/** The sum of the items that have an amount. */
export const itemsTotal = (items: LineItem[]) =>
  items.reduce((cents, item) => cents + Math.round(Number(item.amount ?? 0) * 100), 0) / 100
