import { describe, expect, it } from 'vitest'
import { explainFailure, explainIssues } from '../app/logic/explain'
import { apiValue, displayValue, itemsTotal } from '../app/logic/fields'
import { readOriginal } from '../app/logic/original'
import { correctionsFrom, draftFrom } from '../app/logic/review'
import { SCHEMAS } from '../app/utils/documents'

describe('values', () => {
  it.each([
    ['date', '2026-01-31', '31/01/2026'],
    ['date', 'sem data', 'sem data'],
    ['money', '15000.00', 'R$ 15.000,00'],
    ['money', '10.125', '10.125'],
    ['text', null, ''],
  ] as const)('shows a %s %s as %s', (kind, value, shown) => {
    // Intl puts a no-break space in some environments.
    expect(displayValue(kind, value).replace(/ /g, ' ')).toBe(shown)
  })

  it.each([
    ['date', '1/2/2027', '2027-02-01'],
    ['date', '2027-02-01', '2027-02-01'],
    ['money', ' R$ 1.234,56 ', 'R$ 1.234,56'],
    ['text', '   ', null],
  ] as const)('sends a typed %s "%s" as %s', (kind, typed, sent) => {
    expect(apiValue(kind, typed)).toBe(sent)
  })

  it('adds amounts without losing cents', () => {
    expect(itemsTotal([{ description: 'a', amount: '0.10' }, { description: 'b', amount: '0.20' }, { description: 'c', amount: null }])).toBe(0.3)
  })
})

describe('correctionsFrom', () => {
  const fields = SCHEMAS.contract
  const data = { parties: ['A', 'B'], subject: 'Limpeza', start_date: '2026-03-01', end_date: '2025-02-28', duration: null, total_amount: '100.00' }
  const issues = [{ field: 'end_date', reason: 'end date must be after start date' }, { field: 'parties', reason: 'no supporting evidence' }]

  it('is nothing when the reviewer changed nothing', () => {
    expect(correctionsFrom(fields, data, draftFrom(fields, data), issues)).toBeUndefined()
  })

  it('carries the changed fields and the flagged ones the reviewer stands by', () => {
    const draft = { ...draftFrom(fields, data), end_date: '28/02/2027' }

    expect(correctionsFrom(fields, data, draft, issues)).toEqual({ end_date: '2027-02-28', parties: ['A', 'B'] })
  })

  it('reads lists one entry per line and clears an emptied field', () => {
    const draft = { ...draftFrom(fields, data), parties: 'A\n\n C \n', subject: '' }

    expect(correctionsFrom(fields, data, draft, [])).toEqual({ parties: ['A', 'C'], subject: null })
  })

  it('drops empty item rows', () => {
    const invoice = { items: [{ description: 'Papel', amount: '10.00' }] }
    const draft = draftFrom(SCHEMAS.invoice, invoice)
    draft.items = [{ description: 'Papel', amount: 'R$ 12,00' }, { description: ' ', amount: '' }]

    expect(correctionsFrom(SCHEMAS.invoice, invoice, draft, [])).toEqual({ items: [{ description: 'Papel', amount: 'R$ 12,00' }] })
  })
})

describe('explanations', () => {
  it('puts every reason of a field together, item amounts under the items', () => {
    const found = explainIssues([
      { field: 'items.amount', reason: 'amount must not be negative' },
      { field: 'items', reason: 'evidence quote not found on page 2' },
    ])

    expect(Object.keys(found)).toEqual(['items'])
    expect(found.items).toContain('negativo')
    expect(found.items).toContain('página 2')
  })

  it('explains an adjustment the document does not name', () => {
    const found = explainIssues([{ field: 'shipping', reason: 'no line on the cited page names this value as this adjustment' }])

    expect(found.shipping).toContain('desconto, frete ou imposto')
  })

  it.each([
    ['LLMProviderError: Gemini request failed after 3 attempts: 503 UNAVAILABLE', 'sobrecarregado'],
    ['LLMProviderError: Gemini request failed after 3 attempts: 429 RESOURCE_EXHAUSTED', 'limite de uso'],
    ['ExecutionTimeoutError: the execution timed out after 1200s', 'tempo limite'],
    ['LLMTruncatedError: Gemini response truncated at 16384 tokens', 'longa demais'],
    ['interrupted: the process stopped before the execution finished', 'servidor parou'],
    ['LLMProviderError: Gemini request failed: 404 NOT_FOUND. model not found', 'não está configurado'],
    ['KeyError: the workflow failed unexpectedly', 'erro inesperado'],
    [undefined, 'erro inesperado'],
  ])('explains "%s"', (error, part) => {
    expect(explainFailure(error).message).toContain(part)
  })

  it('offers no reprocessing for a response cut off at the cap, which would be cut off again', () => {
    expect(explainFailure('LLMTruncatedError: Gemini response truncated at 16384 tokens').canRetry).toBe(false)
    expect(explainFailure('LLMProviderError: Gemini request failed: 503 UNAVAILABLE').canRetry).toBe(true)
    expect(explainFailure(undefined).canRetry).toBe(true)
  })
})

describe('readOriginal', () => {
  it('marks a quote that wraps lines, whatever its case and spacing', () => {
    const { lines, lineOf } = readOriginal(
      ['Contrato\nVigência até 28 de\nfevereiro de 2027.'],
      [{ field: 'end_date', quote: 'até 28 DE  fevereiro', page: 1 }],
    )

    expect(lineOf).toEqual({ end_date: 2 })
    expect(lines.map(l => l.segments.filter(s => s.marked).map(s => s.text))).toEqual([[], ['até 28 de'], ['fevereiro']])
  })

  it('numbers lines across pages and marks nothing for a quote on the wrong page', () => {
    const { lines, lineOf } = readOriginal(['um', 'dois'], [{ field: 'a', quote: 'dois', page: 1 }, { field: 'b', quote: 'dois', page: 2 }])

    expect(lines.map(l => l.page)).toEqual([1, 2])
    expect(lineOf).toEqual({ b: 2 })
  })
})
