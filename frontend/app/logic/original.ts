// The Document text as numbered lines, with the quoted Evidence marked. No Nuxt imports.
import type { Evidence } from '../../shared/types/documents'

export interface Segment { text: string, marked: boolean }
export interface Line {
  page: number
  segments: Segment[]
}

/** Text with runs of space made one and letters lowered, and where each character came from. */
function normalise(text: string) {
  let out = ''
  const at: number[] = []
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]!
    if (/\s/.test(ch)) {
      if (!out || out.endsWith(' ')) continue
      out += ' '
      at.push(i)
    }
    else {
      for (const low of ch.toLowerCase()) {
        out += low
        at.push(i)
      }
    }
  }
  return { out, at }
}

/**
 * `lineOf` maps a field to the line (from 1) where its quote starts. A quote that is not on its
 * cited page marks nothing, which is also why the API flags it.
 */
export function readOriginal(pages: string[], evidence: Evidence[]) {
  const lines: Line[] = []
  const lineOf: Record<string, number> = {}
  pages.forEach((text, index) => {
    const page = index + 1
    const { out, at } = normalise(text)
    const found: { field: string, start: number, end: number }[] = []
    for (const item of evidence) {
      if (item.page !== page) continue
      const quote = normalise(item.quote).out.trim()
      const from = quote ? out.indexOf(quote) : -1
      if (from >= 0) found.push({ field: item.field, start: at[from]!, end: at[from + quote.length - 1]! + 1 })
    }

    let offset = 0
    for (const raw of text.split('\n')) {
      const end = offset + raw.length
      const marks = found
        .filter(m => m.start < end && m.end > offset)
        .map(m => [Math.max(m.start, offset) - offset, Math.min(m.end, end) - offset] as const)
        .sort((a, b) => a[0] - b[0])
      const segments: Segment[] = []
      let done = 0
      for (const [from, to] of marks) {
        if (to <= done) continue
        const start = Math.max(from, done)
        if (start > done) segments.push({ text: raw.slice(done, start), marked: false })
        segments.push({ text: raw.slice(start, to), marked: true })
        done = to
      }
      if (done < raw.length) segments.push({ text: raw.slice(done), marked: false })
      lines.push({ page, segments })
      for (const m of found) {
        if (m.start >= offset && m.start <= end) lineOf[m.field] ??= lines.length
      }
      offset = end + 1
    }
  })
  return { lines, lineOf }
}
