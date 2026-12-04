import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from './auth'
import Layout, { Toaster } from './components/Layout'
import { Loading } from './components/ui'
import Alertes from './pages/Alertes'
import Dashboard from './pages/Dashboard'
import Demande from './pages/Demande'
import Encaissements from './pages/Encaissements'
import Indicateurs from './pages/Indicateurs'
import Landing from './pages/Landing'
import AdminLogin from './pages/AdminLogin'
import Login from './pages/Login'
import MotDePasseOublie from './pages/MotDePasseOublie'
import Profil from './pages/Profil'
import Rapport from './pages/Rapport'
import Register from './pages/Register'
import Simulateur from './pages/Simulateur'
import Transactions from './pages/Transactions'
import Verification from './pages/Verification'

// Espace administrateur (avec la carte) et relevé imprimable : chargés seulement quand on les ouvre
const AdminLayout = lazy(() => import('./components/AdminLayout'))
const AdminOverview = lazy(() => import('./pages/admin/AdminOverview'))
const AdminRequests = lazy(() => import('./pages/admin/AdminRequests'))
const AdminMerchants = lazy(() => import('./pages/admin/AdminMerchants'))
const AdminMessages = lazy(() => import('./pages/admin/AdminMessages'))
const AdminJournal = lazy(() => import('./pages/admin/AdminJournal'))
const Impression = lazy(() => import('./pages/Impression'))
const Credit = lazy(() => import('./pages/Credit'))
const CreditPrint = lazy(() => import('./pages/CreditPrint'))
const AdminCredit = lazy(() => import('./pages/admin/AdminCredit'))
const VueGlobale = lazy(() => import('./pages/VueGlobale'))

/** Espace commerçant. Sur « / », un visiteur voit la page d'accueil ; un administrateur est envoyé vers son espace. */
function Gate() {
  const { merchant, admin, ready } = useAuth()
  const location = useLocation()
  if (!ready) return <div className="page"><Loading /></div>
  if (admin) return <Navigate to="/admin" replace />
  if (!merchant) {
    return location.pathname === '/' ? <Landing /> : <Navigate to="/connexion" replace state={{ from: location }} />
  }
  return <Layout />
}

export default function App() {
  return (
    <>
      <Suspense fallback={<div className="page"><Loading /></div>}>
      <Routes>
        <Route path="/connexion" element={<Login />} />
        <Route path="/admin/connexion" element={<AdminLogin />} />
        <Route path="/inscription" element={<Register />} />
        <Route path="/verification" element={<Verification />} />
        <Route path="/demande" element={<Demande />} />
        <Route path="/mot-de-passe-oublie" element={<MotDePasseOublie />} />
        <Route path="/impression/transactions" element={<Impression />} />
        <Route path="/impression/credit" element={<CreditPrint />} />
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<AdminOverview />} />
          <Route path="demandes" element={<AdminRequests />} />
          <Route path="commercants" element={<AdminMerchants />} />
          <Route path="messages" element={<AdminMessages />} />
          <Route path="credit" element={<AdminCredit />} />
          <Route path="journal" element={<AdminJournal />} />
        </Route>
        <Route element={<Gate />}>
          <Route index element={<Dashboard />} />
          <Route path="indicateurs" element={<Indicateurs />} />
          <Route path="transactions" element={<Transactions />} />
          <Route path="encaissements" element={<Encaissements />} />
          <Route path="alertes" element={<Alertes />} />
          <Route path="simulateur" element={<Simulateur />} />
          <Route path="credit" element={<Credit />} />
          <Route path="rapport" element={<Rapport />} />
          <Route path="profil" element={<Profil />} />
          <Route path="activites" element={<VueGlobale />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
      <Toaster />
    </>
  )
}
