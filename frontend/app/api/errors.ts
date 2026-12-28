/**
 * `rejected`: the API refused the request. `not_found`: there is no such resource.
 * `unavailable`: the API could not be reached or broke. `busy`: it turned an upload away for now.
 * `conflict`: the Execution is no longer in the state the request needs.
 */
export type ApiErrorKind = 'rejected' | 'not_found' | 'unavailable' | 'busy' | 'conflict'

/** Carries the Portuguese message the screens show. */
export class ApiError extends Error {
  constructor(readonly kind: ApiErrorKind, readonly title: string, readonly text: string) {
    super(title)
  }
}

// The API answers in English; each known reason has its Portuguese message.
const REJECTIONS: [RegExp, string, string][] = [
  [/only pdf and plain text/i, 'Formato não aceito', 'O conteúdo não é um PDF nem um texto simples. Exporte o documento como PDF com texto selecionável ou como TXT em UTF-8.'],
  [/maximum size/i, 'Arquivo acima do limite', 'O limite é 10 MB por arquivo. Divida o documento ou reduza as imagens.'],
  [/text exceeds/i, 'Texto longo demais', 'O documento tem mais texto do que o Dokus analisa de uma vez. Envie uma parte menor.'],
  [/no extractable text/i, 'PDF sem texto selecionável', 'Este PDF parece ser uma digitalização. O Dokus não faz OCR: envie um PDF com texto selecionável.'],
  [/pdf could not be read/i, 'PDF ilegível', 'O arquivo parece estar corrompido ou protegido. Gere o PDF de novo e reenvie.'],
  [/no text content/i, 'Arquivo sem texto', 'O arquivo não tem nenhum texto. Confira se foi salvo corretamente.'],
]

const notFound = () => new ApiError('not_found', 'Não encontrado', 'Este registro não existe.')

export const conflict = (title = 'A execução mudou de estado', text = 'Ela já foi decidida ou ainda não chegou a este ponto.') =>
  new ApiError('conflict', title, text)

export const unavailable = () =>
  new ApiError('unavailable', 'Sem conexão com a API', 'Não foi possível falar com o servidor do Dokus. Confira se ele está no ar e tente de novo.')

/** An upload with no answer: the server may have received it all the same. */
export const unconfirmedUpload = () =>
  new ApiError('unavailable', 'Sem resposta: o arquivo pode ter chegado', 'Confira a lista de documentos. Se ele não estiver lá, envie o mesmo arquivo de novo, sem recarregar a página, para não criar uma cópia.')

/** A 408 or 429: the refusal is about the moment, not the file. */
const busyUpload = () =>
  new ApiError('busy', 'Envio não atendido agora', 'O servidor não atendeu o envio desta vez. Espere um pouco e envie o mesmo arquivo, sem recarregar a página, para não criar uma cópia.')

/**
 * A refused read says nothing about a file. Only the statuses in `missing` mean there is no such
 * resource; anything else (a 429, say) may pass, so it is reported as unavailable and retried.
 */
export const readError = (missing: number[]) => (status: number) =>
  missing.includes(status) ? notFound() : unavailable()

export function uploadError(status: number, detail: unknown): ApiError {
  if (status >= 500) return unavailable()
  if (status === 408 || status === 429) return busyUpload()
  if (status === 404) return notFound()
  const known = REJECTIONS.find(([pattern]) => pattern.test(String(detail)))
  return known
    ? new ApiError('rejected', known[1], known[2])
    : new ApiError('rejected', 'Arquivo recusado', 'O servidor não aceitou este arquivo. Tente outro.')
}
