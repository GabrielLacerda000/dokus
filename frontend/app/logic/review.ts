// What a reviewer edits and what is sent for it. No Nuxt imports.
import type { ExtractedData, FieldDef, Issue, LineItem } from '../../shared/types/documents'
import { apiValue, displayValue } from './fields'

export interface ItemDraft {
  description: string
  amount: string
}

export type DraftValue = string | ItemDraft[]
/** Lists of text are edited as one entry per line. */
export type Draft = Record<string, DraftValue>

export function draftValue(field: FieldDef, value: unknown): DraftValue {
  if (field.kind === 'items') {
    return ((value ?? []) as LineItem[]).map(item => ({
      description: item.description ?? '',
      amount: displayValue('money', item.amount),
    }))
  }
  if (field.kind === 'list') return ((value ?? []) as string[]).join('\n')
  return displayValue(field.kind, value)
}

export const draftFrom = (fields: FieldDef[], data: ExtractedData): Draft =>
  Object.fromEntries(fields.map(f => [f.key, draftValue(f, data[f.key])]))

export const isChanged = (field: FieldDef, data: ExtractedData, draft: Draft) =>
  JSON.stringify(draft[field.key]) !== JSON.stringify(draftValue(field, data[field.key]))

function toApi(field: FieldDef, value: DraftValue): unknown {
  if (field.kind === 'items') {
    return (value as ItemDraft[])
      .filter(item => item.description.trim() || item.amount.trim())
      .map(item => ({ description: apiValue('text', item.description), amount: apiValue('money', item.amount) }))
  }
  if (field.kind === 'list') return (value as string).split('\n').map(line => line.trim()).filter(Boolean)
  return apiValue(field.kind, value as string)
}

/** The field an Issue is about; `items.amount` belongs to `items`. */
export const issueField = (issue: Issue) => issue.field.split('.')[0]!

/**
 * The Corrections of an approval, or `undefined` when the reviewer changed nothing and accepts the
 * extraction as it is. Once anything changes, the API checks every rule again, so the fields with
 * an Issue are sent too: the reviewer has seen them and stands by their value.
 */
export function correctionsFrom(fields: FieldDef[], data: ExtractedData, draft: Draft, issues: Issue[]) {
  if (!fields.some(f => isChanged(f, data, draft))) return undefined
  const flagged = new Set(issues.map(issueField))
  return Object.fromEntries(fields
    .filter(f => flagged.has(f.key) || isChanged(f, data, draft))
    .map(f => [f.key, toApi(f, draft[f.key]!)]))
}
