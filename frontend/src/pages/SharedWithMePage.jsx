import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  Download,
  Eye,
  Lock,
  RefreshCw,
  Users,
} from 'lucide-react'
import { documentsApi } from '../api/client'
import { formatBytes, formatDate } from '../utils/format'

export default function SharedWithMePage() {
  const [sharedDocs, setSharedDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')

  const loadShared = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await documentsApi.list()
      setSharedDocs(res.shared_with_me || [])
    } catch (err) {
      setError(err.message || 'Failed to load shared documents.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadShared()
  }, [loadShared])

  const handleDownload = async (doc) => {
    setActionError('')
    try {
      await documentsApi.download(doc.id, doc.original_filename)
    } catch (err) {
      setActionError(err.message || 'Unable to download document.')
      await loadShared()
    }
  }

  return (
    <section className="page">
      <div className="page-header">
        <div>
          <span className="eyebrow">
            <span className="dot" /> RECIPIENT ACCESS
          </span>
          <h1>Shared With Me</h1>
          <p className="muted">
            Documents other users have shared with your account. Permissions are verified by the
            server on every request.
          </p>
        </div>

        <button type="button" className="btn-secondary" onClick={loadShared} disabled={loading}>
          <RefreshCw size={15} />
          <span>Refresh</span>
        </button>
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
        {loading ? (
          <div className="state-box">Loading shared documents...</div>
        ) : sharedDocs.length === 0 ? (
          <div className="state-box empty-state">
            <Users size={28} className="accent-icon" />
            <h3>No shared documents available</h3>
            <p className="muted">
              When another TrustVault user grants you view or download access to a document, it
              will appear here.
            </p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Owner</th>
                  <th>Size</th>
                  <th>Permission</th>
                  <th>Uploaded</th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {sharedDocs.map((doc) => (
                  <tr key={doc.id}>
                    <td>
                      <Link to={`/documents/${doc.id}`} className="doc-link">
                        {doc.title}
                      </Link>
                      <div className="table-sub mono-cell">{doc.original_filename}</div>
                    </td>
                    <td>
                      <div>{doc.owner_name}</div>
                      <div className="table-sub">{doc.owner_email}</div>
                    </td>
                    <td>{formatBytes(doc.file_size)}</td>
                    <td>
                      {doc.permission === 'download' ? (
                        <span className="badge badge-teal">Preview &amp; Download</span>
                      ) : (
                        <span className="badge badge-amber">
                          <Lock size={12} /> View only
                        </span>
                      )}
                    </td>
                    <td>{formatDate(doc.created_at)}</td>
                    <td className="align-right">
                      <div className="row-actions">
                        <Link to={`/documents/${doc.id}`} className="btn-sm">
                          <Eye size={14} />
                          <span>Preview</span>
                        </Link>
                        {doc.can_download && (
                          <button
                            type="button"
                            className="btn-sm btn-sm-accent"
                            onClick={() => handleDownload(doc)}
                          >
                            <Download size={14} />
                            <span>Download</span>
                          </button>
                        )}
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
