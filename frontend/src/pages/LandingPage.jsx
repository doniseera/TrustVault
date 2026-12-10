import React from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  FileText,
  LockKeyhole,
  ShieldCheck,
  UploadCloud,
  Users,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const features = [
  {
    icon: FileText,
    title: 'Private documents',
    text: 'Keep confidential files in private server-side storage outside any public web root.',
  },
  {
    icon: Users,
    title: 'Controlled sharing',
    text: 'Share with specific registered users using view-only or download permissions.',
  },
  {
    icon: LockKeyhole,
    title: 'Immediate revocation',
    text: 'Access is rechecked against the database on every single protected request.',
  },
  {
    icon: Activity,
    title: 'Audit trail',
    text: 'Track successful and denied document access attempts with timestamps and reasons.',
  },
]

export default function LandingPage() {
  const { isAuthenticated } = useAuth()

  return (
    <div className="landing">
      <section className="hero">
        <div className="eyebrow">
          <span className="dot" /> PRIVATE BY DESIGN
        </div>
        <h1>
          Your documents.
          <br />
          <em>Your control.</em>
        </h1>
        <p className="intro">
          A secure workspace for sharing confidential documents with the right people — and
          only for as long as you choose.
        </p>
        <div className="hero-actions">
          {isAuthenticated ? (
            <>
              <Link to="/dashboard" className="btn-primary">
                <ShieldCheck size={17} />
                <span>Open my vault</span>
                <ArrowRight size={16} />
              </Link>
              <Link to="/upload" className="btn-secondary">
                <UploadCloud size={17} />
                <span>Upload document</span>
              </Link>
            </>
          ) : (
            <>
              <Link to="/register" className="btn-primary">
                <ShieldCheck size={17} />
                <span>Get started</span>
                <ArrowRight size={16} />
              </Link>
              <Link to="/login" className="btn-secondary">
                <span>Sign in to vault</span>
              </Link>
            </>
          )}
        </div>
      </section>

      <section className="feature-grid">
        {features.map(({ icon: Icon, title, text }) => (
          <article className="feature" key={title}>
            <div className="feature-icon">
              <Icon size={19} />
            </div>
            <h2>{title}</h2>
            <p>{text}</p>
          </article>
        ))}
      </section>
    </div>
  )
}
