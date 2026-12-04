import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { activityStore, api, apiForm, toast, tokenStore } from './api'

const AuthContext = createContext(null)

/** Deux espaces : commerçant et administrateur. Le rôle est lu dans le jeton, puis confirmé par le serveur. */
export function AuthProvider({ children }) {
  const [merchant, setMerchant] = useState(null)
  const [admin, setAdmin] = useState(null)
  const [ready, setReady] = useState(false)

  const loadMe = useCallback(async () => {
    if (!tokenStore.get()) { setMerchant(null); setAdmin(null); setReady(true); return }
    try {
      if (tokenStore.role() === 'admin') { setAdmin(await api('/admin/moi')); setMerchant(null) }
      else {
        const me = await api('/commercant/moi')
        // activité choisie qui n'est plus accessible (résiliée, expirée) : retour au commerce principal
        const act = activityStore.get()
        if (act && act !== me.merchant_id) activityStore.set(null)
        setMerchant(me)
        setAdmin(null)
      }
    } catch { setMerchant(null); setAdmin(null) } finally { setReady(true) }
  }, [])

  useEffect(() => {
    loadMe()
    const onLogout = (e) => { setMerchant(null); setAdmin(null); if (e.detail) toast(e.detail) }
    const onRefresh = () => { if (tokenStore.get()) loadMe() }
    window.addEventListener('mp:logout', onLogout)
    window.addEventListener('mp:refresh', onRefresh)
    return () => {
      window.removeEventListener('mp:logout', onLogout)
      window.removeEventListener('mp:refresh', onRefresh)
    }
  }, [loadMe])

  const login = async (identifiant, motDePasse, role = 'merchant') => {
    const path = role === 'admin' ? '/auth/admin/connexion' : '/auth/connexion'
    const r = await api(path, { method: 'POST', body: { identifiant, mot_de_passe: motDePasse } })
    tokenStore.set(r.access_token)
    activityStore.set(null)
    await loadMe()
    return r
  }
  /** Demande d'ouverture de compte : formulaire + registre de commerce. Un code est ensuite envoyé par e-mail. */
  const register = (formData) => apiForm('/auth/inscription', formData)
  /** Confirmation de l'adresse : le compte passe ensuite à la validation de l'administrateur. */
  const verifyEmail = async (email, code) => {
    const r = await api('/auth/verifier-email', { method: 'POST', body: { email, code } })
    if (r.access_token) { tokenStore.set(r.access_token); await loadMe() }
    return r
  }
  const resendCode = (email) => api('/auth/renvoyer-code', { method: 'POST', body: { email } })
  /** Connexion Google pour un compte existant ; sinon l'erreur 409 « inscription_requise » pré-remplit le formulaire. */
  const loginWithGoogle = async (credential) => {
    const r = await api('/auth/google', { method: 'POST', body: { credential } })
    tokenStore.set(r.access_token)
    activityStore.set(null)
    await loadMe()
    return r
  }
  const logout = () => { tokenStore.clear(); activityStore.set(null); setMerchant(null); setAdmin(null) }

  return (
    <AuthContext.Provider value={{ merchant, admin, ready, login, register, verifyEmail, resendCode, loginWithGoogle, logout, reloadMerchant: loadMe }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
