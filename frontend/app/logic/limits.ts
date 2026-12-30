// The upload limits the server applies, and how the screen states them. No Nuxt imports.
import { ApiError } from '../api/errors'
import { formatLimit } from '../utils/format'
import type { Cell } from './common'

export interface Limits {
  maxBytes: number
  maxCharacters: number
  /** No new Execution may start for now. */
  budgetExhausted: boolean
}

// A reference for the person only: the server counts characters, never pages.
const CHARACTERS_PER_PAGE = 3000

/** Without an answer there are no limits to state; the server still validates the upload. */
export async function loadLimits(getLimits: () => Promise<Limits>, limits: Cell<Limits | null>) {
  try {
    limits.value = await getLimits()
  }
  catch {
    limits.value = null
  }
}

/** A budget refusal means the limits the screen holds are out of date. */
export function rereadAfterRefusal(error: unknown, reload: () => unknown) {
  if (error instanceof ApiError && error.code === 'usage_budget_exhausted') reload()
}

export function describeLimits(limits: Limits | null) {
  if (!limits) return { size: null, text: null, sentence: 'PDF ou TXT' }
  const size = formatLimit(limits.maxBytes)
  const pages = Math.max(1, Math.round(limits.maxCharacters / CHARACTERS_PER_PAGE))
  const text = `${limits.maxCharacters.toLocaleString('pt-BR')} caracteres de texto (cerca de ${pages} ${pages === 1 ? 'página' : 'páginas'})`
  return { size, text, sentence: `PDF ou TXT, até ${size} e ${text}` }
}
