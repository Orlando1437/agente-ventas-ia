import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmt, useApi } from '../api'
import { Card, EmptyState, ErrorState, Kpi, Loading, PageHeader } from '../components'

const ESTADOS = ['Pendiente de pago', 'Pagada', 'Recogida', 'Cancelada']
const CLASE = { 'Pendiente de pago': 'warm', Pagada: 'neutral', Recogida: 'good', Cancelada: 'bad' }

function hoyIso() {
  const h = new Date()
  return `${h.getFullYear()}-${String(h.getMonth() + 1).padStart(2, '0')}-${String(h.getDate()).padStart(2, '0')}`
}

export default function Reservas() {
  const { data, error, loading, reload } = useApi('/reservas', { mantener: true })
  const [cambiando, setCambiando] = useState(null)
  const [fallo, setFallo] = useState(null)

  async function cambiar(r, estado) {
    setCambiando(r.id)
    setFallo(null)
    try {
      await api.patch(`/reservas/${r.id}`, { estado })
      reload()
    } catch {
      setFallo(`No se pudo cambiar la reserva N.° ${r.id} a «${estado}». Intenta de nuevo.`)
    } finally {
      setCambiando(null)
    }
  }

  const header = <PageHeader title="Reservas" subtitle="El cliente separa con un adelanto y elige el día de recojo en tienda; el agente la registra desde el chat" />
  if (error) return <>{header}<ErrorState error={error} onRetry={reload} /></>
  if (loading && !data) return <>{header}<Loading bloques={[96, 320]} /></>

  const hoy = hoyIso()
  const activas = data.filter((r) => r.estado === 'Pendiente de pago' || r.estado === 'Pagada')
  const deHoy = activas.filter((r) => r.fecha_recojo === hoy)
  const adelantos = data.filter((r) => r.estado === 'Pagada' || r.estado === 'Recogida').reduce((s, r) => s + r.adelanto, 0)

  return (
    <>
      {header}
      {fallo && <p className="badge bad" role="alert" style={{ marginBottom: 12 }}>{fallo}</p>}
      <div className="kpi-grid">
        <Kpi label="Reservas activas" value={fmt.entero(activas.length)} hint={`${fmt.plural(activas.filter((r) => r.estado === 'Pendiente de pago').length, 'pendiente', 'pendientes')} de pago`} />
        <Kpi accent label="Para recoger hoy" value={fmt.entero(deHoy.length)} />
        <Kpi label="Adelantos cobrados" value={fmt.soles(adelantos)} />
      </div>
      <Card title="Reservas por día de recojo">
        {data.length === 0 ? (
          <EmptyState titulo="Aún no hay reservas">Se registran cuando un cliente pide separar un producto en el chat e indica el día de recojo.</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="table small stack">
              <thead><tr><th>Recojo</th><th>N.°</th><th>Lead</th><th>Cliente</th><th>Productos</th><th className="num">Adelanto</th><th className="num">Saldo</th><th>Estado</th></tr></thead>
              <tbody>{data.map((r) => (
                <tr key={r.id}>
                  <td className="nowrap tabular stack-titulo"><b>{fmt.dia(r.fecha_recojo)}</b>{r.fecha_recojo === hoy && <span className="badge good" style={{ marginLeft: 6 }}>Hoy</span>}</td>
                  <td className="tabular stack-fin">N.° {r.id}</td>
                  <td className="nowrap" data-label="Lead"><Link to={`/leads/${r.lead_id}`}>{r.lead}</Link></td>
                  <td className="nowrap" dir="auto" data-label="Cliente">{fmt.nombre(r.nombre)}</td>
                  <td className="wrap-text stack-ancho" data-label="Productos"><span className="clamp-2" title={r.titulo}>{r.titulo}</span></td>
                  <td className="num" data-label="Adelanto">{fmt.soles(r.adelanto)}</td>
                  <td className="num" data-label="Saldo al recoger">{fmt.soles(r.saldo)}</td>
                  <td className="stack-ancho">
                    <select aria-label={`Estado de la reserva ${r.id}`} className={`badge ${CLASE[r.estado] ?? 'neutral'}`} value={r.estado}
                      disabled={cambiando === r.id} onChange={(e) => cambiar(r, e.target.value)}>
                      {ESTADOS.map((e) => <option key={e}>{e}</option>)}
                    </select>
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
        <p className="muted small" style={{ marginTop: 10 }}>Al marcar «Recogida», la oportunidad pasa a Ganada en el embudo de ventas.</p>
      </Card>
    </>
  )
}
