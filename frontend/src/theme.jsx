import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { Ban, CircleCheck, CircleX, RotateCcw } from 'lucide-react'

/* Deux thèmes : clair et sombre. Les couleurs des graphiques viennent de la palette validée
   (validate_palette.js) : une couleur fixe par canal, jamais par rang. */

const CHANNEL_KEYS = ['TPE / POS Terminal', 'E-commerce (CIB / Edahabia)', 'Mobile App', 'Contactless / NFC', 'Bank Transfer / Virement']
const CHANNEL_COLORS = {
  light: ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4'],
  dark: ['#3987e5', '#d95926', '#199e70', '#c98500', '#d55181'],
}
const STATUS_BASE = {
  Accepted: { color: '#0ca30c', icon: CircleCheck },
  Declined: { color: '#d03b3b', icon: CircleX },
  Refunded: { color: '#ec835a', icon: RotateCcw },
  Cancelled: { color: '#898781', icon: Ban },
}
const STATUS_INK = {
  light: { Accepted: '#006300', Declined: '#b42323', Refunded: '#a8461d', Cancelled: '#55534f' },
  dark: { Accepted: '#4cd24c', Declined: '#ff8a8a', Refunded: '#f3a27f', Cancelled: '#b9b7b0' },
}

export const PALETTES = {
  light: {
    series: { current: '#0f7b5f', previous: '#879590' },
    chart: { grid: '#e3ebe7', axis: '#cdd9d3', tick: '#64736c', surface: '#ffffff', ink2: '#4a5a53', cursor: 'rgba(15,123,95,0.07)' },
    // rampe émeraude, du plus clair au plus foncé (monotone, vérifiée)
    sequential: ['#daf6e8', '#c6e7d6', '#b1d7c4', '#9dc8b2', '#88b9a1', '#74aa90', '#609b7f', '#4b8c6f', '#357e5f', '#1a6f4f', '#006140', '#005431', '#004623'],
    empty: '#eef3f0',
    gold: '#e0a100',
    status: { critical: '#d03b3b', good: '#0ca30c' },
  },
  dark: {
    series: { current: '#2bb389', previous: '#6e807a' },
    chart: { grid: '#1f3029', axis: '#2c4239', tick: '#8fa39b', surface: '#111d19', ink2: '#b5c7bf', cursor: 'rgba(255,255,255,0.05)' },
    // en sombre, les faibles valeurs restent proches de la surface et les fortes s'éclaircissent
    sequential: ['#123626', '#1a4331', '#22503c', '#2b5e48', '#336d53', '#3c7b5f', '#468a6c', '#4f9978', '#59a985', '#62b992', '#6cc99f', '#76d9ad', '#80eaba'],
    empty: '#16241f',
    gold: '#f5b83d',
    status: { critical: '#f06464', good: '#3cc76a' },
  },
}

export function channelColor(theme, key) {
  const i = CHANNEL_KEYS.indexOf(key)
  return i >= 0 ? CHANNEL_COLORS[theme][i] : '#898781'
}

export function statusStyle(theme, key) {
  const base = STATUS_BASE[key]
  return base ? { ...base, ink: STATUS_INK[theme][key] } : null
}

function initialTheme() {
  try {
    const v = localStorage.getItem('mp_theme')
    if (v === 'light' || v === 'dark') return v
  } catch { /* stockage indisponible */ }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

const ThemeContext = createContext({ theme: 'light', toggle: () => {}, palette: PALETTES.light })

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(initialTheme)
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#0a1310' : '#0b3d2e')
    try { localStorage.setItem('mp_theme', theme) } catch { /* stockage indisponible */ }
  }, [theme])
  const value = useMemo(() => ({
    theme, setTheme, toggle: () => setTheme((t) => (t === 'dark' ? 'light' : 'dark')), palette: PALETTES[theme],
    channel: (key) => channelColor(theme, key), status: (key) => statusStyle(theme, key),
  }), [theme])
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export const useTheme = () => useContext(ThemeContext)
