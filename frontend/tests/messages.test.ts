import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { API_ERROR_CODES, ERROR_CODES, messageFor } from '../app/api/messages'

describe('error codes', () => {
  it('are the same in the API and here', () => {
    const source = readFileSync(new URL('../../backend/app/domain/errors.py', import.meta.url), 'utf8')
    const backend = [...source.matchAll(/^\s+[A-Z_]+ = "([a-z_]+)"/gm)].map(m => m[1]!)

    expect(backend.length).toBeGreaterThan(0)
    expect([...API_ERROR_CODES].sort()).toEqual(backend.sort())
  })

  it.each(ERROR_CODES)('%s has a message, even without parameters', (code) => {
    const { title, text } = messageFor(code)

    expect(title).toMatch(/\S/)
    expect(text).toMatch(/\S/)
    expect(`${title} ${text}`).not.toMatch(/undefined|NaN|\[object/)
  })
})

describe('parameters', () => {
  it('states the file limit, and the file and its size when known', () => {
    expect(messageFor('file_too_large', { max_bytes: 5 * 1048576 }).text).toMatch(/limite é 5 MB/)
    expect(messageFor('file_too_large', { max_bytes: 10 * 1048576, filename: 'grande.pdf', size: 12 * 1048576 }).text)
      .toMatch(/“grande\.pdf” tem 12,0 MB\. O limite é 10 MB/)
  })

  it('states the text limit', () => {
    expect(messageFor('text_too_long', { max_characters: 200000 }).text).toMatch(/200\.000 caracteres/)
  })
})
