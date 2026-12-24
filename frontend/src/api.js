import { useCallback, useEffect, useState } from 'react'

async function request(path, options = {}) {
  // Datos extremos de break-ui: solo en desarrollo; en producción esta rama se elimina del bundle
  if (import.meta.env.DEV && (!options.method || options.method === 'GET')) {
    const { fixtureFor } = await import('./dev/fixtures')
    const fixture = fixtureFor(path)
    if (fixture !== undefined) return structuredClone(fixture)
  }
  const res = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) throw new Error((await res.text()) || res.statusText)
  return res.json()
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: 'POST', body: JSON.stringify(body ?? {}) }),
  patch: (path, body) => request(path, { method: 'PATCH', body: JSON.stringify(body) }),
}

export const N8N_URL = 'http://localhost:5678'

/**
 * Envía un mensaje al agente pasando por el webhook de n8n (mismo camino que WhatsApp).
 * Si n8n no responde, llama directo a la API para que la atención no se interrumpa.
 */
export async function chatAgente(body) {
  try {
    const res = await fetch('/n8n/webhook/mensaje-entrante', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (!res.ok) throw new Error(`n8n respondió ${res.status}`)
    return { ...(await res.json()), via: 'n8n' }
  } catch {
    return { ...(await api.post('/agente/chat', body)), via: 'api' }
  }
}

/**
 * Carga un recurso con estados de carga y error; `reload` vuelve a pedirlo.
 *
 * Los datos quedan asociados a la ruta que los pidió: al cambiar de ruta (p. ej. de /reportes/oe1 a
 * /reportes/oe3) nunca se entregan los datos de la ruta anterior, que pueden tener otra forma.
 * Con `mantener: true` se conservan mientras carga la nueva ruta, útil cuando solo cambian filtros
 * de un mismo recurso (la tabla no parpadea al escribir en el buscador).
 */
export function useApi(path, { mantener = false } = {}) {
  const [state, setState] = useState({ path: null, data: null, error: null, loading: true })
  const reload = useCallback(() => {
    let vigente = true
    setState((s) => ({ ...s, loading: true, error: null }))
    api.get(path)
      .then((data) => vigente && setState({ path, data, error: null, loading: false }))
      .catch((error) => vigente && setState({ path, data: null, error, loading: false }))
    return () => { vigente = false } // descarta respuestas de una ruta anterior que lleguen tarde
  }, [path])
  useEffect(reload, [reload])
  const actual = state.path === path
  return {
    data: actual || mantener ? state.data : null,
    error: actual ? state.error : null,
    loading: !actual || state.loading,
    reload,
  }
}

const LOCALE = 'es-PE'
const nf = (d) => new Intl.NumberFormat(LOCALE, { minimumFractionDigits: d, maximumFractionDigits: d })
const reglasPlural = new Intl.PluralRules(LOCALE)

export const fmt = {
  num: (v, d = 2) => (v === null || v === undefined || Number.isNaN(v) ? '—' : nf(d).format(v)),
  entero: (v) => (v === null || v === undefined ? '—' : nf(0).format(v)),
  soles: (v) => (v === null || v === undefined ? '—' : `S/ ${nf(2).format(v)}`),
  pct: (v) => (v === null || v === undefined ? '—' : `${v > 0 ? '+' : ''}${nf(1).format(v)} %`),
  fecha: (iso) => (iso ? new Date(iso).toLocaleString(LOCALE, { dateStyle: 'short', timeStyle: 'short' }) : '—'),
  /** Solo día ("2026-11-03" → "mar. 3 nov."); se arma en hora local para que no se corra un día por UTC */
  dia: (iso) => {
    if (!iso) return '—'
    const [a, m, d] = iso.split('-').map(Number)
    return new Date(a, m - 1, d).toLocaleDateString(LOCALE, { weekday: 'short', day: 'numeric', month: 'short' })
  },
  minutos: (v) => {
    if (v === null || v === undefined) return 'Sin respuesta'
    if (v < 1 / 60) return '< 1 s'
    if (v < 1) return `${Math.round(v * 60)} s`
    if (v < 60) return `${nf(1).format(v)} min`
    const h = Math.floor(v / 60)
    if (h >= 24) return `${Math.floor(h / 24)} d ${h % 24} h`
    return `${h} h ${Math.round(v % 60)} min`
  },
  /** plural(3, 'lead', 'leads') → "3 leads" */
  plural: (n, uno, varios) => `${nf(0).format(n)} ${reglasPlural.select(n) === 'one' ? uno : varios}`,
  nombre: (n) => (n && n.trim() ? n.trim() : 'Sin nombre'),
}

export const MESES = { '01': 'Ene', '02': 'Feb', '03': 'Mar', '04': 'Abr', '05': 'May', '06': 'Jun', '07': 'Jul', '08': 'Ago', '09': 'Set', '10': 'Oct', '11': 'Nov', '12': 'Dic' }

export function mensualARows(mensual) {
  const rows = {}
  for (const m of mensual) {
    const [anio, mes] = m.mes.split('-')
    rows[m.mes] = rows[m.mes] || { mes: `${MESES[mes]} ${anio.slice(2)}` }
    rows[m.mes][m.periodo] = m.valor
  }
  return Object.keys(rows).sort().map((k) => rows[k])
}
