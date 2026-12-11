import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { authApi, getStoredToken, setStoredToken } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const clearSession = useCallback(() => {
    setStoredToken(null)
    setUser(null)
  }, [])

  const loadUser = useCallback(async () => {
    const token = getStoredToken()
    if (!token) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const me = await authApi.me()
      setUser(me)
    } catch {
      clearSession()
    } finally {
      setLoading(false)
    }
  }, [clearSession])

  useEffect(() => {
    loadUser()
  }, [loadUser])

  useEffect(() => {
    const handleUnauthorized = () => clearSession()
    window.addEventListener('trustvault:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('trustvault:unauthorized', handleUnauthorized)
  }, [clearSession])

  const login = useCallback(async (credentials) => {
    const data = await authApi.login(credentials)
    setStoredToken(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const register = useCallback(async (payload) => {
    const data = await authApi.register(payload)
    setStoredToken(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        login,
        register,
        logout: clearSession,
        refreshUser: loadUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
