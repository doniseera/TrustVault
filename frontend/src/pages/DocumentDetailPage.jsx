import React, { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Eye,
  Lock,
  RefreshCw,
  Share2,
  ShieldAlert,
  Trash2,
  UserPlus,
} from 'lucide-react'
import { auditApi, documentsApi, sharesApi } from '../api/client'
import { formatAction, formatBytes, formatDate } from '../utils/format'

export default function DocumentDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const location = useLocation()

  const [doc, setDoc] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [banner, setBanner] = useState(location.state?.banner || '')

  // Preview state
  const [previewState, setPreviewState] = useState({
    loading: false,
    error: '',
    kind: null,
    json: null,
    objectUrl: null,
    contentType: '',
  })

  // Share form state
  const [recipientIdentifier, setRecipientIdentifier] = useState('')
  const [sharePermission, setSharePermission] = useState('view')
  const [shareBusy, setShareBusy] = useState(false)
  const [shareError, setShareError] = useState('')

  // Document audit logs (owner only)
  const [auditLogs, setAuditLogs] = useState([])
  const [auditLoading, setAuditLoading] = useState(false)

  // Delete confirmation
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const revokeCurrentObjectUrl = (url) => {
    if (url) {
      URL.revokeObjectURL(url)
    }
  }

  const loadPreview = useCallback(async () => {
    setPreviewState((prev) => {
      revokeCurrentObjectUrl(prev.objectUrl)
      return {
        loading: true,
        error: '',
        kind: null,
        json: null,
        objectUrl: null,
        contentType: '',
      }
    })

    try {
      const res = await documentsApi.preview(id)
      if (res.kind === 'json') {
        setPreviewState({
          loading: false,
          error: '',
          kind: 'json',
          json: res.data,
          objectUrl: null,
          contentType: 'application/json',
        })
      } else {
        const objectUrl = URL.createObjectURL(res.blob)
        setPreviewState({
          loading: false,
          error: '',
          kind: 'blob',
          json: null,
          objectUrl,
          contentType: res.contentType,
        })
      }
    } catch (err) {
      setPreviewState({
        loading: false,
        error: err.message || 'Unable to load preview.',
        kind: null,
        json: null,
        objectUrl: null,
        contentType: '',
      })
    }
  }, [id])

  const loadAudit = useCallback(async () => {
    setAuditLoading(true)
    try {
      const logs = await auditApi.listForDocument(id)
      setAuditLogs(logs)
    } catch {
      setAuditLogs([])
    } finally {
      setAuditLoading(false)
    }
  }, [id])

  const loadDetail = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const detail = await documentsApi.detail(id)
      setDoc(detail)
      await loadPreview()
      if (detail.can_manage_shares) {
        await loadAudit()
      }
    } catch (err) {
      setDoc(null)
      setError(err.message || 'You do not have permission to view this document.')
    } finally {
      setLoading(false)
    }
  }, [id, loadAudit, loadPreview])

  useEffect(() => {
    loadDetail()
    return () => {
      setPreviewState((prev) => {
        revokeCurrentObjectUrl(prev.objectUrl)
        return prev
      })
    }
  }, [loadDetail])

  const handleDownload = async () => {
    setShareError('')
    setBanner('')
    try {
      await documentsApi.download(doc.id, doc.original_filename)
      if (doc.can_manage_shares) {
        await loadAudit()
      }
    } catch (err) {
      setError(err.message || 'Download denied.')
    }
  }

  const handleCreateShare = async (e) => {
    e.preventDefault()
    setShareError('')
    setBanner('')
    const trimmed = recipientIdentifier.trim()
    if (!trimmed) {
      setShareError('Enter a registered user email or numeric user ID.')
      return
    }

    const payload = /^\d+$/.test(trimmed)
      ? { recipient_id: Number(trimmed), permission: sharePermission }
      : { recipient_email: trimmed, permission: sharePermission }

    setShareBusy(true)
    try {
      await sharesApi.create(doc.id, payload)
      setRecipientIdentifier('')
      setBanner('Share access updated.')
      await loadDetail()
    } catch (err) {
      setShareError(err.message || 'Could not grant share.')
    } finally {
      setShareBusy(false)
    }
  }

  const handleUpdatePermission = async (share, nextPermission) => {
    setShareError('')
    setBanner('')
    try {
      await sharesApi.update(doc.id, share.id, { permission: nextPermission })
      setBanner(`Updated ${share.recipient_email} to ${nextPermission} access.`)
      await loadDetail()
    } catch (err) {
      setShareError(err.message || 'Could not update share permission.')
    }
  }

  const handleRevoke = async (share) => {
    setShareError('')
    setBanner('')
    try {
      await sharesApi.revoke(doc.id, share.id)
      setBanner(`Revoked access for ${share.recipient_email}.`)
      await loadDetail()
    } catch (err) {
      setShareError(err.message || 'Could not revoke share.')
    }
  }

  const handleDelete = async () => {
    setDeleting(true)
    setError('')
    try {
      await documentsApi.remove(doc.id)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(err.message || 'Failed to delete document.')
      setDeleting(false)
    }
  }

  if (loading) {
    return (
      <section className="page">
        <div className="card state-box">Loading document and verifying server permissions...</div>
      </section>
    )
  }

  if (error && !doc) {
    return (
      <section className="page">
        <Link to="/dashboard" className="back-link">
          <ArrowLeft size={15} /> Back to My Vault
        </Link>
        <div className="card state-box empty-state">
          <ShieldAlert size={30} className="danger-icon" />
          <h2>Access denied or unavailable</h2>
          <p className="muted">{error}</p>
          <Link to="/dashboard" className="btn-secondary">
            Return to My Vault
          </Link>
        </div>
      </section>
    )
  }

  return (
    <section className="page">
      <div className="page-header">
        <div>
          <Link
            to={doc.permission === 'owner' ? '/dashboard' : '/shared'}
            className="back-link"
          >
            <ArrowLeft size={15} />{' '}
            {doc.permission === 'owner' ? 'Back to My Vault' : 'Back to Shared With Me'}
          </Link>
          <h1>{doc.title}</h1>
          <p className="muted">
            {doc.original_filename} · {formatBytes(doc.file_size)} · Owner: {doc.owner_name} (
            {doc.owner_email})
          </p>
        </div>

        <div className="header-actions">
          {doc.permission === 'owner' && <span className="badge badge-teal">Owner</span>}
          {doc.permission === 'download' && (
            <span className="badge badge-teal">Preview &amp; Download</span>
          )}
          {doc.permission === 'view' && (
            <span className="badge badge-amber">
              <Lock size={12} /> View only (no download)
            </span>
          )}

          {doc.can_download ? (
            <button type="button" className="btn-primary" onClick={handleDownload}>
              <Download size={16} />
              <span>Download original</span>
            </button>
          ) : (
            <span className="hint-pill">Download disabled for view-only recipients</span>
          )}
        </div>
      </div>

      {banner && (
        <div className="alert alert-success" role="status">
          <CheckCircle2 size={16} />
          <span>{banner}</span>
        </div>
      )}

      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2>
                <Eye size={17} /> Controlled Preview
              </h2>
              <p className="muted">
                Served through an authenticated, non-cacheable endpoint after checking live
                permissions.
              </p>
            </div>
            <button
              type="button"
              className="btn-sm"
              onClick={async () => {
                await loadPreview()
                if (doc.can_manage_shares) await loadAudit()
              }}
              disabled={previewState.loading}
            >
              <RefreshCw size={14} />
              <span>Reload preview</span>
            </button>
          </div>

          {previewState.loading ? (
            <div className="state-box">Loading preview...</div>
          ) : previewState.error ? (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={16} />
              <span>{previewState.error}</span>
            </div>
          ) : previewState.kind === 'json' && previewState.json?.preview_type === 'text' ? (
            <div>
              {previewState.json.message && (
                <p className="muted small-note">{previewState.json.message}</p>
              )}
              <pre className="preview-text">{previewState.json.content}</pre>
            </div>
          ) : previewState.kind === 'json' ? (
            <div className="state-box">
              <p className="muted">{previewState.json?.message}</p>
            </div>
          ) : previewState.kind === 'blob' && previewState.objectUrl ? (
            previewState.contentType.startsWith('image/') ? (
              <div className="preview-media-wrap">
                <img
                  src={previewState.objectUrl}
                  alt={doc.original_filename}
                  className="preview-image"
                />
              </div>
            ) : (
              <iframe
                title={doc.original_filename}
                src={previewState.objectUrl}
                className="preview-frame"
              />
            )
          ) : null}
        </div>

        <aside className="card metadata-card">
          <h2>Document Security Details</h2>
          <dl className="meta-list">
            <div>
              <dt>Uploaded</dt>
              <dd>{formatDate(doc.created_at)}</dd>
            </div>
            <div>
              <dt>Content type</dt>
              <dd className="mono-cell">{doc.content_type}</dd>
            </div>
            <div>
              <dt>SHA-256 checksum</dt>
              <dd className="mono-cell break-all">{doc.sha256_hash}</dd>
            </div>
            {doc.description && (
              <div>
                <dt>Description</dt>
                <dd>{doc.description}</dd>
              </div>
            )}
          </dl>

          {doc.can_manage_shares && (
            <div className="danger-zone">
              {!confirmDelete ? (
                <button
                  type="button"
                  className="btn-danger-outline full-width"
                  onClick={() => setConfirmDelete(true)}
                >
                  <Trash2 size={15} />
                  <span>Delete document permanently</span>
                </button>
              ) : (
                <div className="confirm-box">
                  <p>
                    Delete this document and remove its file from private storage? Audit history
                    entries will remain preserved.
                  </p>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => setConfirmDelete(false)}
                      disabled={deleting}
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      className="btn-danger"
                      onClick={handleDelete}
                      disabled={deleting}
                    >
                      {deleting ? 'Deleting...' : 'Confirm delete'}
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </aside>
      </div>

      {doc.can_manage_shares && (
        <>
          <div className="card">
            <div className="card-header">
              <div>
                <h2>
                  <Share2 size={17} /> Share Management
                </h2>
                <p className="muted">
                  Grant access by registered email or user ID. Revoking access takes effect on the
                  next server request.
                </p>
              </div>
            </div>

            {shareError && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={16} />
                <span>{shareError}</span>
              </div>
            )}

            <form onSubmit={handleCreateShare} className="share-form">
              <input
                type="text"
                value={recipientIdentifier}
                onChange={(e) => setRecipientIdentifier(e.target.value)}
                placeholder="Recipient email (e.g. bob@company.com) or user ID"
                required
              />
              <select
                value={sharePermission}
                onChange={(e) => setSharePermission(e.target.value)}
                aria-label="Share permission"
              >
                <option value="view">View only (no download)</option>
                <option value="download">Preview &amp; Download</option>
              </select>
              <button type="submit" className="btn-primary" disabled={shareBusy}>
                <UserPlus size={16} />
                <span>{shareBusy ? 'Granting...' : 'Share access'}</span>
              </button>
            </form>

            {!doc.shares || doc.shares.length === 0 ? (
              <div className="state-box">
                No shares have been created for this document yet. Only you can access it.
              </div>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Recipient</th>
                      <th>Permission</th>
                      <th>Status</th>
                      <th>Updated</th>
                      <th className="align-right">Controls</th>
                    </tr>
                  </thead>
                  <tbody>
                    {doc.shares.map((share) => (
                      <tr key={share.id}>
                        <td>
                          <div>{share.recipient_name}</div>
                          <div className="table-sub">
                            {share.recipient_email} (ID #{share.recipient_id})
                          </div>
                        </td>
                        <td>
                          {share.is_revoked ? (
                            <span className="badge badge-neutral">{share.permission}</span>
                          ) : (
                            <select
                              className="inline-select"
                              value={share.permission}
                              onChange={(e) => handleUpdatePermission(share, e.target.value)}
                              aria-label={`Permission for ${share.recipient_email}`}
                            >
                              <option value="view">View only</option>
                              <option value="download">Preview &amp; Download</option>
                            </select>
                          )}
                        </td>
                        <td>
                          {share.is_revoked ? (
                            <span className="badge badge-red">Revoked</span>
                          ) : (
                            <span className="badge badge-teal">Active</span>
                          )}
                        </td>
                        <td>{formatDate(share.revoked_at || share.updated_at)}</td>
                        <td className="align-right">
                          {share.is_revoked ? (
                            <button
                              type="button"
                              className="btn-sm"
                              onClick={() =>
                                sharesApi
                                  .create(doc.id, {
                                    recipient_id: share.recipient_id,
                                    permission: share.permission,
                                  })
                                  .then(() => {
                                    setBanner(`Restored ${share.recipient_email} access.`)
                                    return loadDetail()
                                  })
                                  .catch((err) => setShareError(err.message))
                              }
                            >
                              Restore
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="btn-sm btn-sm-danger"
                              onClick={() => handleRevoke(share)}
                            >
                              Revoke
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <h2>
                  <Activity size={17} /> Document Audit Trail
                </h2>
                <p className="muted">
                  Chronological log of allowed and denied operations on this document.
                </p>
              </div>
              <button
                type="button"
                className="btn-sm"
                onClick={loadAudit}
                disabled={auditLoading}
              >
                <RefreshCw size={14} />
                <span>Refresh log</span>
              </button>
            </div>

            {auditLoading ? (
              <div className="state-box">Loading audit history...</div>
            ) : auditLogs.length === 0 ? (
              <div className="state-box">No audit entries recorded yet.</div>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Actor</th>
                      <th>Action</th>
                      <th>Outcome</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditLogs.map((entry) => (
                      <tr key={entry.id}>
                        <td>{formatDate(entry.created_at)}</td>
                        <td>{entry.actor_email || 'System'}</td>
                        <td>{formatAction(entry.action)}</td>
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
        </>
      )}
    </section>
  )
}
