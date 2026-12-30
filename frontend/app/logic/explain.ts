// The API answers in English; these say the same in Portuguese. No Nuxt imports.
import type { Issue } from '../../shared/types/documents'
import { issueField } from './review'

const REASONS: [RegExp, (match: RegExpExecArray) => string][] = [
  [/^required field is missing/, () => 'Campo obrigatório não encontrado. Preencha conforme o original.'],
  [/^not a valid date/, () => 'Data inválida. Use dd/mm/aaaa, por exemplo 31/01/2027.'],
  [/^amount is not a valid number/, () => 'Valor em formato inválido. Use R$ 0.000,00.'],
  [/^amount must not be negative/, () => 'O valor não pode ser negativo.'],
  [/^not a valid CNPJ or CPF/, () => 'CNPJ ou CPF inválido: os dígitos verificadores não conferem.'],
  [/^end date must be after start date/, () => 'A data final precisa ser posterior ao início da vigência.'],
  [/^expiration date must be after/, () => 'A validade precisa ser posterior à data da proposta.'],
  [/^total does not equal the sum/, () => 'O total não bate com os itens, menos o desconto, mais frete e impostos.'],
  [/^no line on the cited page names/, () => 'O documento não identifica este valor como desconto, frete ou imposto numa linha própria. Confira no original.'],
  [/^evidence refers to a field that is not/, () => 'A IA citou um trecho para um valor que não extraiu.'],
  [/^evidence cites page (\d+)/, m => `A IA citou a página ${m[1]}, que não existe. Confira o valor no original.`],
  [/^evidence quote not found on page (\d+)/, m => `O trecho citado pela IA não está na página ${m[1]}. Confira o valor no original.`],
  [/^evidence quote does not state/, () => 'O trecho citado pela IA não contém este valor. Confira no original.'],
  [/^no supporting evidence/, () => 'A IA não indicou de onde tirou este valor. Confira no original.'],
  [/decimal|number/i, () => 'Valor em formato inválido. Use R$ 0.000,00.'],
]

export function explainReason(reason: string): string {
  for (const [pattern, say] of REASONS) {
    const match = pattern.exec(reason)
    if (match) return say(match)
  }
  return 'O valor não foi aceito. Confira no original.'
}

/** Field → every reason it was flagged for, in Portuguese. */
export function explainIssues(issues: Issue[]): Record<string, string> {
  const byField: Record<string, Set<string>> = {}
  for (const issue of issues) (byField[issueField(issue)] ??= new Set()).add(explainReason(issue.reason))
  return Object.fromEntries(Object.entries(byField).map(([field, texts]) => [field, [...texts].join(' ')]))
}

// The last entry is `false` for a failure that running again would only repeat.
const FAILURES: [RegExp, string, string, false?][] = [
  [/^LLMTruncatedError:/, 'A resposta do modelo ficou longa demais e foi cortada.', 'Se o documento for muito grande ou tiver muitos itens, divida-o e envie as partes.', false],
  [/429|RESOURCE_EXHAUSTED/, 'O limite de uso do provedor de IA foi atingido.', 'Espere alguns minutos e reprocesse. Se o limite diário acabou, só no dia seguinte.'],
  [/503|UNAVAILABLE/, 'O modelo de IA estava sobrecarregado.', 'Costuma passar em poucos minutos. Reprocesse o documento.'],
  [/timed out|Timeout/i, 'O processamento passou do tempo limite.', 'Reprocesse o documento. Se repetir, envie um documento menor.'],
  [/^interrupted:/, 'O servidor parou antes de terminar o processamento.', 'Reprocesse o documento.'],
  [/LLM_API_KEY|LLM_PROVIDER|API key|PERMISSION_DENIED|NOT_FOUND/i, 'O provedor de IA não está configurado corretamente.', 'Quem administra o Dokus precisa conferir o provedor, o modelo e a chave.'],
  [/^LLMProviderError:/, 'O provedor de IA não respondeu como esperado.', 'Reprocesse o documento. Se repetir, tente mais tarde.'],
]

/** What happened and what to do about a failed Execution. */
export function explainFailure(error: string | undefined) {
  const found = FAILURES.find(([pattern]) => pattern.test(error ?? ''))
  return {
    message: found?.[1] ?? 'O processamento falhou por um erro inesperado.',
    todo: found?.[2] ?? 'Reprocesse o documento. Se repetir, confira os logs do servidor.',
    canRetry: found?.[3] ?? true,
  }
}
