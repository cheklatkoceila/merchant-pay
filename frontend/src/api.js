import { useEffect, useState } from 'react'
import { getLang, useLang } from './i18n'
import { requestEnded, requestStarted } from './textDirection'

const BASE = import.meta.env.VITE_API_URL || '/api'
const KEY = 'mp_token'

export const tokenStore = {
  get() { try { return localStorage.getItem(KEY) } catch { return null } },
  set(t) { try { localStorage.setItem(KEY, t) } catch { /* stockage indisponible */ } },
  clear() { try { localStorage.removeItem(KEY) } catch { /* stockage indisponible */ } },
  /** Rôle signé dans le jeton (« merchant » ou « admin ») ; la vérification réelle reste faite par le serveur. */
  role() {
    const t = this.get()
    if (!t) return null
    try {
      const payload = JSON.parse(atob(t.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
      return payload.role || 'merchant'
    } catch { return null }
  },
}

/** Activité affichée (commerce principal ou autre activité du même compte), envoyée dans l'en-tête X-Activite. */
const ACT = 'mp_activite'
export const activityStore = {
  get() { try { return localStorage.getItem(ACT) } catch { return null } },
  set(id) { try { if (id) localStorage.setItem(ACT, id); else localStorage.removeItem(ACT) } catch { /* stockage indisponible */ } },
}

/** Changer d'activité : toutes les pages se rechargent pour la nouvelle activité. */
export function switchActivity(id) {
  activityStore.set(id)
  window.dispatchEvent(new Event('mp:refresh'))
}

function authHeaders() {
  const headers = { 'X-Lang': getLang() }
  const token = tokenStore.get()
  if (token) {
    headers.Authorization = `Bearer ${token}`
    const act = activityStore.get()
    if (act && tokenStore.role() !== 'admin') headers['X-Activite'] = act
  }
  return headers
}

export class ApiError extends Error {
  constructor(status, message, detail) {
    super(message)
    this.status = status
    this.detail = detail
    this.code = detail && typeof detail === 'object' ? detail.code : undefined
  }
}

function buildUrl(path, params) {
  const url = new URL(BASE + path, window.location.origin)
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, v)
  })
  return url
}

async function send(path, { method = 'GET', body, params, form } = {}) {
  const headers = authHeaders()
  if (!form) headers['Content-Type'] = 'application/json'
  const token = tokenStore.get()
  requestStarted()
  let res
  try {
    res = await fetch(buildUrl(path, params), { method, headers, body: form || (body ? JSON.stringify(body) : undefined) })
  } finally {
    requestEnded()
  }
  if (!res.ok) {
    let message = `Erreur ${res.status}`
    let detail
    try {
      const j = await res.json()
      detail = j.detail
      message = typeof detail === 'string' ? detail : detail?.message || detail?.[0]?.msg || message
    } catch { /* réponse non JSON */ }
    const error = new ApiError(res.status, message, detail)
    // Session expirée, ou compte suspendu pendant la session : retour à la connexion avec le motif
    if (token && (res.status === 401 || (res.status === 403 && String(error.code || '').startsWith('compte_')))) {
      tokenStore.clear()
      activityStore.set(null)
      window.dispatchEvent(new CustomEvent('mp:logout', { detail: res.status === 403 ? message : null }))
    }
    throw error
  }
  return res
}

export async function api(path, options = {}) {
  return (await send(path, options)).json()
}

/** Envoi d'un formulaire avec fichier (inscription avec le registre de commerce). */
export async function apiForm(path, formData, method = 'POST') {
  return (await send(path, { method, form: formData })).json()
}

/** Fichier protégé (registre de commerce) : récupéré avec le jeton puis affiché depuis la mémoire du navigateur. */
export async function fetchBlob(path) {
  const res = await send(path)
  return { blob: await res.blob(), type: res.headers.get('content-type') || '' }
}

export async function download(path, params, filename) {
  const res = await fetch(buildUrl(path, params), { headers: authHeaders() })
  if (!res.ok) throw new ApiError(res.status, 'Export impossible')
  const blob = await res.blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}

/** Données d'un endpoint ; se recharge quand les paramètres ou la langue changent, ou après une action de démo. */
export function useApi(path, params) {
  const { lang } = useLang()
  const key = path ? `${lang}|${path}${JSON.stringify(params || {})}` : null
  const [state, setState] = useState({ data: null, error: null, loading: Boolean(path) })
  const [tick, setTick] = useState(0)

  useEffect(() => {
    const bump = () => setTick((t) => t + 1)
    window.addEventListener('mp:refresh', bump)
    return () => window.removeEventListener('mp:refresh', bump)
  }, [])

  useEffect(() => {
    if (!key) return undefined
    let alive = true
    setState((s) => ({ ...s, loading: true }))
    api(path, { params })
      .then((data) => alive && setState({ data, error: null, loading: false }))
      .catch((error) => alive && setState((s) => ({ ...s, error, loading: false })))
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, tick])

  return { ...state, reload: () => setTick((t) => t + 1) }
}

export const refreshAll = () => window.dispatchEvent(new Event('mp:refresh'))
export const toast = (message, tone = 'info') => window.dispatchEvent(new CustomEvent('mp:toast', { detail: { message, tone } }))
