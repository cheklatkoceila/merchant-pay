/* Sens d'écriture après un changement de langue.
   Chrome garde parfois l'ancien sens d'un texte resté identique quand le texte voisin change juste après un passage
   arabe → français (ou l'inverse) : « Dynamique des ventes (30 %) » s'affichait « Dynamique des ventes )30(% » une fois
   les données rechargées. Un changement de style d'un instant force le navigateur à recalculer le sens de tous les
   textes ; on le fait juste après le changement de langue, puis chaque fois que les données rechargées sont arrivées. */

let watchUntil = 0
let inflight = 0
let queued = false

export function refreshTextDirection() {
  const root = document.getElementById('root')
  if (!root) return
  root.style.wordSpacing = '0.01px'
  void root.offsetHeight
  root.style.wordSpacing = ''
  void root.offsetHeight
}

/** Après le rendu en cours (deux images plus tard : React a appliqué les données reçues). */
function soon() {
  if (queued || typeof requestAnimationFrame === 'undefined') return
  queued = true
  requestAnimationFrame(() => requestAnimationFrame(() => { queued = false; refreshTextDirection() }))
}

export function languageChanged() {
  watchUntil = Date.now() + 6000
  soon()
}

export function requestStarted() { inflight += 1 }

export function requestEnded() {
  inflight = Math.max(0, inflight - 1)
  if (inflight === 0 && Date.now() < watchUntil) soon()
}
