import { useState } from 'react'
import { Check, X } from 'lucide-react'
import { api, fmt, useApi } from '../api'
import { ClasifBadge, ErrorState, Loading, PageHeader } from '../components'

const ETAPAS = ['Prospecto', 'Calificado', 'Cotización', 'Negociación', 'Ganada', 'Perdida']
const VISIBLES = 12

export default function Oportunidades() {
  const [periodo, setPeriodo] = useState('POST')
  const [moviendo, setMoviendo] = useState(null)
  const [fallo, setFallo] = useState(null)
  const { data: ops, error, loading, reload } = useApi(`/oportunidades?periodo=${periodo}`, { mantener: true })

  async function mover(op, etapa) {
    setMoviendo(op.id)
    setFallo(null)
    try {
      await api.patch(`/oportunidades/${op.id}`, { etapa })
      reload()
    } catch {
      setFallo(`No se pudo mover ${op.lead} a ${etapa}. Intenta de nuevo.`)
    } finally {
      setMoviendo(null)
    }
  }

  return (
    <>
      <PageHeader title="Embudo de ventas" subtitle="Oportunidades comerciales por etapa; cada cambio de etapa queda registrado como gestión">
        <select aria-label="Periodo" value={periodo} onChange={(e) => setPeriodo(e.target.value)}>
          <option value="POST">Posprueba</option><option value="PRE">Preprueba</option>
        </select>
      </PageHeader>
      {fallo && <p className="badge bad" role="alert" style={{ marginBottom: 12 }}>{fallo}</p>}
      {error ? <ErrorState error={error} onRetry={reload} /> : loading && !ops ? <Loading bloques={[360]} /> : (
        <div className="kanban">
          {ETAPAS.map((etapa) => {
            const col = ops.filter((o) => o.etapa === etapa)
            return (
              <section key={etapa} aria-label={etapa} className={`kanban-col ${etapa === 'Ganada' ? 'won' : etapa === 'Perdida' ? 'lost' : ''}`}>
                <div className="kanban-head"><b>{etapa}</b><span className="tabular">{fmt.entero(col.length)}</span></div>
                <div className="kanban-total">{fmt.soles(col.reduce((s, o) => s + o.monto, 0))}</div>
                {col.length === 0 && <div className="kanban-empty">Sin oportunidades en esta etapa.</div>}
                {col.slice(0, VISIBLES).map((o) => (
                  <article key={o.id} className="kanban-card">
                    <div className="small muted who" title={`${o.lead} · ${fmt.nombre(o.nombre)}`} dir="auto">{o.lead} · {fmt.nombre(o.nombre)}</div>
                    <div className="title" title={o.titulo}>{o.titulo}</div>
                    <div className="kanban-row"><span>{fmt.soles(o.monto)}</span><ClasifBadge c={o.clasificacion} /></div>
                    <div className={`flag ${o.gestionada ? 'ok' : 'no'}`}>
                      {o.gestionada ? <Check size={13} aria-hidden="true" /> : <X size={13} aria-hidden="true" />}
                      {o.gestionada ? 'Gestionada' : 'Sin gestión'}
                    </div>
                    <select aria-label={`Etapa de ${o.lead}`} value={o.etapa} disabled={moviendo === o.id} onChange={(e) => mover(o, e.target.value)}>
                      {ETAPAS.map((e) => <option key={e}>{e}</option>)}
                    </select>
                  </article>
                ))}
                {col.length > VISIBLES && <div className="muted small">y {fmt.plural(col.length - VISIBLES, 'oportunidad más', 'oportunidades más')}</div>}
              </section>
            )
          })}
        </div>
      )}
    </>
  )
}
