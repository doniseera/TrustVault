import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowLeft, FileUp, Lock, UploadCloud } from 'lucide-react'
import { documentsApi } from '../api/client'
import { formatBytes } from '../utils/format'

export default function UploadPage() {
  const navigate = useNavigate()
  const [file, setFile] = useState(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState('')
  const [uploading, setUploading] = useState(false)

  const handleFileChange = (e) => {
    const selected = e.target.files?.[0] || null
    setFile(selected)
    setError('')
    if (selected && !title.trim()) {
      setTitle(selected.name)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!file) {
      setError('Please select a file to upload.')
      return
    }

    setError('')
    setUploading(true)
    try {
      const formData = new FormData()
      formData.append('file', file)
      if (title.trim()) formData.append('title', title.trim())
      if (description.trim()) formData.append('description', description.trim())

      const created = await documentsApi.upload(formData)
      navigate(`/documents/${created.id}`, {
        state: { banner: 'Document uploaded to private storage.' },
      })
    } catch (err) {
      setError(err.message || 'Upload failed. Please verify the file type and size.')
    } finally {
      setUploading(false)
    }
  }

  return (
    <section className="page">
      <div className="page-header">
        <div>
          <Link to="/dashboard" className="back-link">
            <ArrowLeft size={15} /> Back to My Vault
          </Link>
          <h1>Upload confidential document</h1>
          <p className="muted">
            Files are stored under randomized server-side names in private storage outside public
            web roots.
          </p>
        </div>
      </div>

      <div className="card form-card">
        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="stack-form">
          <label className="dropzone">
            <input type="file" onChange={handleFileChange} className="sr-only" />
            <div className="feature-icon">
              <FileUp size={20} />
            </div>
            {file ? (
              <div className="dropzone-info">
                <strong>{file.name}</strong>
                <span>{formatBytes(file.size)} · Ready for encrypted-in-transit upload</span>
              </div>
            ) : (
              <div className="dropzone-info">
                <strong>Choose a file from your device</strong>
                <span>
                  Supported: PDF, TXT, MD, CSV, JSON, PNG, JPG, WEBP, DOC/DOCX, XLS/XLSX, PPT/PPTX
                  (max 20 MB)
                </span>
              </div>
            )}
          </label>

          <label className="field">
            <span>Document title</span>
            <input
              type="text"
              maxLength={255}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Q4 Security Assessment"
            />
          </label>

          <label className="field">
            <span>Description (optional)</span>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Context for recipients or audit reviewers"
            />
          </label>

          <div className="security-note">
            <Lock size={15} />
            <span>
              Only you have access by default. You can grant and revoke view-only or download
              shares after upload.
            </span>
          </div>

          <div className="form-actions">
            <Link to="/dashboard" className="btn-secondary">
              Cancel
            </Link>
            <button type="submit" className="btn-primary" disabled={uploading}>
              <UploadCloud size={16} />
              <span>{uploading ? 'Uploading...' : 'Upload to vault'}</span>
            </button>
          </div>
        </form>
      </div>
    </section>
  )
}
