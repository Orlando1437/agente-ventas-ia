import { Link, useLocation, useParams } from 'react-router-dom'
import { ArrowLeft, MessageSquare } from 'lucide-react'
import { fmt, useApi } from '../api'
import { Card, ClasifBadge, EmptyState, ErrorState, EtapaBadge, Loading, PageHeader, TextoMensaje } from '../components'

export default function LeadDetalle() {
  const { id } = useParams()
  const { search } = useLocation()
  const { data: d, error, loading, reload } = useApi(`/leads/${id}`)
  const volver = (
    <Link className="back" to={{ pathname: '/leads', search: import.meta.env.DEV ? search : '' }}>
      <ArrowLeft size={14} aria-hidden="true" />Volver a leads
    </Link>
  )
  if (loading) return <>{volver}<Loading bloques={[60, 420]} /></>
  if (error) return <>{volver}<ErrorState error={error} onRetry={reload} /></>

  const datos = [d.canal, d.telefono, d.atendido_por].filter(Boolean).join(' · ')
  return (
    <>
      {volver}
      <PageHeader title={<span dir="auto">{d.codigo} · {fmt.nombre(d.nombre)}</span>} subtitle={datos || null}>
        {d.interacciones.length > 0 && (
          <Link className="btn ghost" to={`/agente?lead=${d.id}`}><MessageSquare size={14} aria-hidden="true" />Abrir en el chat</Link>
        )}
      </PageHeader>
      <div className="grid-2">
        <Card title="Conversación">
          {d.interacciones.length === 0 ? <EmptyState titulo="Sin mensajes registrados" /> : (
            <div className="chat-body mini">
              {d.interacciones.map((i, k) => (
                <div key={k} className={`bubble ${i.emisor === 'cliente' ? 'cliente' : 'agente'}`} dir="auto">
                  <TextoMensaje texto={i.mensaje} />
                  <div className="bubble-meta">{fmt.fecha(i.fecha)} · {i.emisor}{i.intencion ? ` · ${i.intencion}` : ''}</div>
                </div>
              ))}
            </div>
          )}
        </Card>
        <div>
          <Card title="Indicadores del lead">
            <dl className="dl">
              <dt>Tiempo de respuesta</dt><dd className="tabular">{fmt.minutos(d.tiempo_respuesta_min)}</dd>
              <dt>Score</dt><dd className="tabular">{d.score ?? '—'}</dd>
              <dt>Clasificación</dt><dd><ClasifBadge c={d.clasificacion} /></dd>
              <dt>Seguimientos</dt><dd>{fmt.plural(d.seguimientos, 'realizado', 'realizados')}</dd>
            </dl>
          </Card>
          <Card title="Seguimientos">
            {d.seguimientos_detalle.length === 0 ? <EmptyState titulo="Sin seguimientos">El agente programa uno automáticamente al responder.</EmptyState> : (
              <div className="table-wrap" style={{ maxHeight: 260 }}>
                <table className="table small">
                  <thead><tr><th>Fecha</th><th>Tipo</th><th>Origen</th><th>Estado</th></tr></thead>
                  <tbody>{d.seguimientos_detalle.map((s) => (
                    <tr key={s.id}><td className="nowrap tabular">{fmt.fecha(s.fecha_realizada ?? s.fecha_programada)}</td><td>{s.tipo}</td><td>{s.origen}</td><td>{s.estado}</td></tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </Card>
          <Card title="Oportunidades">
            {d.oportunidades.length === 0 ? <EmptyState titulo="Sin oportunidades">Se crea cuando el cliente consulta precio o quiere comprar.</EmptyState> : (
              <div className="table-wrap">
                <table className="table small">
                  <tbody>{d.oportunidades.map((o) => (
                    <tr key={o.id}>
                      <td className="wrap-text"><span className="clamp-2" title={o.titulo}>{o.titulo}</span></td>
                      <td className="num">{fmt.soles(o.monto)}</td>
                      <td><EtapaBadge e={o.etapa} /></td>
                      <td className="nowrap">{o.gestionada ? 'Gestionada' : 'Sin gestión'}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </Card>
          {d.reservas?.length > 0 && (
            <Card title="Reservas">
              <div className="table-wrap">
                <table className="table small">
                  <tbody>{d.reservas.map((r) => (
                    <tr key={r.id}>
                      <td className="nowrap tabular"><b>{fmt.dia(r.fecha_recojo)}</b></td>
                      <td className="wrap-text"><span className="clamp-2" title={r.titulo}>{r.titulo}</span></td>
                      <td className="num">Adelanto {fmt.soles(r.adelanto)}</td>
                      <td className="nowrap">{r.estado}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      </div>
    </>
  )
}
