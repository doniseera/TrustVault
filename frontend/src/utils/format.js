export function formatBytes(bytes) {
  if (bytes === 0) return '0 B'
  if (!bytes || Number.isNaN(bytes)) return '—'
  const units = ['B', 'KB', 'MB', 'GB']
  const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  const value = bytes / 1024 ** idx
  return `${value >= 10 || idx === 0 ? value.toFixed(0) : value.toFixed(1)} ${units[idx]}`
}

export function formatDate(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

const ACTION_LABELS = {
  document_upload: 'Uploaded document',
  document_view: 'Viewed details',
  document_preview: 'Previewed document',
  document_download: 'Downloaded original',
  document_delete: 'Deleted document',
  share_list: 'Listed shares',
  share_create: 'Granted share',
  share_update: 'Updated permission',
  share_revoke: 'Revoked share',
  audit_view: 'Viewed audit log',
}

export function formatAction(action) {
  return ACTION_LABELS[action] || action
}
