// Sample data taken from docs/design/prototype.html. All companies and documents are fictitious.
import type { DocumentRecord, Step, StepKey, StepState } from '~~/shared/types/documents'
import { validate } from './validate'

const D = (y: number, m: number, d: number, h = 0, mi = 0, s = 0) => new Date(y, m - 1, d, h, mi, s)

export const step = (key: StepKey, state: StepState, note?: string | null, at?: Date, durationMs?: number): Step =>
  ({ key, state, note, at, durationMs })

/* ---------- conteúdo dos documentos ---------- */
export const SOURCE_LINES: Record<string, string[]> = {
  atlas: [
    'CONTRATO DE PRESTAÇÃO DE SERVIÇOS DE TECNOLOGIA Nº 118/2026', '',
    'CONTRATANTE: [[client:ATLAS ENGENHARIA S.A.]], inscrita no CNPJ sob o nº [[client_tax_id:48.291.736/0001-92]], com sede na Av. Paulista, 1.842, São Paulo/SP.',
    'CONTRATADA: [[contractor:LUME TECNOLOGIA DA INFORMAÇÃO LTDA.]], inscrita no CNPJ sob o nº [[contractor_tax_id:63.028.491/0001-07]], com sede na Rua Padre Chagas, 410, Porto Alegre/RS.', '',
    'CLÁUSULA 1ª — DO OBJETO',
    '1.1. Prestação de serviços de suporte e manutenção evolutiva do sistema de gestão de obras da CONTRATANTE.', '',
    'CLÁUSULA 2ª — DA VIGÊNCIA',
    '2.1. O presente contrato vigora de [[start_date:01/02/2027]] a [[end_date:31/01/2028]], podendo ser prorrogado por termo aditivo.', '',
    'CLÁUSULA 3ª — DO VALOR E DO REAJUSTE',
    '3.1. Pelos serviços, a CONTRATANTE pagará o valor mensal de [[monthly_amount:R$ 18.500,00]] (dezoito mil e quinhentos reais).',
    '3.2. O valor será reajustado anualmente pelo IPCA, na data de aniversário do contrato.', '',
    'CLÁUSULA 4ª — DA RESCISÃO',
    '4.1. Qualquer das partes poderá rescindir este contrato mediante aviso prévio de 60 (sessenta) dias.',
    '4.2. O atraso superior a 10 (dez) dias úteis no pagamento sujeita a CONTRATANTE a multa de 2% sobre o valor mensal.', '',
    'CLÁUSULA 5ª — DA CONFIDENCIALIDADE',
    '5.1. As partes manterão sigilo sobre as informações trocadas por 5 (cinco) anos após o término deste contrato.', '',
    'São Paulo, 14 de dezembro de 2026.'
  ],
  energia: [
    'ELÉTRICA VALE NORTE S.A. — NOTA FISCAL / CONTA DE ENERGIA', '',
    'CNPJ [[supplier_tax_id:27.561.084/0001-99]] · Nota nº [[invoice_number:2291-B]]',
    'Emissão: [[issue_date:05/12/2026]] · Vencimento: [[due_date:20/12/2026]]', '',
    'Consumo ativo — 3.482 kWh ........................ R$ 2.785,60',
    'Bandeira tarifária amarela ....................... R$ 65,30',
    'Contribuição de iluminação pública ............... R$ 38,10', '',
    'TOTAL A PAGAR ................................. [[total_amount:R$ 2.889,00]]'
  ]
};

