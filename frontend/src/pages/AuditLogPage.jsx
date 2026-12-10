import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, AlertCircle, RefreshCw, ShieldCheck } from 'lucide-react'
import { auditApi, documentsApi } from '../api/client'
import { formatAction, formatDate } from '../utils/format'

export default function AuditLogPage() {
  const [logs, setLogs] = useState([])
  const [ownedDocs, setOwnedDocs] = useState([])
  const [documentFilter, setDocumentFilter] = useState('')
  const [resultFilter, setResultFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [auditRes, docsRes] = await Promise.all([
        auditApi.listAll({
          documentId: documentFilter || undefined,
          result: resultFilter || undefined,
        }),
        documentsApi.list(),
      ])
      setLogs(auditRes)
      setOwnedDocs(docsRes.owned || [])
    } catch (err) {
      setError(err.message || 'Failed to load audit log.')
    } finally {
      setLoading(false)
    }
  }, [documentFilter, resultFilter])

  useEffect(() => {
    loadData()
  }, [loadData])

  return (
    <section className="page">
      <div className="page-header">
        <div>
          <span className="eyebrow">
            <span className="dot" /> SECURITY TELEMETRY
          </span>
          <h1>Audit Log</h1>
          <p className="muted">
            Owner-only record of every allowed and denied access attempt across your documents.
          </p>
        </div>

        <button type="button" className="btn-secondary" onClick={loadData} disabled={loading}>
          <RefreshCw size={15} />
          <span>Refresh</span>
        </button>
      </div>

      <div className="card">
        <div className="filter-bar">
          <label className="filter-field">
            <span>Document</span>
            <select
              value={documentFilter}
              onChange={(e) => setDocumentFilter(e.target.value)}
            >
              <option value="">All owned documents</option>
              {ownedDocs.map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.title}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-field">
            <span>Outcome</span>
            <select value={resultFilter} onChange={(e) => setResultFilter(e.target.value)}>
              <option value="">All outcomes</option>
              <option value="allowed">Allowed only</option>
              <option value="denied">Denied only</option>
            </select>
          </label>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="state-box">Loading audit records...</div>
        ) : logs.length === 0 ? (
          <div className="state-box empty-state">
            <ShieldCheck size={28} className="accent-icon" />
            <h3>No matching audit events</h3>
            <p className="muted">
              Real security events appear here as documents are uploaded, shared, previewed,
              downloaded, or denied.
            </p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Actor</th>
                  <th>Document</th>
                  <th>Action</th>
                  <th>Result</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((entry) => (
                  <tr key={entry.id}>
                    <td>{formatDate(entry.created_at)}</td>
                    <td>{entry.actor_email || 'System'}</td>
                    <td>
                      {entry.document_id ? (
                        <Link to={`/documents/${entry.document_id}`} className="doc-link">
                          {entry.document_title || `Document #${entry.document_id}`}
                        </Link>
                      ) : (
                        <span className="muted">
                          {entry.document_title ? `${entry.document_title} (deleted)` : '—'}
                        </span>
                      )}
                    </td>
                    <td>
                      <span className="action-cell">
                        <Activity size={13} className="accent-icon" />
                        <span>{formatAction(entry.action)}</span>
                      </span>
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          entry.result === 'allowed' ? 'badge-teal' : 'badge-red'
                        }`}
                      >
                        {entry.result}
                      </span>
                    </td>
                    <td className="table-sub">{entry.reason || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  )
}
