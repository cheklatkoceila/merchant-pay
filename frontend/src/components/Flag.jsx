import { useId } from 'react'

/** Drapeaux des langues proposées, dessinés en SVG (les émojis drapeaux ne s'affichent pas sous Windows).
 *  dz : Algérie (العربية), fr : France (Français), gb : Royaume-Uni (English). Format 3:2, purement décoratif :
 *  le nom de la langue est toujours écrit à côté. */
export default function Flag({ code, className = 'flag' }) {
  const uid = useId().replace(/:/g, '')
  if (code === 'dz') {
    return (
      <svg className={className} viewBox="0 0 900 600" aria-hidden="true" focusable="false">
        <path fill="#fff" d="M0 0h900v600H0z" />
        <path fill="#006233" d="M0 0h450v600H0z" />
        <path fill="#d21034" d="M579.904 225a150 150 0 1 0 0 150 120 120 0 1 1 0-150m1.854 75-135.6 44.062 83.8-115.344v142.564l-83.8-115.344z" />
      </svg>
    )
  }
  if (code === 'fr') {
    return (
      <svg className={className} viewBox="0 0 3 2" aria-hidden="true" focusable="false">
        <path fill="#ed2939" d="M0 0h3v2H0z" />
        <path fill="#fff" d="M0 0h2v2H0z" />
        <path fill="#002395" d="M0 0h1v2H0z" />
      </svg>
    )
  }
  // Royaume-Uni : drapeau 2:1 recadré au centre en 3:2, comme les autres
  return (
    <svg className={className} viewBox="0 0 60 30" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
      <clipPath id={`s${uid}`}><path d="M0 0v30h60V0z" /></clipPath>
      <clipPath id={`t${uid}`}><path d="M30 15h30v15zv15H0zH0V0zV0h30z" /></clipPath>
      <g clipPath={`url(#s${uid})`}>
        <path d="M0 0v30h60V0z" fill="#012169" />
        <path d="M0 0l60 30m0-30L0 30" stroke="#fff" strokeWidth="6" />
        <path d="M0 0l60 30m0-30L0 30" clipPath={`url(#t${uid})`} stroke="#c8102e" strokeWidth="4" />
        <path d="M30 0v30M0 15h60" stroke="#fff" strokeWidth="10" />
        <path d="M30 0v30M0 15h60" stroke="#c8102e" strokeWidth="6" />
      </g>
    </svg>
  )
}
