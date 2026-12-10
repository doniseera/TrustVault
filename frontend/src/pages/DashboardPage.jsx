import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  AlertCircle,
  Download,
  Eye,
  FileText,
  FolderLock,
  RefreshCw,
  Share2,
  Shield,
  UploadCloud,
  Users,
} from 'lucide-react'
import { documentsApi } from '../api/client'
import { formatBytes, formatDate } from '../utils/format'

export default function DashboardPage() {
  const [data, setData] = useState({ owned: [], shared_with_me: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')

  const loadDocuments = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await documentsApi.list()
      setData(res)
    } catch (err) {
      setError(err.message || 'Failed to load your documents.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDocuments()
  }, [loadDocuments])

  const handleDownload = async (doc) => {
    setActionError('')
    try {
      await documentsApi.download(doc.id, doc.original_filename)
    } catch (err) {
      setActionError(err.message || 'Download failed.')
    }
  }

  const totalActiveShares = data.owned.reduce(
    (sum, doc) => sum + (doc.active_share_count || 0),
    0
  )

  return (
    <section className="page">
      <div className="page-header">
        <div>
          <span className="eyebrow">
            <span className="dot" /> VAULT OVERVIEW
          </span>
          <h1>My Security Vault</h1>
          <p className="muted">
            Manage confidential documents you own, control recipient permissions, and review access
            history.
          </p>
        </div>

        <div className="header-actions">
          <button type="button" className="btn-secondary" onClick={loadDocuments} disabled={loading}>
            <RefreshCw size={15} />
            <span>Refresh</span>
          </button>
          <Link to="/upload" className="btn-primary">
            <UploadCloud size={16} />
            <span>Upload document</span>
          </Link>
        </div>
      </div>

      <div className="summary-grid">
        <article className="stat-card">
          <div className="stat-top">
            <span className="stat-label">Owned documents</span>
            <FolderLock size={17} className="accent-icon" />
          </div>
          <strong className="stat-value">{data.owned.length}</strong>
          <span className="stat-sub">Stored in private server storage</span>
        </article>

        <article className="stat-card">
          <div className="stat-top">
            <span className="stat-label">Active shares granted</span>
            <Share2 size={17} className="accent-icon" />
          </div>
          <strong className="stat-value">{totalActiveShares}</strong>
          <span className="stat-sub">Checked live on every request</span>
        </article>

        <article className="stat-card">
          <div className="stat-top">
            <span className="stat-label">Shared with me</span>
            <Users size={17} className="accent-icon" />
          </div>
          <strong className="stat-value">{data.shared_with_me.length}</strong>
          <Link to="/shared" className="stat-link">
            Open shared workspace →
          </Link>
        </article>

        <article className="stat-card">
          <div className="stat-top">
            <span className="stat-label">Audit visibility</span>
            <Activity size={17} className="accent-icon" />
          </div>
          <strong className="stat-value">Active</strong>
          <Link to="/audit" className="stat-link">
            Inspect security events →
          </Link>
        </article>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {actionError && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={16} />
          <span>{actionError}</span>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <div>
            <h2>Documents you own</h2>
            <p className="muted">
              Only you can grant, modify, or revoke access to these documents.
            </p>
          </div>
          <span className="badge badge-neutral">
            <Shield size={13} /> Owner control
          </span>
        </div>

        {loading ? (
          <div className="state-box">Loading your vault documents...</div>
        ) : data.owned.length === 0 ? (
          <div className="state-box empty-state">
            <FileText size={28} className="accent-icon" />
            <h3>No confidential documents yet</h3>
            <p className="muted">
              Upload a PDF, text report, image, or office file to share securely with registered
              users.
            </p>
            <Link to="/upload" className="btn-primary">
              <UploadCloud size={16} />
              <span>Upload your first document</span>
            </Link>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Filename</th>
                  <th>Size</th>
                  <th>Active shares</th>
                  <th>Uploaded</th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {data.owned.map((doc) => (
                  <tr key={doc.id}>
                    <td>
                      <Link to={`/documents/${doc.id}`} className="doc-link">
                        {doc.title}
                      </Link>
                      {doc.description && <div className="table-sub">{doc.description}</div>}
                    </td>
                    <td className="mono-cell">{doc.original_filename}</td>
                    <td>{formatBytes(doc.file_size)}</td>
                    <td>
                      <span
                        className={`badge ${
                          doc.active_share_count > 0 ? 'badge-teal' : 'badge-neutral'
                        }`}
                      >
                        {doc.active_share_count}{' '}
                        {doc.active_share_count === 1 ? 'recipient' : 'recipients'}
                      </span>
                    </td>
                    <td>{formatDate(doc.created_at)}</td>
                    <td className="align-right">
                      <div className="row-actions">
                        <Link to={`/documents/${doc.id}`} className="btn-sm">
                          <Eye size={14} />
                          <span>Manage</span>
                        </Link>
                        <button
                          type="button"
                          className="btn-sm"
                          onClick={() => handleDownload(doc)}
                          title="Download original file"
                        >
                          <Download size={14} />
                        </button>
                      </div>
                    </td>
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
