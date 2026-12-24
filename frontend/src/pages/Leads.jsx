import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { fmt, useApi } from '../api'
import { Card, ClasifBadge, EmptyState, ErrorState, EtapaBadge, Loading, PageHeader } from '../components'

export default function Leads() {
  const [periodo, setPeriodo] = useState('POST')
  const [clasif, setClasif] = useState('')
  const [q, setQ] = useState('')
  const { search } = useLocation()

  const p = new URLSearchParams()
  if (periodo) p.set('periodo', periodo)
  if (clasif) p.set('clasificacion', clasif)
  if (q.trim()) p.set('q', q.trim())
  const { data: leads, error, loading, reload } = useApi(`/leads?${p}`, { mantener: true })
  const filtrado = Boolean(clasif || q.trim())

  return (
    <>
      <PageHeader title="Gestión de leads" subtitle="Clientes potenciales registrados desde los canales digitales, con lead scoring automático">
        <select aria-label="Periodo" value={periodo} onChange={(e) => setPeriodo(e.target.value)}>
          <option value="POST">Posprueba</option><option value="PRE">Preprueba</option><option value="">Todos los periodos</option>
        </select>
        <select aria-label="Clasificación" value={clasif} onChange={(e) => setClasif(e.target.value)}>
          <option value="">Toda clasificación</option><option>Caliente</option><option>Tibio</option><option>Frío</option>
        </select>
        <input type="search" aria-label="Buscar lead" placeholder="Buscar nombre o código" maxLength={120} value={q} onChange={(e) => setQ(e.target.value)} />
      </PageHeader>

      {error ? <ErrorState error={error} onRetry={reload} /> : (
        <Card>
          {loading && !leads ? <Loading bloques={[320]} /> : leads.length === 0 ? (
            <EmptyState titulo={filtrado ? 'Ningún lead coincide con el filtro' : 'Aún no hay leads en este periodo'}>
              {filtrado ? 'Prueba con otro nombre, código o clasificación.' : 'Los leads se registran solos cuando un cliente escribe al agente por WhatsApp, Instagram, Facebook o la web.'}
            </EmptyState>
          ) : (
            <>
              <div className="muted small" style={{ marginBottom: 8 }}>{fmt.plural(leads.length, 'lead', 'leads')}</div>
              <div className="table-wrap">
                <table className="table stack">
                  <thead><tr><th>Código</th><th>Cliente</th><th>Canal</th><th>Fecha consulta</th><th>Producto de interés</th><th className="num">T. respuesta</th><th className="num">Score</th><th>Clasificación</th><th className="num">Seg.</th><th>Oportunidad</th></tr></thead>
                  <tbody>
                    {leads.map((l) => (
                      <tr key={l.id}>
                        <td className="stack-titulo"><Link className="row-link" to={{ pathname: `/leads/${l.id}`, search: import.meta.env.DEV ? search : '' }}>{l.codigo}</Link></td>
                        <td className="wrap-text stack-ancho" dir="auto">{fmt.nombre(l.nombre)}</td>
                        <td data-label="Canal">{l.canal}</td>
                        <td className="nowrap tabular" data-label="Fecha consulta">{fmt.fecha(l.fecha_consulta)}</td>
                        <td className="wrap-text stack-ancho" data-label="Producto de interés">{l.producto_interes ? <span className="clamp-2" title={l.producto_interes}>{l.producto_interes}</span> : <span className="muted">—</span>}</td>
                        <td className="num" data-label="T. respuesta">
                          {fmt.minutos(l.tiempo_respuesta_min)}
                          {l.atendido_por && <div className="small muted">{l.atendido_por}</div>}
                        </td>
                        <td className="num" data-label="Score">{l.score ?? <span className="muted">—</span>}</td>
                        <td className="stack-fin"><ClasifBadge c={l.clasificacion} /></td>
                        <td className="num" data-label="Seguimientos">
                          {l.seguimientos}
                          {l.seguimiento_pendiente && <span className="badge neutral" style={{ marginLeft: 6 }} title="Tiene un seguimiento automático programado">+1 prog.</span>}
                        </td>
                        <td data-label="Oportunidad"><EtapaBadge e={l.oportunidad_etapa} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </Card>
      )}
    </>
  )
}
