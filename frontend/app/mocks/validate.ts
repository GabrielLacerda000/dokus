// Stands in for the backend validators (domain/) until the API exists.
import type { DocumentType, ExtractedData, LineItem } from '~~/shared/types/documents'

function isCnpj(value: string) {
  const d = value.replace(/\D/g, '')
  if (d.length !== 14 || /^(\d)\1+$/.test(d)) return false
  const digit = (base: string, weights: number[]) => {
    const r = base.split('').reduce((a, x, i) => a + Number(x) * weights[i]!, 0) % 11
    return r < 2 ? 0 : 11 - r
  }
  const w = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
  const d1 = digit(d.slice(0, 12), w)
  const d2 = digit(d.slice(0, 12) + d1, [6, ...w])
  return d.slice(12) === `${d1}${d2}`
}

function parseDate(value: string) {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(value.trim())
  if (!m) return null
  const date = new Date(Number(m[3]), Number(m[2]) - 1, Number(m[1]))
  return date.getDate() === Number(m[1]) && date.getMonth() === Number(m[2]) - 1 ? date : null
}

function parseMoney(value: string) {
  const t = value.trim()
  if (!/^R\$\s?\d{1,3}(\.\d{3})*,\d{2}$/.test(t)) return null
  return Number(t.replace(/^R\$\s?/, '').replace(/\./g, '').replace(',', '.'))
}

const RULES: Record<DocumentType, { label: string, keys: string[] }[]> = {
  invoice: [
    { label: 'Campos obrigatórios presentes', keys: ['supplier', 'invoice_number'] },
    { label: 'CNPJ com dígitos verificadores válidos', keys: ['supplier_tax_id'] },
    { label: 'Datas no formato dd/mm/aaaa', keys: ['issue_date'] },
    { label: 'Vencimento posterior à emissão', keys: ['due_date'] },
    { label: 'Soma dos itens igual ao valor total', keys: ['total_amount'] },
  ],
  contract: [
    { label: 'Partes identificadas', keys: ['client', 'contractor'] },
    { label: 'CNPJ das partes com dígitos válidos', keys: ['client_tax_id', 'contractor_tax_id'] },
    { label: 'Datas no formato dd/mm/aaaa', keys: ['start_date'] },
    { label: 'Fim da vigência posterior ao início', keys: ['end_date'] },
    { label: 'Valor mensal bem formado', keys: ['monthly_amount'] },
  ],
  commercial_proposal: [
    { label: 'Cliente e escopo presentes', keys: ['customer', 'scope', 'payment_terms'] },
    { label: 'Datas no formato dd/mm/aaaa', keys: ['issue_date'] },
    { label: 'Validade posterior à data da proposta', keys: ['expiration_date'] },
    { label: 'Preço bem formado', keys: ['price'] },
  ],
  unknown: [],
}

export function validate(type: DocumentType, data: ExtractedData) {
  const errors: Record<string, string> = {}
  const text = (key: string) => String(data[key] ?? '')

  for (const f of SCHEMAS[type]) {
    if (isBlockField(f)) continue
    const v = text(f.key)
    if (!v.trim()) errors[f.key] = 'Campo obrigatório: não foi encontrado. Preencha conforme o original.'
    else if (f.kind === 'cnpj' && !isCnpj(v)) errors[f.key] = 'CNPJ inválido: os dígitos verificadores não conferem. Confira os dois últimos dígitos no original.'
    else if (f.kind === 'date' && !parseDate(v)) errors[f.key] = 'Data inválida. Use o formato dd/mm/aaaa, por exemplo 31/01/2028.'
    else if (f.kind === 'money' && parseMoney(v) === null) errors[f.key] = 'Valor em formato inválido. Use R$ 0.000,00, com vírgula nos centavos.'
  }

  const notAfter = (from: string, to: string) =>
    !errors[from] && !errors[to] && parseDate(text(to))! <= parseDate(text(from))!

  if (type === 'contract' && notAfter('start_date', 'end_date')) {
    errors.end_date = `A data final é anterior ao início da vigência (${text('start_date')}). Confira a cláusula de vigência.`
  }
  if (type === 'commercial_proposal' && notAfter('issue_date', 'expiration_date')) {
    errors.expiration_date = `A validade termina antes da data da proposta (${text('issue_date')}).`
  }
  if (type === 'invoice') {
    if (!errors.issue_date && !errors.due_date && parseDate(text('due_date'))! < parseDate(text('issue_date'))!) {
      errors.due_date = `Vencimento anterior à emissão (${text('issue_date')}).`
    }
    if (!errors.total_amount && Array.isArray(data.items)) {
      const sum = Math.round((data.items as LineItem[]).reduce((a, i) => a + i.quantity * i.unitPrice, 0) * 100) / 100
      if (Math.abs(sum - parseMoney(text('total_amount'))!) > 0.005) errors.total_amount = `A soma dos itens (${formatMoney(sum)}) difere do valor total informado.`
    }
  }

  const rules = RULES[type].map(r => ({ label: r.label, ok: r.keys.every(k => !errors[k]) }))
  return { errors, rules }
}
