import React from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  Activity,
  FolderLock,
  LogOut,
  ShieldCheck,
  UploadCloud,
  Users,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function Layout({ children }) {
  const { user, isAuthenticated, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="shell">
      <header className="nav">
        <Link to={isAuthenticated ? '/dashboard' : '/'} className="brand">
          <span className="brand-icon">
            <ShieldCheck size={21} />
          </span>
          <span>TrustVault</span>
        </Link>

        {isAuthenticated ? (
          <>
            <nav className="nav-links" aria-label="Primary navigation">
              <NavLink
                to="/dashboard"
                className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
              >
                <FolderLock size={16} />
                <span>My Vault</span>
              </NavLink>
              <NavLink
                to="/shared"
                className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
              >
                <Users size={16} />
                <span>Shared With Me</span>
              </NavLink>
              <NavLink
                to="/upload"
                className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
              >
                <UploadCloud size={16} />
                <span>Upload</span>
              </NavLink>
              <NavLink
                to="/audit"
                className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
              >
                <Activity size={16} />
                <span>Audit Log</span>
              </NavLink>
            </nav>

            <div className="nav-user">
              <div className="user-chip" title={user.email}>
                <span className="user-name">{user.full_name}</span>
                <span className="user-email">{user.email}</span>
              </div>
              <button type="button" className="btn-ghost" onClick={handleLogout}>
                <LogOut size={15} />
                <span>Sign out</span>
              </button>
            </div>
          </>
        ) : (
          <div className="nav-actions">
            <span className="tag">SECURE DOCUMENT SHARING</span>
            <Link to="/login" className="btn-ghost">
              Sign in
            </Link>
            <Link to="/register" className="btn-primary-sm">
              Create account
            </Link>
          </div>
        )}
      </header>

      <main className="main-content">{children}</main>

      <footer>
        <span>
          <ShieldCheck size={15} /> TrustVault security workspace
        </span>
        <span>Server-enforced access control · Private storage · Full audit trail</span>
      </footer>
    </div>
  )
}
