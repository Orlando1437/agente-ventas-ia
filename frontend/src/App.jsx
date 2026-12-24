import { lazy, Suspense, useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { Bot, CalendarCheck, ClipboardList, Filter, Gauge, LayoutDashboard, Menu, Repeat, Sparkles, Target, Timer, Users, X } from 'lucide-react'
import { api } from './api'
import { DemoBanner, ErrorBoundary } from './components'
import Dashboard from './pages/Dashboard'
import Agente from './pages/Agente'
import Leads from './pages/Leads'
import LeadDetalle from './pages/LeadDetalle'
import Seguimientos from './pages/Seguimientos'
import Oportunidades from './pages/Oportunidades'
import Reservas from './pages/Reservas'
import Reporte from './pages/Reporte'
import Ficha from './pages/Ficha'

const DataToggle = import.meta.env.DEV ? lazy(() => import('./dev/DataToggle')) : null

const MENU = [
  { to: '/', label: 'Dashboard comercial', icon: LayoutDashboard },
  { to: '/agente', label: 'Agente IA (chat)', icon: Sparkles },
  { to: '/leads', label: 'Leads y scoring', icon: Users },
  { to: '/seguimientos', label: 'Seguimientos (n8n)', icon: Repeat },
  { to: '/oportunidades', label: 'Embudo de ventas', icon: Filter },
  { to: '/reservas', label: 'Reservas', icon: CalendarCheck },
  { section: 'Reportes por objetivo' },
  { to: '/reportes/oe1', label: 'OE1 · Tiempo de respuesta', icon: Timer },
  { to: '/reportes/oe2', label: 'OE2 · Seguimiento', icon: Target },
  { to: '/reportes/oe3', label: 'OE3 · Oportunidades', icon: Gauge },
  { to: '/ficha', label: 'Ficha de registro', icon: ClipboardList },
]

function NavItems({ search }) {
  return MENU.map((m, i) => m.section
    ? <div key={i} className="nav-section">{m.section}</div>
    : (
      <NavLink key={m.to} to={{ pathname: m.to, search }} end={m.to === '/'} className="nav-link">
        <m.icon size={17} strokeWidth={1.75} aria-hidden="true" />{m.label}
      </NavLink>
    ))
}

function tituloActual(pathname) {
  const item = MENU.filter((m) => m.to && (m.to === '/' ? pathname === '/' : pathname.startsWith(m.to)))
    .sort((a, b) => b.to.length - a.to.length)[0]
  return item?.label ?? 'Agente de Ventas'
}

export default function App() {
  const [config, setConfig] = useState(null)
  const [menuAbierto, setMenuAbierto] = useState(false)
  const { pathname, search } = useLocation()
  useEffect(() => { api.get('/config').then(setConfig).catch(() => {}) }, [])
  // En desarrollo se conserva ?data= al navegar (selector de break-ui)
  const navSearch = import.meta.env.DEV ? search : ''

  // Menú móvil: se cierra al navegar o con Escape, y la página de fondo no se desplaza mientras está abierto
  useEffect(() => { setMenuAbierto(false) }, [pathname])
  useEffect(() => {
    if (!menuAbierto) return
    const cerrar = (e) => e.key === 'Escape' && setMenuAbierto(false)
    document.addEventListener('keydown', cerrar)
    document.documentElement.classList.add('sin-scroll')
    return () => {
      document.removeEventListener('keydown', cerrar)
      document.documentElement.classList.remove('sin-scroll')
    }
  }, [menuAbierto])

  return (
    <div className="layout">
      <header className="topbar">
        <button className="topbar-menu" aria-label="Abrir menú" aria-expanded={menuAbierto} aria-controls="menu-principal" onClick={() => setMenuAbierto(true)}>
          <Menu size={20} aria-hidden="true" />
        </button>
        <div className="topbar-titulo">{tituloActual(pathname)}</div>
        <span className={`dot ${config?.ia_activa ? 'on' : ''}`} title={`Motor: ${config?.ia_activa ? config.modelo_ia : 'Reglas + catálogo'}`} />
      </header>
      {menuAbierto && <div className="scrim" onClick={() => setMenuAbierto(false)} aria-hidden="true" />}

      <aside id="menu-principal" className={`sidebar ${menuAbierto ? 'abierto' : ''}`}>
        <button className="sidebar-cerrar" aria-label="Cerrar menú" onClick={() => setMenuAbierto(false)}><X size={20} aria-hidden="true" /></button>
        <div className="brand">
          <div className="brand-logo"><Bot size={20} aria-hidden="true" /></div>
          <div>
            <div className="brand-name">Agente de Ventas</div>
            <div className="brand-sub">{config?.empresa ?? 'MYPE'}</div>
          </div>
        </div>
        <nav className="nav" aria-label="Principal"><NavItems search={navSearch} /></nav>
        <div className="sidebar-foot">
          <span className="status"><span className={`dot ${config?.ia_activa ? 'on' : ''}`} />Motor: {config?.ia_activa ? config.modelo_ia : 'Reglas + catálogo'}</span>
          <span>Periodo actual: {config?.periodo_actual === 'PRE' ? 'Preprueba' : 'Posprueba'}</span>
        </div>
      </aside>

      <main className="content">
        {config?.datos_demo && <DemoBanner />}
        <ErrorBoundary key={pathname}>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/agente" element={<Agente config={config} />} />
          <Route path="/leads" element={<Leads />} />
          <Route path="/leads/:id" element={<LeadDetalle />} />
          <Route path="/seguimientos" element={<Seguimientos />} />
          <Route path="/oportunidades" element={<Oportunidades />} />
          <Route path="/reservas" element={<Reservas />} />
          <Route path="/reportes/:oe" element={<Reporte />} />
          <Route path="/ficha" element={<Ficha />} />
        </Routes>
        </ErrorBoundary>
      </main>

      {DataToggle && <Suspense fallback={null}><DataToggle /></Suspense>}
    </div>
  )
}
