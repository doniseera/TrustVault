import React, { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { AlertCircle, LockKeyhole, LogIn } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const rawFrom = location.state?.from?.pathname
  const from =
    rawFrom && rawFrom !== '/login' && rawFrom !== '/register' ? rawFrom : '/dashboard'

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login({ email: email.trim(), password })
      navigate(from, { replace: true })
    } catch (err) {
      setError(err.message || 'Unable to sign in. Please check your credentials.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="auth-wrap">
      <div className="card auth-card">
        <div className="auth-header">
          <div className="feature-icon">
            <LockKeyhole size={19} />
          </div>
          <h1>Sign in to TrustVault</h1>
          <p className="muted">Access your private vault, shared files, and audit logs.</p>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="stack-form">
          <label className="field">
            <span>Email address</span>
            <input
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alice@company.com"
            />
          </label>

          <label className="field">
            <span>Password</span>
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
            />
          </label>

          <button type="submit" className="btn-primary full-width" disabled={submitting}>
            <LogIn size={16} />
            <span>{submitting ? 'Signing in...' : 'Sign in'}</span>
          </button>
        </form>

        <p className="auth-footer">
          Need an account? <Link to="/register">Create a TrustVault account</Link>
        </p>
      </div>
    </section>
  )
}
