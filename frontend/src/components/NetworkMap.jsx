import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useLang } from '../i18n'
import { useTheme } from '../theme'
import { da, num, pct } from '../format'

const TILES = {
  light: 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
  dark: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
}
const ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))

/** Carte du réseau : une bulle par wilaya, surface proportionnelle aux encaissements, rouge si les refus sont élevés. */
export default function NetworkMap({ points, height = 360 }) {
  const { t, lang } = useLang()
  const { theme, palette } = useTheme()
  const el = useRef(null)
  const map = useRef(null)
  const tiles = useRef(null)
  const layer = useRef(null)

  useEffect(() => {
    map.current = L.map(el.current, { scrollWheelZoom: false, zoomSnap: 0.25, attributionControl: true }).setView([34.5, 3.0], 5)
    return () => { map.current?.remove(); map.current = null }
  }, [])

  useEffect(() => {
    tiles.current?.remove()
    tiles.current = L.tileLayer(TILES[theme] || TILES.light, { attribution: ATTRIBUTION, subdomains: 'abcd', maxZoom: 12 }).addTo(map.current)
  }, [theme])

  useEffect(() => {
    layer.current?.remove()
    const group = L.featureGroup()
    const max = Math.max(...points.map((p) => p.encaisse), 1)
    const brand = palette.series.current
    const critical = palette.status.critical
    ;[...points].sort((a, b) => b.encaisse - a.encaisse).forEach((p) => {
      const high = p.nb_transactions >= 20 && p.taux_rejet >= 0.12
      const marker = L.circleMarker([p.lat, p.lng], {
        radius: 7 + 23 * Math.sqrt(p.encaisse / max), color: theme === 'dark' ? '#0a1310' : '#ffffff', weight: 2,
        fillColor: high ? critical : brand, fillOpacity: 0.78,
      })
      marker.bindTooltip(
        `<div dir="${lang === 'ar' ? 'rtl' : 'ltr'}" class="map-tip"><strong>${esc(p.wilaya)}</strong>`
        + `<span>${esc(t('map.merchants', { n: num(p.commercants) }))}</span>`
        + `<span>${esc(t('map.collected', { v: da(p.encaisse) }))}</span>`
        + `<span>${esc(t('map.rejects', { v: pct(p.taux_rejet, 1) }))}</span>`
        + (p.a_surveiller ? `<span class="warn">${esc(t('map.watch', { n: num(p.a_surveiller) }))}</span>` : '')
        + '</div>', { direction: 'top', offset: [0, -4], opacity: 1 })
      marker.addTo(group)
    })
    group.addTo(map.current)
    layer.current = group
    if (points.length) map.current.fitBounds(group.getBounds().pad(0.3), { maxZoom: 7 })
  }, [points, theme, lang, palette, t])

  return <div className="network-map" ref={el} style={{ height }} role="region" aria-label={t('map.aria', { n: points.length })} />
}
