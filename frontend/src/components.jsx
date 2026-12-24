import { Component } from 'react'
import { AlertTriangle, ArrowDownRight, ArrowUpRight, CircleAlert, Inbox, RotateCw } from 'lucide-react'
import { fmt } from './api'

export const COLOR = { PRE: '#94a3b8', POST: '#2563eb' }
export const NOMBRE = { PRE: 'Preprueba', POST: 'Posprueba' }

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {children && <div className="actions">{children}</div>}
    </div>
  )
}

export function Kpi({ label, value, hint, accent }) {
  return (
    <div className={`kpi ${accent ? 'accent' : ''}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {hint && <div className="kpi-hint">{hint}</div>}
    </div>
  )
}

export function Variacion({ valor, mejor }) {
  if (valor === null || valor === undefined) return <span className="muted">—</span>
  const bueno = mejor === 'menor' ? valor < 0 : valor > 0
  const Icono = valor < 0 ? ArrowDownRight : ArrowUpRight
  return (
    <span className={`badge ${bueno ? 'good' : 'bad'}`}>
      <Icono size={13} aria-hidden="true" />
      {fmt.pct(valor)}
      <span className="visually-hidden">{bueno ? '(mejora)' : '(empeora)'}</span>
    </span>
  )
}

export function Card({ title, children, className = '' }) {
  return (
    <section className={`card ${className}`}>
      {title && <h3>{title}</h3>}
      {children}
    </section>
  )
}

export function ClasifBadge({ c }) {
  if (!c) return <span className="muted">—</span>
  const cls = { Caliente: 'hot', Tibio: 'warm', 'Frío': 'cold' }[c] ?? 'neutral'
  return <span className={`badge ${cls}`}>{c}</span>
}

export function EtapaBadge({ e }) {
  if (!e) return <span className="muted">—</span>
  const cls = e === 'Ganada' ? 'good' : e === 'Perdida' ? 'bad' : 'neutral'
  return <span className={`badge ${cls}`}>{e}</span>
}

export function Loading({ bloques = [96, 260, 260] }) {
  return (
    <div aria-busy="true" aria-label="Cargando">
      {bloques.map((h, i) => <div key={i} className="skeleton" style={{ height: h, marginBottom: 18 }} />)}
    </div>
  )
}

export function ErrorState({ error, onRetry }) {
  return (
    <div className="card state error" role="alert">
      <CircleAlert size={28} aria-hidden="true" />
      <b>No se pudo cargar la información</b>
      <span>Verifica que el backend esté activo en el puerto 8010. {error?.message ? `Detalle: ${error.message.slice(0, 160)}` : ''}</span>
      {onRetry && <button className="btn ghost" onClick={onRetry}><RotateCw size={14} aria-hidden="true" />Reintentar</button>}
    </div>
  )
}

export function EmptyState({ titulo, children }) {
  return (
    <div className="state">
      <Inbox size={28} aria-hidden="true" />
      <b>{titulo}</b>
      {children && <span>{children}</span>}
    </div>
  )
}

/** Si una página falla al dibujarse, muestra el error en esa página en lugar de dejar en blanco toda la app. */
export class ErrorBoundary extends Component {
  state = { error: null }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div className="card state error" role="alert">
        <CircleAlert size={28} aria-hidden="true" />
        <b>Esta página tuvo un error al mostrarse</b>
        <span>{String(this.state.error.message ?? this.state.error).slice(0, 200)}</span>
        <button className="btn ghost" onClick={() => this.setState({ error: null })}><RotateCw size={14} aria-hidden="true" />Reintentar</button>
      </div>
    )
  }
}

const RESUMEN = '🧾 Resumen de tu'
const FILA_MONTO = /^(.*?):\s*(S\/\s?[\d.,]+|sin costo|por confirmar)$/

/** Resumen del pedido que agrega el sistema al cerrar: se dibuja como cuadro con precios alineados. */
function Resumen({ bloque }) {
  const [titulo, ...lineas] = bloque.split('\n')
  return (
    <div className="resumen" role="group" aria-label={titulo.replace('🧾 ', '')}>
      <div className="resumen-titulo">{titulo}</div>
      {lineas.map((l, i) => {
        const m = l.match(FILA_MONTO)
        const clase = /^TOTAL/.test(l) ? 'total' : /^(Subtotal|Adelanto)/.test(l) ? 'corte' : ''
        return m
          ? <div key={i} className={`resumen-fila ${clase}`}><span>{m[1]}</span><span className="tabular">{m[2]}</span></div>
          : <div key={i} className="resumen-fila"><span>{l}</span></div>
      })}
    </div>
  )
}

/** Texto de un mensaje del chat; los bloques de resumen del pedido se muestran como cuadro. */
export function TextoMensaje({ texto }) {
  if (!texto?.includes(RESUMEN)) return <div>{texto}</div>
  return (
    <div>
      {texto.split(/\n{2,}/).map((p, i) => (p.startsWith(RESUMEN) ? <Resumen key={i} bloque={p} /> : <p key={i} className="msg-parrafo">{p}</p>))}
    </div>
  )
}

export function DemoBanner() {
  return (
    <div className="demo-banner" role="note">
      <AlertTriangle size={16} aria-hidden="true" />
      <span className="banner-largo">DATOS DE PRUEBA · MYPE demostrativa. Estos valores validan el funcionamiento del sistema y no son resultados reales de la investigación.</span>
      <span className="banner-corto">DATOS DE PRUEBA · No son resultados reales de la investigación.</span>
    </div>
  )
}