export const SAMPLE_DATA = {
  papelaria: () => ({
    supplier: 'Papelaria Sul Comércio de Materiais Ltda.', supplier_tax_id: '19.384.627/0001-11', invoice_number: '004.571',
    issue_date: '15/12/2026', due_date: '14/01/2027', total_amount: 'R$ 3.616,20',
    items: [
      { description: 'Papel sulfite A4 75 g/m² (caixa com 10 resmas)', quantity: 6, unitPrice: 289.9 },
      { description: 'Toner compatível HP 58A', quantity: 4, unitPrice: 342.5 },
      { description: 'Pasta suspensa kraft (pacote com 50)', quantity: 3, unitPrice: 118 },
      { description: 'Etiqueta adesiva A4 (caixa com 100 folhas)', quantity: 2, unitPrice: 76.4 }
    ]
  }),
  atlas: () => ({
    client: 'Atlas Engenharia S.A.', client_tax_id: '48.291.736/0001-92',
    contractor: 'Lume Tecnologia da Informação Ltda.', contractor_tax_id: '63.028.491/0001-70',
    start_date: '01/02/2027', end_date: '31/01/2026', monthly_amount: 'R$ 18.500,00',
    clauses: [
      'Objeto: suporte e manutenção evolutiva do sistema de gestão de obras.',
      'Reajuste anual pelo IPCA na data de aniversário do contrato.',
      'Rescisão por qualquer das partes com aviso prévio de 60 dias.',
      'Multa de 2% sobre o valor mensal por atraso superior a 10 dias úteis.',
      'Confidencialidade por 5 anos após o término.'
    ]
  }),
  galpao: () => ({
    client: 'Cajamar Armazéns Gerais Ltda.', client_tax_id: '81.736.452/0001-38',
    contractor: 'Rota Sul Distribuidora Ltda.', contractor_tax_id: '34.902.715/0001-51',
    start_date: '01/01/2027', end_date: '31/12/2029', monthly_amount: 'R$ 62.400,00',
    clauses: [
      'Objeto: locação de galpão logístico de 4.800 m² com docas.',
      'Reajuste anual pelo IGP-M.',
      'Garantia por seguro-fiança equivalente a 3 aluguéis.',
      'Benfeitorias dependem de autorização por escrito.'
    ]
  }),
  orbita: () => ({
    customer: 'Órbita Logística S.A.', issue_date: '16/12/2026',
    scope: 'Implantação de portal de rastreio de cargas integrado ao ERP do cliente, em 3 fases ao longo de 12 semanas.',
    price: 'R$ 146.000,00', expiration_date: '15/01/2027', payment_terms: '30% na assinatura, 40% na entrega da fase 2 e 30% no aceite final'
  }),
  energia: () => ({
    supplier: 'Elétrica Vale Norte S.A.', supplier_tax_id: '27.561.084/0001-99', invoice_number: '2291-B',
    issue_date: '05/12/2026', due_date: '20/12/2026', total_amount: 'R$ 2.898,00',
    items: [
      { description: 'Consumo ativo — 3.482 kWh', quantity: 1, unitPrice: 2785.6 },
      { description: 'Bandeira tarifária amarela', quantity: 1, unitPrice: 65.3 },
      { description: 'Contribuição de iluminação pública', quantity: 1, unitPrice: 38.1 }
    ]
  })
};

