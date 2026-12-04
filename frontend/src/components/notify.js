/* Notifications du système (téléphone ou ordinateur) : via le service worker quand il est disponible
   (obligatoire sur Android), sinon directement avec l'API Notification. */

let registration = null

export function registerServiceWorker() {
  if (!('serviceWorker' in navigator) || !window.isSecureContext) return
  navigator.serviceWorker.register('/sw.js').then((r) => { registration = r }).catch(() => { /* service worker indisponible */ })
}

export const systemNotifications = {
  permission() {
    if (!('Notification' in window)) return 'unsupported'
    return Notification.permission // default | granted | denied
  },
  async request() {
    if (!('Notification' in window)) return 'unsupported'
    try { return await Notification.requestPermission() } catch { return Notification.permission }
  },
  show(title, body, url = '/alertes', tag) {
    if (this.permission() !== 'granted') return false
    const options = { body, tag, icon: '/favicon.svg', badge: '/favicon.svg', data: { url }, lang: document.documentElement.lang }
    try {
      if (registration?.showNotification) { registration.showNotification(title, options); return true }
      const n = new Notification(title, options)
      n.onclick = () => { window.focus(); window.location.assign(url); n.close() }
      return true
    } catch { return false }
  },
}
