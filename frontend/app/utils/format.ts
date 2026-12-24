const pad = (n: number) => String(n).padStart(2, '0')

export const formatDate = (d: Date) => `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`
export const formatDateTime = (d: Date) => `${formatDate(d)} ${pad(d.getHours())}:${pad(d.getMinutes())}`
export const formatTime = (d: Date) => `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
export const formatDuration = (ms: number) => `${(ms / 1000).toFixed(1).replace('.', ',')} s`
export const formatSize = (bytes: number) => bytes >= 1048576
  ? `${(bytes / 1048576).toFixed(1).replace('.', ',')} MB`
  : `${Math.max(1, Math.round(bytes / 1024))} KB`
export const formatMoney = (n: number) =>
  `R$ ${n.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
export const formatPercent = (v: number) => `${Math.round(v * 100)}%`