export function seedDocuments(): DocumentRecord[] {
  const S = step
  const T0 = Date.now() - 9000;
  const docs: DocumentRecord[] = [
    {
      id: 'doc_K7M2QX', executionId: 'run_8F2Q1D', filename: 'contrato-locacao-galpao-cajamar.pdf', size: 1468006, extension: 'pdf',
      createdAt: new Date(T0), documentType: 'contract', classified: true, confidence: 0.93, status: 'running',
      data: SAMPLE_DATA.galpao(), corrections: {}, errors: {},
      steps: [S('classify', 'done', 'Contrato · confiança 93%', new Date(T0 + 2000), 1900), { ...S('extract', 'active', null, new Date(T0 + 4000)), startedAt: new Date(T0 + 4000) }, S('validate', 'pending'), S('review', 'pending'), S('finalize', 'pending')]
    },
    {
      id: 'doc_P4R8WN', executionId: 'run_3H9ZKA', filename: 'contrato-prestacao-servicos-atlas-lume.pdf', size: 612352, extension: 'pdf',
      createdAt: D(2026, 12, 23, 8, 52, 11), documentType: 'contract', classified: true, confidence: 0.91, status: 'awaiting_review',
      data: SAMPLE_DATA.atlas(), sourceLines: SOURCE_LINES.atlas, corrections: {}, errors: {},
      steps: [
        S('classify', 'done', 'Contrato · confiança 91%', D(2026, 12, 23, 8, 52, 13), 1700),
        S('extract', 'done', '8 campos extraídos', D(2026, 12, 23, 8, 52, 18), 4600),
        S('validate', 'failed', '2 regras falharam: CNPJ da contratada e fim da vigência.', D(2026, 12, 23, 8, 52, 19), 400),
        S('retry', 'failed', 'Nova extração retornou os mesmos 2 erros.', D(2026, 12, 23, 8, 52, 26), 6200),
        S('review', 'waiting', 'Fluxo pausado desde 08:52:26.', D(2026, 12, 23, 8, 52, 26)),
        S('finalize', 'pending')
      ]
    },
    {
      id: 'doc_B2N6TC', executionId: 'run_7Y4MPE', filename: 'nf-004571-papelaria-sul.pdf', size: 184320, extension: 'pdf',
      createdAt: D(2026, 12, 22, 16, 40, 2), documentType: 'invoice', classified: true, confidence: 0.96, status: 'completed',
      data: SAMPLE_DATA.papelaria(), corrections: {}, errors: {}, finishedAt: D(2026, 12, 22, 16, 40, 14),
      steps: [
        S('classify', 'done', 'Fatura · confiança 96%', D(2026, 12, 22, 16, 40, 4), 1500),
        S('extract', 'done', '7 campos e 4 itens extraídos', D(2026, 12, 22, 16, 40, 9), 4800),
        S('validate', 'done', '5 regras aprovadas', D(2026, 12, 22, 16, 40, 10), 300),
        S('review', 'skipped', 'Não necessária'),
        S('finalize', 'done', 'Resultado gravado', D(2026, 12, 22, 16, 40, 14), 600)
      ]
    },
    {
      id: 'doc_H9J3LV', executionId: 'run_2C6RWT', filename: 'proposta-comercial-orbita-q1-2027.txt', size: 9830, extension: 'txt',
      createdAt: D(2026, 12, 21, 11, 5, 40), documentType: 'commercial_proposal', classified: true, confidence: 0.88, status: 'completed',
      data: SAMPLE_DATA.orbita(), errors: {}, finishedAt: D(2026, 12, 21, 11, 32, 9),
      corrections: { expiration_date: { was: '15/01/2026', by: 'Marina Duarte', at: D(2026, 12, 21, 11, 32, 4) } },
      steps: [
        S('classify', 'done', 'Proposta · confiança 88%', D(2026, 12, 21, 11, 5, 42), 1300),
        S('extract', 'done', '6 campos extraídos', D(2026, 12, 21, 11, 5, 46), 3700),
        S('validate', 'failed', '1 regra falhou: validade anterior à data da proposta.', D(2026, 12, 21, 11, 5, 46), 300),
        S('retry', 'failed', 'Nova extração retornou o mesmo erro.', D(2026, 12, 21, 11, 5, 52), 5400),
        S('review', 'done', 'Aprovada com 1 correção por Marina Duarte.', D(2026, 12, 21, 11, 32, 4)),
        S('finalize', 'done', 'Resultado gravado', D(2026, 12, 21, 11, 32, 9), 500)
      ]
    },
    {
      id: 'doc_Z5F1QM', executionId: 'run_9K2DXS', filename: 'ata-reuniao-condominio-novembro.txt', size: 6144, extension: 'txt',
      createdAt: D(2026, 12, 20, 19, 22, 31), documentType: 'unknown', classified: true, confidence: 0.41, status: 'completed', finishedAt: D(2026, 12, 20, 19, 22, 36),
      data: {}, corrections: {}, errors: {},
      steps: [
        S('classify', 'done', 'Desconhecido · confiança 41%', D(2026, 12, 20, 19, 22, 33), 1600),
        S('extract', 'skipped', 'Não executada'),
        S('validate', 'skipped', 'Não executada'), S('review', 'skipped', 'Não executada'),
        S('finalize', 'done', 'Resultado gravado sem campos extraídos', D(2026, 12, 20, 19, 22, 36), 2400)
      ]
    },
    {
      id: 'doc_W3E7GA', executionId: 'run_5T8NHB', filename: 'fatura-energia-novembro-2026.pdf', size: 241664, extension: 'pdf',
      createdAt: D(2026, 12, 19, 10, 3, 12), documentType: 'invoice', classified: true, confidence: 0.94, status: 'rejected',
      data: SAMPLE_DATA.energia(), sourceLines: SOURCE_LINES.energia, corrections: {}, errors: {},
      rejection: { reason: 'Documento duplicado: esta conta já foi lançada pela NF 2291 enviada em 12/12. Não processar de novo.', by: 'Rafael Moura', at: D(2026, 12, 19, 10, 41, 50) },
      steps: [
        S('classify', 'done', 'Fatura · confiança 94%', D(2026, 12, 19, 10, 3, 14), 1400),
        S('extract', 'done', '6 campos e 3 itens extraídos', D(2026, 12, 19, 10, 3, 19), 4500),
        S('validate', 'failed', '1 regra falhou: soma dos itens difere do valor total.', D(2026, 12, 19, 10, 3, 19), 300),
        S('retry', 'failed', 'Nova extração retornou o mesmo erro.', D(2026, 12, 19, 10, 3, 25), 5800),
        S('review', 'done', 'Decisão: rejeitar, por Rafael Moura.', D(2026, 12, 19, 10, 41, 50)),
        S('finalize', 'skipped', 'Não executada')
      ]
    },
    {
      id: 'doc_F8D4KS', executionId: 'run_1A7VQE', filename: 'proposta-comercial-horizonte.pdf', size: 402432, extension: 'pdf',
      createdAt: D(2026, 12, 18, 14, 12, 5), finishedAt: D(2026, 12, 18, 14, 12, 19), documentType: 'commercial_proposal', classified: true, confidence: 0.9, status: 'failed',
      data: {}, corrections: {}, errors: {},
      failure: { step: 'Extrair', code: 'ERR_LLM_PROVIDER', message: 'O provedor de IA não respondeu, mesmo depois de duas novas tentativas. A execução foi encerrada sem extrair dados.' },
      steps: [
        S('classify', 'done', 'Proposta · confiança 90%', D(2026, 12, 18, 14, 12, 7), 1500),
        S('extract', 'failed', 'Provedor de IA indisponível.', D(2026, 12, 18, 14, 12, 19), 11800),
        S('validate', 'skipped', 'Não executada'), S('review', 'skipped', 'Não executada'), S('finalize', 'skipped', 'Não executada')
      ]
    }
  ];
  for (const doc of docs) {
    if (doc.status === 'awaiting_review' || doc.status === 'rejected') doc.errors = validate(doc.documentType, doc.data).errors
  }
  return docs
}
